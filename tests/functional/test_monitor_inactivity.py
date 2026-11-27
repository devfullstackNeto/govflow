from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, date, datetime, time, timedelta
from types import SimpleNamespace

import httpx
import pytest
from fastapi.testclient import TestClient

from app.infrastructure.configuration.settings import Settings
from app.modules.identity import CurrentUser, DemoRole, ProjectRoleAssignment
from app.modules.monitoring.mail import MailResult
from app.modules.monitoring.policy import Policy, RuleOverride, activity
from app.modules.monitoring.worker import Monitor
from app.modules.redmine.application.models import Issue
from app.web import main
from app.web.services.notification_service import NotificationService
from app.web.services.scoped_redmine_reader import ScopedRedmineReader


class Redmine:
    def __init__(self):
        self.current = Issue(
            id=88,
            subject="synthetic",
            project={"id": 42},
            assigned_to={"id": 5},
            status={"id": 1, "name": "Nova"},
            tracker={"id": 2, "name": "Demanda"},
            created_on="2026-10-30T12:00:00Z",
            updated_on="2026-11-05T13:00:00Z",
            journals=[],
        )
        self.disabled = set()
        self.private_for = set()
        self.missing_email = set()
        self.unavailable = False
        self.actors = []

    def issues_page(self, **query):
        assert query["project_id"] == 42
        if self.unavailable:
            raise httpx.ReadTimeout("synthetic timeout")
        return SimpleNamespace(issues=[self.current], total_count=1)

    def issue(self, identifier):
        assert identifier == 88
        if self.unavailable:
            raise httpx.ReadTimeout("synthetic timeout")
        return self.current.model_copy(deep=True)

    def user(self, identifier):
        if self.unavailable:
            raise httpx.ReadTimeout("synthetic timeout")
        role = "Gerente" if identifier == 6 else "Analista Técnico"
        return SimpleNamespace(
            id=identifier,
            login=f"actor{identifier}",
            status=3 if identifier in self.disabled else 1,
            mail=None if identifier in self.missing_email else f"actor{identifier}@example.test",
            memberships=[SimpleNamespace(project={"id": 42}, roles=[SimpleNamespace(name=role)])],
        )

    def project_memberships(self, project):
        assert project == 42
        return [
            SimpleNamespace(
                user=SimpleNamespace(id=6),
                roles=[SimpleNamespace(name="Gerente")],
            )
        ]

    def for_issue_actor(self, login, identifier):
        assert login == f"actor{identifier}"
        self.actors.append(identifier)
        if identifier in self.private_for:
            raise httpx.HTTPStatusError(
                "private",
                request=httpx.Request("GET", "https://redmine.example.test"),
                response=httpx.Response(404),
            )
        return self


class Transport:
    def __init__(self):
        self.messages = []
        self.status = "accepted"

    def send(self, job, address):
        self.messages.append((job["key"], address))
        return MailResult(self.status)


@pytest.fixture
def scenario(tmp_path):
    settings = Settings(
        notification_store_path=tmp_path / "notify.sqlite3",
        monitor_project_ids="42",
        monitor_mail_domains="example.test",
        public_origin="https://govflow.example.test",
    )
    redmine, mail = Redmine(), Transport()
    clock = [datetime(2026, 10, 30, 13, tzinfo=UTC)]
    worker = Monitor(settings, redmine, redmine, mail=mail, clock=lambda: clock[0])
    policy = Policy(enabled=True, email=True, escalation_after=2, holidays={date(2026, 11, 2)})
    worker.store.save_policy(policy, 0, 100, int(clock[0].timestamp()))
    return worker, redmine, mail, clock


def day(clock, number, hour=13):
    clock[0] = datetime(2026, 11, number, hour, tzinfo=UTC)


def rows(worker):
    return worker.store.dashboard(frozenset({42}), None, None)


