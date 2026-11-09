"""Síntese consultiva da demanda a partir da issue oficial do Redmine."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from app.modules.redmine.application.gate_service import GateService
from app.web.services.process_document_service import ProcessDocumentView
from app.web.services.workflow_progress_service import WorkflowProgress


@dataclass(frozen=True)
class DemandHealth:
    stage: str
    operational_state: str
    responsible: str
    expected_role: str
    next_action: str
    gate: str
    gate_state: str
    requested_date: str | None
    stage_due_date: str | None
    due_date: str | None
    overdue: bool | None
    stage_overdue: bool | None
    time_in_state: str | None
    time_in_complementation: str | None
    time_blocked: str | None
    pending: tuple[str, ...]
    pending_documents: tuple[str, ...]


class DemandHealthService:
    """Calcula apenas tempos sustentados por timestamps de criação e journals."""

    def build(
        self,
        issue: object,
        workflow: WorkflowProgress,
        documents: tuple[ProcessDocumentView, ...],
        description_values: dict[str, str],
        *,
        now: datetime | None = None,
    ) -> DemandHealth:
        observed_at = now or datetime.now(UTC)
        if observed_at.tzinfo is None:
            observed_at = observed_at.replace(tzinfo=UTC)
        current_step = next((step for step in workflow.steps if step.state == "current"), None)
        gate = current_step.gate if current_step else "—"
        evaluation = GateService().evaluate(gate, issue) if gate.startswith("G") else None
        pending = (
            tuple(item.message for item in evaluation.requirements if not item.passed)
            if evaluation else ()
        )
        requested = description_values.get("data desejada para atendimento")
        stage_due_date = self._stage_due_date(issue, workflow.current_status)
        due_date = self._value(issue, "due_date")
        due_text = str(due_date) if due_date else None
        entered = next(
            (
                self._moment(event.created_at)
                for event in reversed(workflow.events)
                if event.new_status == workflow.current_status
            ),
            None,
        )
        if entered is None and workflow.current_status == "Nova":
            entered = self._moment(self._value(issue, "created_on"))
        return DemandHealth(
            stage=workflow.current_stage,
            operational_state=workflow.operational_state or "Regular",
            responsible=self._name(self._value(issue, "assigned_to")),
            expected_role=workflow.expected_owner,
            next_action=workflow.next_action,
            gate=gate,
            gate_state=(
                "Atendido" if evaluation and evaluation.passed else "Pendente"
                if evaluation else "Não aplicável"
            ),
            requested_date=requested,
            stage_due_date=stage_due_date,
            due_date=due_text,
            overdue=self._overdue(due_text, observed_at),
            stage_overdue=self._overdue(stage_due_date, observed_at),
            time_in_state=self._duration(entered, observed_at),
            time_in_complementation=self._time_in_status(
                workflow, "Em Complementação", observed_at
            ),
            time_blocked=self._time_in_status(workflow, "Bloqueada", observed_at),
            pending=pending,
            pending_documents=tuple(
                document.definition.title
                for document in documents
                if document.current and document.status == "PENDENTE"
            ),
        )

    def _time_in_status(
        self, workflow: WorkflowProgress, status: str, now: datetime
    ) -> str | None:
        start = None
        total = timedelta()
        found = False
        for event in workflow.events:
            moment = self._moment(event.created_at)
            if moment is None:
                continue
            if event.new_status == status:
                start = moment
                found = True
            elif event.old_status == status and start is not None:
                total += max(moment - start, timedelta())
                start = None
        if start is not None and workflow.current_status == status:
            total += max(now - start, timedelta())
        return self._format(total) if found else None

    @classmethod
    def _stage_due_date(cls, issue: object, status: str) -> str | None:
        if status == "Em Complementação":
            label = "Prazo sugerido para resposta"
        elif status in {"Planejada", "Em Execução", "Em Correção", "Bloqueada"}:
            label = "Previsão de término"
        else:
            return None
        pattern = re.compile(rf"{re.escape(label)}:\**\s*(\d{{4}}-\d{{2}}-\d{{2}})")
        for journal in reversed(cls._value(issue, "journals") or []):
            match = pattern.search(str(cls._value(journal, "notes") or ""))
            if match:
                return match.group(1)
        return None

    @staticmethod
    def _overdue(value: str | None, now: datetime) -> bool | None:
        if not value:
            return None
        try:
            deadline = datetime.strptime(value, "%Y-%m-%d").date()
        except ValueError:
            return None
        try:
            local_zone = ZoneInfo("America/Cuiaba")
        except ZoneInfoNotFoundError:
            local_zone = timezone(timedelta(hours=-4))
        return now.astimezone(local_zone).date() > deadline

    @classmethod
    def _duration(cls, start: datetime | None, now: datetime) -> str | None:
        return cls._format(max(now - start, timedelta())) if start else None

    @staticmethod
    def _format(duration: timedelta) -> str:
        minutes = int(duration.total_seconds() // 60)
        days, remainder = divmod(minutes, 1440)
        hours, minutes = divmod(remainder, 60)
        if days:
            return f"{days} d {hours} h"
        if hours:
            return f"{hours} h {minutes} min"
        return f"{minutes} min"

    @staticmethod
    def _moment(value: object | None) -> datetime | None:
        if not value or value == "Indisponível":
            return None
        try:
            moment = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
            return moment if moment.tzinfo else moment.replace(tzinfo=UTC)
        except ValueError:
            return None

    @staticmethod
    def _value(item: object | None, name: str) -> object | None:
        return item.get(name) if isinstance(item, dict) else getattr(item, name, None)

    @classmethod
    def _name(cls, item: object | None) -> str:
        return str(cls._value(item, "name") or "Não informado")
