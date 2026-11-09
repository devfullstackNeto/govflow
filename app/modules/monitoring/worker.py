"""Supervised, HTTP-independent Redmine scan and persistent outbox consumer."""

import logging
import time
from datetime import UTC, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import httpx

from app.modules.identity import DemoRole
from app.modules.identity.service import IdentityService
from app.modules.monitoring.mail import InstitutionalSmtp, approved_address
from app.modules.monitoring.policy import activity, episode, monitored_state, nested_id
from app.modules.monitoring.store import MonitorStore, Observation, Recipient
from app.modules.redmine.application.issue_classification_service import (
    IssueClassification,
    IssueClassificationService,
)
from app.modules.redmine.application.read_service import RedmineReadService
from app.modules.redmine.client import RedmineClient
from app.modules.redmine.providers import RedmineProvider

LOG = logging.getLogger("govflow.monitor")
TRANSIENT = (httpx.HTTPError, ValueError, KeyError, AttributeError, TypeError)


def configured_projects(settings) -> tuple[int, ...]:
    try:
        ids = tuple(
            dict.fromkeys(
                int(part) for part in settings.monitor_project_ids.split(",") if part.strip()
            )
        )
    except ValueError:
        return ()
    return ids if all(identifier > 0 for identifier in ids) else ()


def _reader(settings, key):
    return RedmineReadService(RedmineProvider(RedmineClient(settings.redmine_url, key)))