def test_autonomous_cycle_from_first_notice_through_escalation(scenario):
    worker, redmine, mail, clock = scenario
    day(clock, 4)
    worker.tick()
    assert not rows(worker)[1]
    day(clock, 5, hour=11)  # 07:00 in Cuiabá
    worker.tick()
    assert not rows(worker)[1]
    day(clock, 5)
    worker.tick()
    assert len(mail.messages) == 1
    assert rows(worker)[1][0]["status"] == "accepted"
    central = NotificationService(worker.settings.notification_store_path)
    user = CurrentUser(
        "Synthetic",
        DemoRole.ANALISTA,
        demo=False,
        redmine_user_id=5,
        project_roles=(ProjectRoleAssignment(42, frozenset({DemoRole.ANALISTA})),),
    )
    assert central.list_for(user, unread_only=True)[0].kind == "inactivity"
    worker.tick()
    assert len(mail.messages) == 1
    day(clock, 9)
    worker.tick()
    assert len(mail.messages) == 2
    assert rows(worker)[1][0]["kind"] == "inactivity_reminder"
    day(clock, 11)
    worker.tick()
    assert len(mail.messages) == 4
    assert "actor6@example.test" in {address for _, address in mail.messages}
    assert len({key for key, _ in mail.messages}) == 4
    day(clock, 12)
    redmine.current.status = {"id": 2, "name": "Em Triagem"}
    redmine.current.journals = [
        {
            "created_on": clock[0].isoformat(),
            "details": [
                {
                    "property": "attr",
                    "name": "status_id",
                    "old_value": "1",
                    "new_value": "2",
                }
            ],
        }
    ]
    worker.tick()
    assert not central.list_for(user, unread_only=True)
    assert rows(worker)[0][0]["level"] == 0
    assert len(mail.messages) == 4


def test_calendar_relevance_and_rule_precedence():
    issue = Redmine().current
    policy = Policy(
        relevant_field_ids={12},
        project_rules={42: RuleOverride(first_days=7)},
        state_rules={"Nova": RuleOverride(first_days=6)},
        specific_rules={42: {"Nova": RuleOverride(first_days=8)}},
    )
    issue.journals = [
        {"created_on": "2026-11-03T13:00:00Z", "notes": "plain comment"},
        {
            "created_on": "2026-11-04T13:00:00Z",
            "details": [
                {"property": "cf", "name": "12", "old_value": "a", "new_value": "b"},
            ],
        },
        {
            "created_on": "2026-11-05T13:00:00Z",
            "details": [
                {"property": "attr", "name": "subject", "old_value": "a", "new_value": "b"},
            ],
        },
    ]
    assert activity(issue, policy) == datetime(2026, 11, 4, 13, tzinfo=UTC)
    assert policy.rule(42, "Nova") == (8, 2, False)


def test_queue_recovers_pre_send_lease_and_never_replays_uncertain_send(scenario):
    worker, redmine, mail, clock = scenario
    day(clock, 5)
    worker.scan(worker.store.policy())
    now = int(clock[0].timestamp())
    with ThreadPoolExecutor(max_workers=2) as pool:
        claims = list(pool.map(lambda _: worker.store.claim(now), range(2)))
    assert sum(claim is not None for claim in claims) == 1
    restarted = Monitor(worker.settings, redmine, redmine, mail=mail, clock=lambda: clock[0])
    assert restarted.store.claim(now + 119) is None
    job = restarted.store.claim(now + 120)
    assert job is not None
    assert restarted.store.sending(job, now + 120)
    assert restarted.store.claim(now + 421) is None
    assert rows(worker)[1][0]["status"] == "uncertain"
    assert not mail.messages


