"""Projeção Kanban do workflow PDS oficial, sem estado próprio."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path

import httpx
from starlette.exceptions import HTTPException

from app.infrastructure.parsers import parse_yaml_file
from app.modules.identity import CurrentUser
from app.modules.redmine.application.gate_service import GateEvaluation, GateService
from app.modules.redmine.application.issue_classification_service import (
    IssueClassification,
    IssueClassificationService,
)
from app.modules.redmine.application.workflow_service import RedmineWorkflowService
from app.web.services.demand_center_service import DemandCenterData, DemandView
from app.web.services.role_experience_service import ContextualAction, RoleExperienceService
from app.web.services.workflow_progress_service import WorkflowProgressService


@dataclass(frozen=True)
class KanbanColumn:
    key: str
    label: str
    macro_state: str
    gate: str
    exceptional: bool = False


@dataclass(frozen=True)
class KanbanCard:
    demand: DemandView
    column: KanbanColumn
    risk: str
    due_date: str
    time_in_state: str
    gate: str
    gate_state: str
    indicator: str | None
    operational_state: str | None
    primary_action: ContextualAction | None
    allowed_targets: tuple[str, ...]
    exceptional_actions: tuple[ContextualAction, ...]


@dataclass(frozen=True)
class KanbanBoard:
    columns: tuple[KanbanColumn, ...]
    cards: tuple[KanbanCard, ...]

    def cards_for(self, column: KanbanColumn) -> tuple[KanbanCard, ...]:
        return tuple(card for card in self.cards if card.column.key == column.key)


@dataclass(frozen=True)
class KanbanTransitionPreview:
    action: ContextualAction
    target: KanbanColumn
    gate: GateEvaluation | None


class KanbanService:
    """Deriva colunas e movimentos somente do workflow e RBAC existentes."""

    MAIN_COLUMNS = (
        KanbanColumn("registro", "Registro", "Registrada", "G1"),
        KanbanColumn("triagem", "Triagem", "Em Triagem", "G1"),
        KanbanColumn("analise", "Análise", "Em Análise / Refinamento", "G2"),
        KanbanColumn("priorizacao", "Priorização", "Priorizada / Backlog", "G2"),
        KanbanColumn("planejamento", "Planejamento", "Planejada / Autorizada", "G3"),
        KanbanColumn("execucao", "Execução", "Em Execução", "G4"),
        KanbanColumn(
            "validacao-tecnica", "Validação Técnica", "Em Validação Técnica", "G5"
        ),
        KanbanColumn("homologacao", "Homologação", "Em Homologação", "G6"),
        KanbanColumn("implantacao", "Implantação", "Pronta para Implantação", "G6"),
        KanbanColumn(
            "producao-monitoramento",
            "Produção / Monitoramento",
            "Em Produção / Monitoramento",
            "G7",
        ),
        KanbanColumn("recebimento", "Recebimento", "Em Recebimento", "G8"),
        KanbanColumn("encerramento", "Encerramento", "Encerrada", "G8"),
    )
    TRANSVERSE_COLUMNS = (
        KanbanColumn("complementacao", "Complementação", "Em Complementação", "G1", True),
        KanbanColumn("correcao", "Correção", "Em Correção", "G4", True),
        KanbanColumn("bloqueada", "Bloqueada", "Bloqueada", "—", True),
        KanbanColumn("suspensa", "Suspensa", "Suspensa", "—", True),
    )
    TERMINAL_COLUMNS = (
        KanbanColumn("rejeitada", "Rejeitada", "Rejeitada", "—", True),
        KanbanColumn("cancelada", "Cancelada", "Cancelada", "—", True),
        KanbanColumn("duplicada", "Duplicada", "Duplicada", "—", True),
    )
    COLUMNS = MAIN_COLUMNS + TERMINAL_COLUMNS
    STATE_COLUMNS = MAIN_COLUMNS + TRANSVERSE_COLUMNS + TERMINAL_COLUMNS
    TRANSVERSE_KEYS = frozenset(column.key for column in TRANSVERSE_COLUMNS)
    FALLBACK_ORIGINS = {
        "complementacao": "triagem",
        "correcao": "execucao",
        "bloqueada": "execucao",
        "suspensa": "analise",
    }

    def __init__(self, workflow_path: Path = Path("configs/sema/pds_workflow.yaml")) -> None:
        self._aliases = self._load_aliases(workflow_path)
        self._by_macro = {column.macro_state: column for column in self.STATE_COLUMNS}
        self._by_key = {column.key: column for column in self.STATE_COLUMNS}

    def build(
        self,
        center: DemandCenterData,
        reader: object | None,
        user: CurrentUser,
    ) -> KanbanBoard:
        cards = []
        for demand in center.issues:
            if demand.classification != "PDS 2.0":
                continue
            source = center.source_issues.get(demand.id)
            state_column = self.column_for_status(demand.status)
            if state_column is None:
                continue
            if source is None or state_column.key in self.TRANSVERSE_KEYS:
                try:
                    refreshed = self._source_issue(reader, demand.id)
                except HTTPException as error:
                    if error.status_code in {403, 404}:
                        continue
                    raise
                if refreshed is not None:
                    if self._name(self._value(refreshed, "status")) != demand.status:
                        continue
                    source = refreshed
            column = self._display_column(state_column, source, center.statuses)
            actions = RoleExperienceService().contextual_actions(user, demand.status, source)
            allowed_targets = tuple(
                dict.fromkeys(
                    target.key
                    for action in actions
                    if (target := self.target_for_action(action.action)) is not None
                    and not target.exceptional
                )
            )
            exceptional_actions = tuple(
                action
                for action in actions
                if (target := self.target_for_action(action.action)) is not None
                and (state_column.exceptional or target.exceptional)
            )
            primary_action = next(
                (
                    action
                    for action in actions
                    if (
                        demand.status == "Em Complementação"
                        and action.action == "complement_demand"
                    )
                    or (demand.status == "Suspensa" and action.action == "resume_demand")
                ),
                None,
            )
            if primary_action is not None:
                exceptional_actions = tuple(
                    action for action in exceptional_actions if action != primary_action
                )
            gate = self._current_gate(source, actions, column)
            cards.append(
                KanbanCard(
                    demand=demand,
                    column=column,
                    risk=self._field(source, ("Risco", "Risco e Criticidade")),
                    due_date=self._due_date(source),
                    time_in_state=self._time_in_state(source, demand),
                    gate=gate.gate if gate else column.gate,
                    gate_state=self._gate_state(column, gate),
                    indicator=self._indicator(demand.status, gate),
                    operational_state=(
                        demand.status if state_column.key in self.TRANSVERSE_KEYS else None
                    ),
                    primary_action=primary_action,
                    allowed_targets=allowed_targets,
                    exceptional_actions=exceptional_actions,
                )
            )
        return KanbanBoard(self.COLUMNS, tuple(cards))

    def preview(
        self,
        issue: object,
        user: CurrentUser,
        target_key: str,
    ) -> KanbanTransitionPreview:
        if IssueClassificationService().classify(issue) is not IssueClassification.PDS:
            raise ValueError("Somente demandas PDS podem ser movimentadas neste Kanban.")
        status = self._name(self._value(issue, "status"))
        current = self.column_for_status(status)
        target = self.column(target_key)
        if current is None or target is None:
            raise ValueError(
                "O status atual ou a coluna de destino não pertence ao PDS configurado."
            )
        actions = RoleExperienceService().contextual_actions(user, status, issue)
        action = next(
            (
                item
                for item in actions
                if self.target_for_action(item.action) == target
            ),
            None,
        )
        if action is None:
            raise PermissionError(
                f"A transição de {current.label} para {target.label} não está disponível "
                "para seu papel, responsabilidade ou status atual."
            )
        gate = GateService().for_action(action.action, issue)
        return KanbanTransitionPreview(action, target, gate)

    def column_for_status(self, status: str) -> KanbanColumn | None:
        macro = next(
            (macro for macro, aliases in self._aliases.items() if status in aliases),
            None,
        )
        return self._by_macro.get(macro or "")

    def target_for_action(self, action: str) -> KanbanColumn | None:
        target = RedmineWorkflowService.target_state_for_action(action)
        return self._by_macro.get(target or "")

    def column(self, key: str) -> KanbanColumn | None:
        return self._by_key.get(key)

    def status_names_for_column(self, key: str) -> tuple[str, ...]:
        column = self.column(key)
        return self._aliases.get(column.macro_state, ()) if column else ()

    def _source_issue(self, reader: object | None, issue_id: int) -> object | None:
        if reader is None:
            return None
        try:
            return reader.issue(issue_id)
        except httpx.HTTPStatusError as error:
            if error.response.status_code in {403, 404}:
                raise HTTPException(error.response.status_code) from error
            return None
        except (AttributeError, httpx.HTTPError, KeyError, TypeError, ValueError):
            return None

    def _current_gate(
        self,
        issue: object | None,
        actions: tuple[ContextualAction, ...],
        column: KanbanColumn,
    ) -> GateEvaluation | None:
        if issue is None:
            return None
        for action in actions:
            evaluation = GateService().for_action(action.action, issue)
            if evaluation is not None and evaluation.gate == column.gate:
                return evaluation
        return None

    @staticmethod
    def _indicator(status: str, gate: GateEvaluation | None) -> str | None:
        if status in {"Bloqueada", "Suspensa", "Em Correção", "Em Complementação"}:
            return "Pendência"
        if gate is not None and not gate.passed:
            return "Gate bloqueado"
        return None

    @staticmethod
    def _gate_state(column: KanbanColumn, gate: GateEvaluation | None) -> str:
        if gate is not None:
            return "met" if gate.passed else "blocked"
        if column.gate == "—":
            return "none"
        return "pending"

    def _display_column(
        self,
        state_column: KanbanColumn,
        issue: object | None,
        statuses: list[object],
    ) -> KanbanColumn:
        if state_column.key not in self.TRANSVERSE_KEYS:
            return state_column
        origin = (
            WorkflowProgressService().build(issue, statuses).current_macro_status
            if issue is not None
            else None
        )
        origin_column = self.column_for_status(origin) if origin else None
        if origin_column is not None and origin_column.key not in self.TRANSVERSE_KEYS:
            return origin_column
        return self._by_key[self.FALLBACK_ORIGINS[state_column.key]]

    def _field(self, issue: object | None, names: tuple[str, ...]) -> str:
        for field in self._value(issue, "custom_fields") or []:
            if str(self._value(field, "name") or "").casefold() in {
                name.casefold() for name in names
            }:
                value = self._value(field, "value")
                if value not in (None, "", [], {}):
                    return str(value)
        return "Não informado"

    def _due_date(self, issue: object | None) -> str:
        value = self._value(issue, "due_date")
        if value:
            return str(value)
        description = str(self._value(issue, "description") or "")
        marker = "Data prevista:"
        if marker in description:
            return description.split(marker, 1)[1].split()[0].strip()
        return "Não informado"

    def _time_in_state(self, issue: object | None, demand: DemandView) -> str:
        status_id = self._nested_id(issue, "status")
        entered = None
        for journal in reversed(self._value(issue, "journals") or []):
            changed_here = any(
                self._value(detail, "property") == "attr"
                and self._value(detail, "name") == "status_id"
                and str(self._value(detail, "new_value")) == str(status_id)
                for detail in self._value(journal, "details") or []
            )
            if changed_here:
                entered = self._value(journal, "created_on")
                break
        entered = entered or self._value(issue, "created_on") or demand.created_at
        try:
            moment = datetime.fromisoformat(str(entered).replace("Z", "+00:00"))
            if moment.tzinfo is None:
                moment = moment.replace(tzinfo=UTC)
            elapsed = max(datetime.now(UTC) - moment, timedelta(0))
            days = elapsed.days
            if days:
                return f"{days} d"
            hours = max(int(elapsed.total_seconds() // 3600), 0)
            if hours:
                return f"{hours} h"
            return f"{max(int(elapsed.total_seconds() // 60), 0)} min"
        except (TypeError, ValueError):
            return "Não confirmado"

    @staticmethod
    def _load_aliases(path: Path) -> dict[str, tuple[str, ...]]:
        document = parse_yaml_file(path)
        states = document.get("spec", {}).get("states", {}) if isinstance(document, dict) else {}
        return {
            str(macro): tuple(str(alias) for alias in aliases)
            for macro, aliases in states.items()
            if isinstance(aliases, list)
        }

    @staticmethod
    def _value(item: object | None, name: str) -> object | None:
        if item is None:
            return None
        return item.get(name) if isinstance(item, dict) else getattr(item, name, None)

    def _name(self, item: object | None) -> str:
        return str(self._value(item, "name") or "Não informado")

    def _nested_id(self, item: object | None, name: str) -> int | None:
        try:
            return int(self._value(self._value(item, name), "id"))
        except (TypeError, ValueError):
            return None