class Monitor:
    def __init__(self, settings, scanner, directory, mail=None, clock=None):
        self.settings = settings
        self.scanner = scanner
        self.directory = directory
        self.mail = mail or InstitutionalSmtp(settings)
        self.mail_paused = mail is None and not settings.monitor_mail_enabled
        self.clock = clock or (lambda: datetime.now(UTC))
        self.store = MonitorStore(settings.notification_store_path)
        self.projects = configured_projects(settings)
        self.roles = IdentityService._load_role_mapping(
            Path("configs/sema/identity_role_mapping.yaml")
        )
        self.classifier = IssueClassificationService()

    @classmethod
    def configured(cls, settings):
        if (
            settings.demo_mode
            or settings.presentation_mode
            or not configured_projects(settings)
            or not settings.monitor_scan_key
            or not settings.redmine_api_key
            or settings.monitor_scan_key == settings.redmine_api_key
            or not settings.redmine_url
            or not settings.redmine_url.startswith("https://")
        ):
            raise ValueError("Configure o escopo e chaves Redmine distintas fora do modo demo.")
        return cls(
            settings,
            _reader(settings, settings.monitor_scan_key),
            _reader(settings, settings.redmine_api_key),
        )

    def tick(self, stopping=None):
        version = self.store.policy()
        self.store.heartbeat(int(self.clock().timestamp()))
        if not version.policy.enabled:
            return
        self.scan(version, stopping)
        for _ in range(version.policy.alert_limit):
            if stopping is not None and stopping.is_set():
                break
            if not self.deliver_one():
                break
            self.store.heartbeat(int(self.clock().timestamp()))

    def scan(self, version, stopping=None) -> dict[str, int]:
        now = self.clock()
        policy = version.policy
        result = {"evaluated": 0, "alerts": 0, "errors": 0}
        local = now.astimezone(ZoneInfo(policy.timezone))
        if (
            not policy.enabled
            or local.time() < policy.schedule_after
            or (policy.business_days and (local.weekday() >= 5 or local.date() in policy.holidays))
            or not self.projects
        ):
            return result
        token = self.store.start(int(now.timestamp()), policy.interval_minutes * 60, self.projects)
        if token is None:
            return result
        start = time.monotonic()
        offset = self.store.cursor(0) % len(self.projects)
        projects = self.projects[offset:] + self.projects[:offset]
        completed = 0
        try:
            for project in projects:
                if stopping is not None and stopping.is_set():
                    break
                if result["evaluated"] >= policy.scan_limit or time.monotonic() - start >= 60:
                    break
                completed += 1
                position = self.store.cursor(project)
                try:
                    page = self.scanner.issues_page(
                        project_id=project,
                        limit=min(25, policy.scan_limit - result["evaluated"]),
                        offset=position,
                        status_id="*",
                        sort="id:asc",
                    )
                except TRANSIENT:
                    result["errors"] += 1
                    continue
                consumed = 0
                for summary in page.issues:
                    if stopping is not None and stopping.is_set():
                        break
                    if time.monotonic() - start >= 60:
                        break
                    result["evaluated"] += 1
                    try:
                        issue = self.scanner.issue(summary.id)
                        if nested_id(issue.project) == project and issue.id == summary.id:
                            result["alerts"] += self.evaluate(
                                issue,
                                version,
                                token,
                                policy.alert_limit - result["alerts"],
                            )
                    except TRANSIENT:
                        result["errors"] += 1
                    consumed += 1
                position += consumed
                self.store.set_cursor(project, position if position < page.total_count else 0)
            self.store.set_cursor(0, (offset + completed) % len(projects))
        finally:
            if stopping is not None and stopping.is_set():
                result["errors"] += 1
            finished = int(self.clock().timestamp())
            self.store.finish(token, finished, **result)
            self.store.prune(finished - policy.retention_days * 86400)
            LOG.info(
                "event=monitor_run run=%s evaluated=%s alerts=%s errors=%s",
                token,
                result["evaluated"],
                result["alerts"],
                result["errors"],
            )
        return result

    def evaluate(self, issue, version, token, budget: int) -> int:
        now = self.clock()
        policy = version.policy
        project = nested_id(issue.project)
        owner = nested_id(issue.assigned_to)
        state = monitored_state(issue)
        raw_state = str(issue.status.get("name") or "")
        last = activity(issue, policy)
        if last is None or last > now:
            return 0
        first, repeat, excluded = policy.rule(project, raw_state)
        active = (
            state is not None
            and not excluded
            and (self.classifier.classify(issue) is IssueClassification.PDS)
        )
        identifier = episode(issue, version.revision, last)
        if not active:
            identifier = "inactive:" + identifier
        previous = self.store.snapshot(issue.id)
        same = previous is not None and previous["episode"] == identifier
        level = previous["level"] if same else 0
        baseline = max(last, datetime.fromtimestamp(version.changed, UTC))
        if same and previous["last_alert"]:
            baseline = datetime.fromtimestamp(previous["last_alert"], UTC)
        days = repeat if level else first
        age = policy.day_count(last, now)
        due = policy.day_count(baseline, now) >= days
        targets = []
        disposition = (
            "em acompanhamento"
            if active
            else ("excluída pela política" if excluded else "encerrada ou fora do PDS")
        )
        if active and (level or due):
            disposition = "inativa"
        if active and due:
            if budget > 0 and level < policy.max_alerts:
                candidates, manager_missing = self._targets(issue, policy, level + 1)
                targets = candidates[:budget]
                if not targets:
                    disposition = "destinatário indisponível"
                elif manager_missing:
                    disposition = "gestor indisponível"
        item = Observation(
            issue.id,
            project,
            raw_state,
            owner,
            identifier,
            last.isoformat(),
            age,
            policy.due_date(baseline, days).isoformat()
            if active and level < policy.max_alerts
            else None,
            disposition,
        )
        return self.store.observe(item, version, int(now.timestamp()), level, targets, token)

    def _targets(self, issue, policy, occurrence: int) -> tuple[list[Recipient], bool]:
        targets = []
        project = nested_id(issue.project)
        owner = nested_id(issue.assigned_to)
        person = self._person(issue, owner) if owner else None
        if person:
            targets.append(
                self._recipient(person, "inactivity" if occurrence == 1 else "inactivity_reminder")
            )
        escalation = policy.escalation_after is not None and occurrence > policy.escalation_after
        needs_manager = escalation or (not person and policy.unassigned == "manager")
        if needs_manager:
            for member in self.directory.project_memberships(project):
                candidate = member.user
                if candidate is None or candidate.id == owner:
                    continue
                if any(
                    self.roles.get(role.name.casefold()) == policy.escalation_role
                    for role in member.roles
                ):
                    if manager := self._person(issue, candidate.id, policy.escalation_role):
                        targets.append(self._recipient(manager, "inactivity_escalation"))
                        return targets, False
        return targets, needs_manager

    def _person(self, issue, identifier, required: DemoRole | None = None):
        person = self.directory.user(identifier)
        project = nested_id(issue.project)
        roles = {
            self.roles.get(role.name.casefold())
            for member in person.memberships
            if nested_id(member.project) == project
            for role in member.roles
        } - {None}
        if (
            person.id != identifier
            or person.status != 1
            or not roles
            or (required is not None and required not in roles)
        ):
            return None
        try:
            observed = self.directory.for_issue_actor(person.login, identifier).issue(issue.id)
        except httpx.HTTPStatusError as error:
            if error.response.status_code in {403, 404}:
                return None
            raise
        return (
            person if observed.id == issue.id and nested_id(observed.project) == project else None
        )

    def _recipient(self, person, kind: str) -> Recipient:
        address = approved_address(person.mail, self.settings.monitor_mail_domains)
        return Recipient(person.id, kind, "resolved" if address else "email_unavailable")

    def deliver_one(self) -> bool:
        if self.mail_paused:
            return False

        def now():
            return int(self.clock().timestamp())

        job = self.store.claim(now())
        if job is None:
            return False
        version = self.store.policy()
        policy = version.policy
        if (
            not policy.enabled
            or not policy.email
            or job["revision"] != version.revision
            or (job["project"] not in self.projects)
        ):
            self.store.resolve(job, now(), "cancelled", "policy_changed")
            return True
        try:
            issue = self.scanner.issue(job["issue"])
            state = monitored_state(issue)
            last = activity(issue, policy)
            if (
                not state
                or not last
                or issue.id != job["issue"]
                or nested_id(issue.project) != job["project"]
                or episode(issue, version.revision, last) != job["episode"]
                or policy.rule(job["project"], str(issue.status.get("name") or ""))[2]
            ):
                self.store.resolve(job, now(), "cancelled", "episode_changed")
                return True
            manager = job["kind"] == "inactivity_escalation"
            if not manager and nested_id(issue.assigned_to) != job["recipient"]:
                self.store.resolve(job, now(), "cancelled", "owner_changed")
                return True
            person = self._person(
                issue, job["recipient"], policy.escalation_role if manager else None
            )
        except httpx.HTTPStatusError as error:
            if error.response.status_code in {403, 404}:
                self.store.resolve(job, now(), "cancelled", "issue_unavailable")
            else:
                self.store.retry_verification(job, now())
            return True
        except TRANSIENT:
            self.store.retry_verification(job, now())
            return True
        address = (
            approved_address(person.mail, self.settings.monitor_mail_domains) if person else None
        )
        if not address:
            self.store.resolve(job, now(), "blocked", "recipient_unavailable")
            return True
        if not self.store.sending(job, now()):
            return True
        try:
            result = self.mail.send(job, address)
        except (ValueError, OSError, RuntimeError):
            self.store.resolve(job, now(), "uncertain", "transport_interrupted")
            return True
        status = result.status
        if status == "retry":
            status = "queued" if job["attempts"] < 3 else "dead"
        delay = min(3600, 60 * 2 ** job["attempts"]) if status == "queued" else 0
        self.store.resolve(job, now(), status, result.reason, delay)
        return True