def test_backup_restores_policy_history_and_uncertain_delivery(scenario, tmp_path):
    from time import perf_counter

    from app.infrastructure.local_recovery import backup_local, restore_local
    from app.modules.monitoring.store import MonitorStore
    from app.web.services.demand_draft_service import DemandDraftService
    from app.web.services.operation_ledger import OperationLedger

    worker, _, mail, clock = scenario
    day(clock, 5)
    worker.scan(worker.store.policy())
    now = int(clock[0].timestamp())
    job = worker.store.claim(now)
    assert worker.store.sending(job, now)
    assert worker.store.claim(now + 301) is None
    worker.store.prune(now + 86400)
    assert rows(worker)[1][0]["status"] == "uncertain"
    worker.settings.operation_store_path = tmp_path / "commands.sqlite3"
    worker.settings.draft_store_path = tmp_path / "drafts.json"
    ledger = OperationLedger(worker.settings.operation_store_path)
    assert ledger.claim_issue(88)
    assert ledger.reserve("synthetic-submission") == (True, None)
    draft = DemandDraftService(worker.settings.draft_store_path).save(
        owner="synthetic", values={"title": "Rascunho sintético"}, current_step=1,
    )

    backup, restored = tmp_path / "backup", tmp_path / "restored"
    started = perf_counter()
    assert backup_local(worker.settings, backup) == 3
    backup_elapsed = perf_counter() - started
    started = perf_counter()
    assert restore_local(backup, restored) == 3
    restore_elapsed = perf_counter() - started
    recovered = MonitorStore(restored / "notifications.sqlite3")
    assert recovered.policy().policy.enabled
    assert recovered.claim(now + 1800) is None and not mail.messages
    assert recovered.dashboard(frozenset({42}), None, None)[1][0]["status"] == "uncertain"
    with recovered._central._connect() as db:
        assert db.execute("SELECT result FROM monitor_attempt").fetchone()[0] == "uncertain"
    restored_ledger = OperationLedger(restored / "operations.sqlite3")
    assert not restored_ledger.claim_issue(88)
    assert restored_ledger.reserve("synthetic-submission") == (False, None)
    drafts = DemandDraftService(restored / "demand-drafts.json")
    assert drafts.get(draft.id, "synthetic") == draft
    assert drafts.get(draft.id, "other") is None
    with pytest.raises(FileExistsError):
        restore_local(backup, restored)
    (backup / "demand-drafts.json").write_text("{}", encoding="utf-8")
    with pytest.raises(ValueError, match="diverge"):
        restore_local(backup, tmp_path / "corrupt-restore")
    print(f"recovery files=3 backup_seconds={backup_elapsed:.4f} "
          f"restore_seconds={restore_elapsed:.4f} uncertain=preserved")


def test_worker_status_distinguishes_stale_and_backlog(scenario):
    worker, _, _, clock = scenario
    day(clock, 5)
    now = int(clock[0].timestamp())
    path = worker.settings.notification_store_path
    status = worker.store.operational_status
    assert status(path, now, 60, 60) == "stale"
    worker.scan(worker.store.policy())
    worker.store.heartbeat(now + 61)
    assert status(path, now + 61, 60, 60) == "backlog"
    assert status(path, now + 122, 60, 60) == "stale"


def test_controlled_stop_leaves_queue_for_next_worker(scenario):
    from threading import Event

    worker, _, mail, clock = scenario
    day(clock, 5)
    worker.scan(worker.store.policy())
    stopping = Event()
    stopping.set()
    worker.tick(stopping)
    assert rows(worker)[1][0]["status"] == "queued"
    assert not mail.messages
    worker.tick()
    assert rows(worker)[1][0]["status"] == "accepted"


def test_mail_gate_keeps_restored_queue_pending(scenario):
    worker, redmine, _, clock = scenario
    day(clock, 5)
    worker.scan(worker.store.policy())
    paused = Monitor(worker.settings, redmine, redmine, clock=lambda: clock[0])
    assert not paused.deliver_one()
    assert rows(worker)[1][0]["status"] == "queued"


@pytest.mark.parametrize(
    "change", ["owner", "project", "closed", "suspended", "private", "inactive"]
)
def test_changed_issue_or_visibility_stops_queued_delivery(scenario, change):
    worker, redmine, mail, clock = scenario
    day(clock, 5)
    worker.scan(worker.store.policy())
    if change == "owner":
        redmine.current.assigned_to = {"id": 8}
    elif change == "project":
        redmine.current.project = {"id": 43}
    elif change == "closed":
        redmine.current.status = {"id": 12, "name": "Encerrada"}
    elif change == "suspended":
        redmine.current.status = {"id": 13, "name": "Suspensa"}
    elif change == "private":
        redmine.private_for.add(5)
    else:
        redmine.disabled.add(5)
    assert worker.deliver_one()
    assert not mail.messages
    assert rows(worker)[1][0]["status"] in {"cancelled", "blocked"}


def test_retry_and_recovery_without_affecting_redmine_workflow(scenario):
    worker, redmine, mail, clock = scenario
    day(clock, 5)
    worker.scan(worker.store.policy())
    redmine.unavailable = True
    assert worker.deliver_one()
    assert not mail.messages
    assert rows(worker)[1][0]["status"] == "queued"
    redmine.unavailable = False
    clock[0] += timedelta(minutes=2)
    mail.status = "retry"
    assert worker.deliver_one()
    assert rows(worker)[1][0]["status"] == "queued"
    clock[0] += timedelta(minutes=4)
    mail.status = "accepted"
    assert worker.deliver_one()
    assert rows(worker)[1][0]["status"] == "accepted"
    assert len({key for key, _ in mail.messages}) == 1


