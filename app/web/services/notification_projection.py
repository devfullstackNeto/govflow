"""Traduz journals e dados confirmados do Redmine em notificações internas."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from app.modules.identity import AuthorizationService, DemoRole, IdentityService
from app.modules.redmine.application.gate_service import GateService
from app.web.services.notification_store import Notification

ACTION_LABELS = {
    "triage": "Fazer triagem",
    "analyze": "Analisar demanda",
    "prioritize": "Priorizar demanda",
    "plan": "Planejar demanda",
    "complement_demand": "Responder complementação",
    "start_execution": "Iniciar execução",
    "send_to_validation": "Enviar para validação",
    "technical_validate": "Validar tecnicamente",
    "homologate": "Homologar",
    "resume_execution": "Retomar execução",
    "resume_demand": "Retomar demanda",
    "deploy": "Implantar",
    "send_to_receipt": "Enviar para recebimento",
    "record_receipt": "Registrar recebimento",
    "view_demand": "Abrir demanda",
}


@dataclass(frozen=True)
class EventSpec:
    kind: str
    title: str
    action: str
    roles: tuple[DemoRole, ...]
    severity: str = "normal"
    audience: str = "role"


_A = DemoRole.ANALISTA
_G = DemoRole.GESTOR
_E = DemoRole.EXECUTOR
_V = DemoRole.VALIDADOR
_H = DemoRole.HOMOLOGADOR
_F = DemoRole.FISCAL
_C = DemoRole.GOVERNANCA
_D = DemoRole.DEMANDANTE

STATUS_EVENTS = {
    "Nova": EventSpec("triage_pending", "Triagem pendente", "triage", (_A,)),
    "Em Triagem": EventSpec("triage_pending", "Triagem pendente", "analyze", (_A,)),
    "Em Análise": EventSpec("analysis_pending", "Análise pendente", "prioritize", (_A,)),
    "Em Complementação": EventSpec(
        "complement_requested",
        "Complementação solicitada",
        "complement_demand",
        (_D, _G, DemoRole.ADMINISTRADOR),
        "high",
        "author",
    ),
    "Priorizada": EventSpec("prioritization_pending", "Priorização concluída", "plan", (_G,)),
    "Planejada": EventSpec(
        "planning_authorized", "Planejamento autorizado", "start_execution", (_E,)
    ),
    "Em Execução": EventSpec(
        "execution_pending", "Execução atribuída", "send_to_validation", (_E,)
    ),
    "Em Validação Técnica": EventSpec(
        "validation_pending", "Validação técnica pendente", "technical_validate", (_V,)
    ),
    "Em Correção": EventSpec(
        "correction_requested", "Correção solicitada", "send_to_validation", (_E,), "high"
    ),
    "Em Homologação": EventSpec(
        "homologation_pending", "Homologação pendente", "homologate", (_H,)
    ),
    "Bloqueada": EventSpec("blocked", "Demanda bloqueada", "view_demand", (_E, _H, _F, _C), "high"),
    "Suspensa": EventSpec("suspended", "Demanda suspensa", "resume_demand", (_C, _A, _G), "high"),
    "Pronta para Implantação": EventSpec(
        "deployment_pending", "Implantação pendente", "deploy", (_H,)
    ),
    "Implantada": EventSpec("receipt_pending", "Recebimento pendente", "send_to_receipt", (_F,)),
    "Em Recebimento": EventSpec("receipt_pending", "Recebimento pendente", "record_receipt", (_F,)),
    "Encerrada": EventSpec("closed", "Demanda encerrada", "view_demand", (_D,), "normal", "author"),
}
STATUS_EVENTS.update(
    {
        "Em Análise / Refinamento": STATUS_EVENTS["Em Análise"],
        "Priorizada / Backlog": STATUS_EVENTS["Priorizada"],
        "Planejada / Autorizada": STATUS_EVENTS["Planejada"],
        "Em Produção / Monitoramento": STATUS_EVENTS["Implantada"],
    }
)


class NotificationProjection:
    """Produz somente eventos demonstráveis por issue, journal, gate ou prazo."""

    def __init__(self) -> None:
        self._role_mapping = IdentityService._load_role_mapping(
            Path("configs/sema/identity_role_mapping.yaml")
        )

    def from_issue(
        self,
        issue: object,
        statuses: list[object],
        memberships: list[object],
        *,
        demo: bool,
        today: date | None = None,
    ) -> tuple[Notification, ...]:
        project = self._value(issue, "project") or {}
        project_id = self._id(project)
        issue_id = int(self._value(issue, "id") or 0)
        if not issue_id or not project_id:
            return ()
        members = self._members(memberships)
        status_names = {
            str(self._value(item, "id")): str(self._value(item, "name")) for item in statuses
        }
        current_status = self._name(self._value(issue, "status"))
        results: dict[tuple[str, str], Notification] = {}
        journals = list(self._value(issue, "journals") or [])
        assignee_at_journal: dict[str, int | None] = {}
        status_at_journal: dict[str, str] = {}
        historical_assignee = self._id(self._value(issue, "assigned_to"))
        historical_status = current_status
        for historical in reversed(journals):
            journal_key = self._journal_key(issue_id, historical)
            details = self._value(historical, "details") or []
            assignment_change = next(
                (detail for detail in details if self._value(detail, "name") == "assigned_to_id"),
                None,
            )
            status_change = next(
                (detail for detail in details if self._value(detail, "name") == "status_id"), None
            )
            if assignment_change is not None:
                historical_assignee = self._integer(self._value(assignment_change, "new_value"))
            if status_change is not None:
                historical_status = status_names.get(
                    str(self._value(status_change, "new_value")), historical_status
                )
            assignee_at_journal[journal_key] = historical_assignee
            status_at_journal[journal_key] = historical_status
            if assignment_change is not None:
                historical_assignee = self._integer(self._value(assignment_change, "old_value"))
            if status_change is not None:
                historical_status = status_names.get(
                    str(self._value(status_change, "old_value")), historical_status
                )
        status_id = self._id(self._value(issue, "status"))
        status_journal = next(
            (
                self._journal_key(issue_id, journal)
                for journal in reversed(journals)
                if any(
                    self._value(detail, "name") == "status_id"
                    and self._integer(self._value(detail, "new_value")) == status_id
                    for detail in self._value(journal, "details") or []
                )
            ),
            None,
        )
        assignment_journal = next(
            (
                self._journal_key(issue_id, journal)
                for journal in reversed(journals)
                if any(
                    self._value(detail, "name") == "assigned_to_id"
                    for detail in self._value(journal, "details") or []
                )
            ),
            None,
        )
        for journal in journals:
            details = self._value(journal, "details") or []
            transition = next(
                (
                    detail
                    for detail in details
                    if self._value(detail, "name") == "status_id"
                    and self._value(detail, "new_value") is not None
                ),
                None,
            )
            assignment = next(
                (
                    detail
                    for detail in details
                    if self._value(detail, "name") == "assigned_to_id"
                    and self._value(detail, "new_value") is not None
                ),
                None,
            )
            source = f"Redmine journal #{self._journal_key(issue_id, journal)}"
            occurred_at = str(self._value(journal, "created_on") or "")
            if not occurred_at:
                continue
            if transition is not None:
                new_status = status_names.get(str(self._value(transition, "new_value")), "")
                old_status = status_names.get(str(self._value(transition, "old_value")), "")
                author_responded = self._id(self._value(journal, "user")) == self._id(
                    self._value(issue, "author")
                ) and bool(str(self._value(journal, "notes") or "").strip())
                spec = self._transition_spec(old_status, new_status, author_responded)
                if spec is not None:
                    for key, name in self._recipients(
                        spec,
                        issue,
                        members,
                        demo=demo,
                        assigned_id=assignee_at_journal[self._journal_key(issue_id, journal)] or 0,
                    ):
                        item = self._notification(
                            issue,
                            project_id,
                            key,
                            name,
                            spec,
                            occurred_at,
                            source,
                            f"journal:{self._journal_key(issue_id, journal)}",
                            active=self._journal_key(issue_id, journal) == status_journal,
                        )
                        results[(item.event_key, key)] = item
            if (
                transition is None
                and status_at_journal[self._journal_key(issue_id, journal)] == "Em Complementação"
                and self._id(self._value(journal, "user")) == self._id(self._value(issue, "author"))
                and bool(str(self._value(journal, "notes") or "").strip())
            ):
                spec = EventSpec(
                    "complement_answered", "Complementação respondida", "analyze", (_A,)
                )
                for key, name in self._recipients(
                    spec,
                    issue,
                    members,
                    demo=demo,
                    assigned_id=assignee_at_journal[self._journal_key(issue_id, journal)] or 0,
                ):
                    item = self._notification(
                        issue,
                        project_id,
                        key,
                        name,
                        spec,
                        occurred_at,
                        source,
                        f"journal:{self._journal_key(issue_id, journal)}",
                        active=current_status == "Em Complementação",
                    )
                    results[(item.event_key, key)] = item
            if assignment is not None and transition is None:
                assigned_id = self._integer(self._value(assignment, "new_value"))
                spec = EventSpec(
                    "assigned",
                    "Demanda atribuída",
                    "view_demand",
                    tuple(DemoRole),
                    "normal",
                    "assigned",
                )
                for key, name in self._recipients(
                    spec, issue, members, demo=demo, assigned_id=assigned_id
                ):
                    item = self._notification(
                        issue,
                        project_id,
                        key,
                        name,
                        spec,
                        occurred_at,
                        source,
                        f"journal:{self._journal_key(issue_id, journal)}",
                        active=self._journal_key(issue_id, journal) == assignment_journal,
                    )
                    results[(item.event_key, key)] = item

        # A issue recém-criada pode não ter journal de status.
        if current_status == "Nova" and status_journal is None:
            spec = STATUS_EVENTS["Nova"]
            occurred_at = str(self._value(issue, "created_on") or "")
            if occurred_at:
                for key, name in self._recipients(spec, issue, members, demo=demo):
                    item = self._notification(
                        issue,
                        project_id,
                        key,
                        name,
                        spec,
                        occurred_at,
                        f"Redmine issue #{issue_id}",
                        f"created:{issue_id}",
                    )
                    results[(item.event_key, key)] = item

        self._add_deadline(results, issue, project_id, current_status, members, demo, today)
        self._add_gate(results, issue, project_id, current_status, members, demo)
        return tuple(results.values())

    @staticmethod
    def _transition_spec(
        old_status: str, new_status: str, author_responded: bool = False
    ) -> EventSpec | None:
        base = STATUS_EVENTS.get(new_status)
        if base is None:
            return None
        if old_status == "Em Complementação" and new_status == "Em Triagem" and author_responded:
            return EventSpec("complement_answered", "Complementação respondida", "analyze", (_A,))
        if old_status == "Em Execução" and new_status == "Bloqueada":
            return EventSpec("blocked", "Demanda bloqueada", "resume_execution", (_E, _C), "high")
        if old_status in {"Bloqueada", "Suspensa"}:
            return EventSpec("resumed", "Demanda retomada", base.action, base.roles)
        return base

    def _add_deadline(
        self,
        results: dict[tuple[str, str], Notification],
        issue: object,
        project_id: int,
        status: str,
        members: dict[int, tuple[str, frozenset[DemoRole]]],
        demo: bool,
        today: date | None,
    ) -> None:
        raw = str(self._value(issue, "due_date") or "")[:10]
        if status not in STATUS_EVENTS or status == "Encerrada" or not raw:
            return
        try:
            due = date.fromisoformat(raw)
        except ValueError:
            return
        if today is not None:
            current_day = today
        else:
            try:
                current_day = datetime.now(ZoneInfo("America/Cuiaba")).date()
            except ZoneInfoNotFoundError:
                current_day = datetime.now().astimezone().date()
        days = (due - current_day).days
        if days > 3:
            return
        base = STATUS_EVENTS[status]
        if days < 0:
            spec = EventSpec(
                "overdue", "Demanda atrasada", base.action, base.roles, "high", base.audience
            )
        else:
            spec = EventSpec(
                "due_soon", "Prazo próximo", base.action, base.roles, "normal", base.audience
            )
        for key, name in self._recipients(spec, issue, members, demo=demo):
            item = self._notification(
                issue,
                project_id,
                key,
                name,
                spec,
                f"{current_day.isoformat()}T00:00:00",
                f"Redmine due_date {raw}",
                f"deadline:{self._value(issue, 'id')}:{raw}:{spec.kind}",
            )
            results[(item.event_key, key)] = item

    def _add_gate(
        self,
        results: dict[tuple[str, str], Notification],
        issue: object,
        project_id: int,
        status: str,
        members: dict[int, tuple[str, frozenset[DemoRole]]],
        demo: bool,
    ) -> None:
        base = STATUS_EVENTS.get(status)
        if base is None:
            return
        evaluation = GateService().for_action(base.action, issue)
        if evaluation is None or evaluation.passed:
            return
        if not any(requirement.state.value == "FAIL" for requirement in evaluation.requirements):
            return
        spec = EventSpec(
            "gate_blocked",
            f"{evaluation.gate} não atendido",
            base.action,
            base.roles,
            "high",
            base.audience,
        )
        changed = str(self._value(issue, "updated_on") or "")
        if not changed:
            return
        for key, name in self._recipients(spec, issue, members, demo=demo):
            item = self._notification(
                issue,
                project_id,
                key,
                name,
                spec,
                changed,
                f"Redmine issue #{self._value(issue, 'id')} / {evaluation.gate}",
                f"gate:{self._value(issue, 'id')}:{status}:{evaluation.gate}",
            )
            results[(item.event_key, key)] = item

    def _recipients(
        self,
        spec: EventSpec,
        issue: object,
        members: dict[int, tuple[str, frozenset[DemoRole]]],
        *,
        demo: bool,
        assigned_id: int | None = None,
    ) -> tuple[tuple[str, str], ...]:
        if spec.audience == "author":
            target_id = self._id(self._value(issue, "author"))
        elif spec.audience == "assigned":
            target_id = assigned_id or self._id(self._value(issue, "assigned_to"))
        else:
            target_id = None
        if demo:
            if spec.audience == "assigned" and target_id not in members:
                return ()
            if spec.audience in {"author", "assigned"} and target_id in members:
                roles = members[target_id][1].intersection(spec.roles)
            else:
                roles = frozenset(spec.roles)
            return tuple((f"demo:{role.value}", role.value) for role in sorted(roles))
        if spec.audience in {"author", "assigned"}:
            if target_id in members:
                name, roles = members[target_id]
                allowed = AuthorizationService.grants().get(spec.action, frozenset())
                if roles.intersection(allowed):
                    return ((f"user:{target_id}", name),)
            return ()
        allowed = AuthorizationService.grants().get(spec.action, frozenset())
        assignee_id = (
            assigned_id if assigned_id is not None else self._id(self._value(issue, "assigned_to"))
        )
        recipients = []
        if assignee_id in members:
            name, roles = members[assignee_id]
            if roles.intersection(spec.roles) and roles.intersection(allowed):
                recipients.append((f"user:{assignee_id}", name))
        if spec.kind in {"blocked", "suspended"}:
            recipients.extend(
                (f"user:{user_id}", name)
                for user_id, (name, roles) in members.items()
                if roles.intersection({_C, DemoRole.ADMINISTRADOR})
                and roles.intersection(allowed)
                and user_id != assignee_id
            )
        return tuple(recipients)

    def _members(self, memberships: list[object]) -> dict[int, tuple[str, frozenset[DemoRole]]]:
        result: dict[int, tuple[str, frozenset[DemoRole]]] = {}
        for membership in memberships:
            user = self._value(membership, "user")
            identifier = self._id(user)
            if not identifier:
                continue
            roles = frozenset(
                mapped
                for role in self._value(membership, "roles") or []
                if (mapped := self._role_mapping.get(self._name(role).casefold()))
            )
            if roles:
                previous = result.get(identifier)
                result[identifier] = (
                    self._name(user),
                    roles.union(previous[1]) if previous else roles,
                )
        return result

    @staticmethod
    def _notification(
        issue: object,
        project_id: int,
        recipient_key: str,
        recipient_name: str,
        spec: EventSpec,
        occurred_at: str,
        source: str,
        event_key: str,
        active: bool = True,
    ) -> Notification:
        issue_id = int(NotificationProjection._value(issue, "id"))
        project = NotificationProjection._value(issue, "project") or {}
        action = ACTION_LABELS.get(spec.action, "Abrir demanda")
        return Notification(
            id=None,
            event_key=event_key,
            recipient_key=recipient_key,
            recipient_name=recipient_name,
            kind=spec.kind,
            title=spec.title,
            message=(
                f"Demanda #{issue_id}: "
                f"{NotificationProjection._value(issue, 'subject') or 'Sem assunto'}."
            ),
            issue_id=issue_id,
            project_id=project_id,
            project=NotificationProjection._name(project),
            occurred_at=occurred_at,
            severity=spec.severity,
            url=f"/demands/{issue_id}",
            suggested_action=action,
            source=source,
            active=active,
        )

    @staticmethod
    def _journal_key(issue_id: int, journal: object) -> str:
        identifier = NotificationProjection._value(journal, "id")
        if identifier is not None:
            return str(identifier)
        payload = {
            "issue": issue_id,
            "created": NotificationProjection._value(journal, "created_on"),
            "notes": NotificationProjection._value(journal, "notes"),
            "details": NotificationProjection._value(journal, "details"),
        }
        digest = hashlib.sha256(
            json.dumps(payload, sort_keys=True, default=str).encode()
        ).hexdigest()
        return digest[:20]

    @staticmethod
    def _value(item: object | None, key: str) -> object | None:
        return item.get(key) if isinstance(item, dict) else getattr(item, key, None)

    @classmethod
    def _id(cls, item: object | None) -> int | None:
        return cls._integer(cls._value(item, "id"))

    @staticmethod
    def _integer(value: object | None) -> int | None:
        try:
            return int(value)
        except (TypeError, ValueError):
            return None

    @classmethod
    def _name(cls, item: object | None) -> str:
        return str(cls._value(item, "name") or "Não informado")