def test_missing_email_and_policy_change_are_recorded(scenario):
    worker, redmine, mail, clock = scenario
    day(clock, 5)
    redmine.missing_email.add(5)
    worker.tick()
    assert rows(worker)[1][0]["status"] == "blocked"
    assert not mail.messages
    policy = worker.store.policy()
    worker.store.save_policy(
        policy.policy.model_copy(update={"first_days": 1, "schedule_after": time(0)}),
        policy.revision,
        101,
        int(clock[0].timestamp()),
    )
    redmine.missing_email.clear()
    clock[0] += timedelta(minutes=31)
    worker.tick()
    assert len(rows(worker)[1]) == 1  # new revision does not replay old inactivity


def test_admin_scope_and_policy_preview(scenario, monkeypatch):
    worker, redmine, _mail, clock = scenario
    day(clock, 5)
    worker.tick()
    monkeypatch.setattr(
        main, "ConfigManager", lambda: SimpleNamespace(load=lambda: worker.settings)
    )
    role = DemoRole.ADMINISTRADOR
    user = CurrentUser(
        "Synthetic",
        role,
        demo=False,
        redmine_user_id=100,
        project_roles=(ProjectRoleAssignment(42, frozenset({role})),),
    )
    monkeypatch.setattr(main, "_current_user", lambda _request: user)
    scoped = ScopedRedmineReader(redmine, user)
    monkeypatch.setattr(main, "_read_services", lambda _request: (scoped, None, None))
    client = TestClient(main.app, base_url=worker.settings.public_origin)
    assert "inactivity" in client.get("/admin/monitor").text
    assert "inactivity" not in client.get("/admin/monitor?project_id=99").text
    preview = client.post(
        "/admin/monitor",
        data={
            "revision": 1,
            "policy_json": Policy().model_dump_json(),
            "operation": "preview",
        },
        headers={"Origin": worker.settings.public_origin},
    )
    assert preview.status_code == 200 and "Prévia sem gravação" in preview.text
    assert worker.store.policy().revision == 1
    invalid_text = '{"enabled": invalid}'
    invalid = client.post(
        "/admin/monitor",
        data={"revision": 1, "policy_json": invalid_text, "operation": "save"},
        headers={"Origin": worker.settings.public_origin},
    )
    assert invalid.status_code == 422
    assert "invalid}" in invalid.text and 'aria-invalid="true"' in invalid.text
    assert worker.store.policy().revision == 1
    stale = client.post(
        "/admin/monitor",
        data={"revision": 0, "policy_json": Policy().model_dump_json(), "operation": "preview"},
        headers={"Origin": worker.settings.public_origin},
    )
    assert stale.status_code == 422 and 'name="revision" value="0"' in stale.text
    assert worker.store.policy().revision == 1
    monkeypatch.setattr(main, "_current_user", lambda _: CurrentUser("Demo", role))
    assert client.get("/admin/monitor").status_code == 403


def test_scan_timeout_and_unassigned_issue_do_not_invent_recipient(scenario):
    worker, redmine, mail, clock = scenario
    day(clock, 5)
    redmine.unavailable = True
    assert worker.scan(worker.store.policy())["errors"] == 1
    assert not worker.store.operational(frozenset({99}))
    assert worker.store.operational(frozenset({42}))[0]["status"] == "partial"
    redmine.unavailable = False
    redmine.current.assigned_to = None
    clock[0] += timedelta(minutes=31)
    worker.tick()
    assert rows(worker)[0][0]["disposition"] == "destinatário indisponível"
    assert not rows(worker)[1]
    assert not mail.messages


def test_reopening_creates_new_episode_from_official_journal(scenario):
    worker, redmine, mail, clock = scenario
    day(clock, 5)
    worker.tick()
    old = rows(worker)[0][0]["episode"]
    day(clock, 6)
    redmine.current.status = {"id": 12, "name": "Encerrada"}
    worker.tick()
    assert rows(worker)[0][0]["next_alert"] is None
    day(clock, 9)
    redmine.current.status = {"id": 2, "name": "Em Triagem"}
    redmine.current.journals = [
        {
            "created_on": clock[0].isoformat(),
            "details": [
                {
                    "property": "attr",
                    "name": "status_id",
                    "old_value": "12",
                    "new_value": "2",
                }
            ],
        }
    ]
    worker.tick()
    current = rows(worker)[0][0]
    assert current["episode"] != old
    assert current["next_alert"] == "2026-11-12"
    assert len(mail.messages) == 1
