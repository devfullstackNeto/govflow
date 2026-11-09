"""Indicadores gerenciais derivados exclusivamente das issues PDS do Redmine."""

from __future__ import annotations

import logging
import sqlite3
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from time import monotonic
from zoneinfo import ZoneInfo

import httpx

from app.modules.identity import AuthorizationService, CurrentUser
from app.modules.monitoring.store import MonitorStore
from app.modules.monitoring.worker import configured_projects
from app.modules.redmine.application.gate_service import GateService, GateState
from app.modules.redmine.application.issue_classification_service import (
    IssueClassification,
    IssueClassificationService,
)
from app.modules.redmine.application.pds_status import canonical_status
from app.modules.redmine.application.read_service import RedmineReadService
from app.web.services.scoped_redmine_reader import ScopedRedmineReader
from app.web.services.workflow_progress_service import (
    MAIN_FLOW,
    STAGE_EXPERIENCE,
    TRANSVERSE_STATUSES,
    WorkflowProgressService,
)

LOGGER = logging.getLogger(__name__)
PAGE_SIZE = 100
MAX_SCAN_ROWS = 50_000
MAX_SCAN_SECONDS = 45
CUIABA = ZoneInfo("America/Cuiaba")


class IncompleteManagementScan(ValueError):
    """The scan did not establish a complete authorized population."""


@dataclass(frozen=True)
class IndicatorDefinition:
    key: str
    name: str
    objective: str
    formula: str
    source: str
    period: str
    segmentations: tuple[str, ...]
    limitations: str | None = None


@dataclass(frozen=True)
class DashboardFilters:
    period_days: int | None = 90
    project_id: int | None = None
    area: str | None = None
    assigned_to_id: int | None = None
    status: str | None = None
    priority_id: int | None = None
    risk: str | None = None
    gate: str | None = None
    inactivity: str | None = None


@dataclass(frozen=True)
class Metric:
    key: str
    label: str
    value: int | float | None
    display: str
    tone: str = "neutral"
    note: str | None = None


@dataclass(frozen=True)
class Distribution:
    label: str
    value: int
    percent: float


@dataclass(frozen=True)
class InactiveDemand:
    id: int
    subject: str
    age: int


@dataclass(frozen=True)
class ProjectPortfolioRow:
    id: int
    name: str
    identifier: str
    open_demands: int
    overdue: int
    blocked: int
    priority: str
    progress: int | None
    wip: int
    lead_time: str
    pending_gates: int | None
    risks: int
    updated_at: str
    inactive: int | None = None


@dataclass(frozen=True)
class DashboardOptions:
    projects: tuple[object, ...] = ()
    priorities: tuple[object, ...] = ()
    statuses: tuple[object, ...] = ()
    users: tuple[object, ...] = ()
    areas: tuple[str, ...] = ()
    risks: tuple[str, ...] = ()


@dataclass(frozen=True)
class ManagementDashboard:
    filters: DashboardFilters
    kpis: tuple[Metric, ...]
    flow_metrics: tuple[Metric, ...]
    process_health: tuple[Metric, ...]
    distributions: dict[str, tuple[Distribution, ...]]
    portfolio: tuple[ProjectPortfolioRow, ...]
    definitions: tuple[IndicatorDefinition, ...]
    options: DashboardOptions
    global_scope: bool
    scope_label: str
    loaded_count: int
    total_available: int
    truncated: bool
    error: str | None = None
    issues: tuple[object, ...] = ()
    inactivity: tuple[Metric, ...] = ()
    inactive_issues: tuple[InactiveDemand, ...] = ()


class ManagementDashboardService:
    """Aplica uma única definição de métricas ao Dashboard, Portfólio e Projeto 360."""

    DEFINITIONS = (
        IndicatorDefinition(
            "total",
            "Demandas totais",
            "Dimensionar o volume PDS no recorte.",
            "Contagem de issues do tracker Demanda após os filtros.",
            "Redmine /issues.json",
            "Recorte selecionado",
            ("projeto", "área", "responsável", "etapa", "prioridade", "risco", "gate"),
        ),
        IndicatorDefinition(
            "wip",
            "WIP",
            "Evidenciar trabalho ainda não encerrado.",
            "Demandas do recorte cujo status não está fechado.",
            "Status real da issue no Redmine",
            "Posição atual",
            ("projeto", "etapa", "responsável"),
        ),
        IndicatorDefinition(
            "throughput",
            "Throughput",
            "Medir entregas concluídas no período.",
            "Transições para Encerrada ocorridas no período.",
            "Journals de status do Redmine",
            "Período selecionado",
            ("projeto", "área"),
            "Exige journals completos das issues encerradas.",
        ),
        IndicatorDefinition(
            "lead_time",
            "Lead time",
            "Medir o tempo do registro ao encerramento.",
            "Mediana entre criação e transição para Encerrada.",
            "created_on e journals do Redmine",
            "Demandas encerradas no recorte",
            ("projeto", "área", "prioridade"),
            "Não usa updated_on como substituto da data de encerramento.",
        ),
        IndicatorDefinition(
            "cycle_time",
            "Cycle time",
            "Medir o tempo entre início da execução e encerramento.",
            "Mediana entre entrada em Em Execução e Encerrada.",
            "Journals de status do Redmine",
            "Demandas encerradas no recorte",
            ("projeto", "prioridade"),
            "Exige histórico completo de transições.",
        ),
        IndicatorDefinition(
            "stage_time",
            "Tempo por macroetapa",
            "Identificar gargalos do processo.",
            "Mediana entre entrada e saída de cada macroetapa.",
            "Journals de status do Redmine",
            "Período selecionado",
            ("projeto", "macroetapa"),
            "Exige histórico completo de transições.",
        ),
        IndicatorDefinition(
            "gate_health",
            "Gates pendentes",
            "Evidenciar impedimentos formais à próxima transição.",
            "Avaliação do gate associado ao status atual.",
            "GateService, campos, checklists e journals da issue",
            "Posição atual",
            ("projeto", "gate"),
            "Gates que dependem de journals não são inferidos pela listagem resumida.",
        ),
    )

    def build(
        self,
        reader: RedmineReadService | None,
        user: CurrentUser,
        filters: DashboardFilters | None = None,
        *,
        settings=None,
    ) -> ManagementDashboard:
        selected = filters or DashboardFilters()
        if reader is None:
            return self._empty(selected, user, "Redmine não configurado.")
        if not user.demo and not isinstance(reader, ScopedRedmineReader):
            reader = ScopedRedmineReader(reader, user)
        try:
            projects, priorities, statuses = reader.demand_options()
            projects = self._visible_projects(projects, user)
            tracker = IssueClassificationService().tracker_filter(
                IssueClassification.PDS,
                reader.trackers(),
            )
            if not tracker:
                return self._empty(
                    selected, user, "O catálogo Redmine não confirmou o tracker PDS.",
                )
            now = datetime.now(UTC)
            issues, total_available = self._load_issues(reader, selected, tracker, now)
            issues = self._apply_filters(issues, selected, now)
            activity, inactive, observed_projects = self._inactivity(
                issues, settings, now, user.demo, selected.inactivity,
            )
            if selected.inactivity == "inactive":
                issues = [issue for issue in issues if self._value(issue, "id") in inactive]
            users = {
                self._nested_id(issue, "assigned_to"): self._name(self._value(issue, "assigned_to"))
                for issue in issues if self._nested_id(issue, "assigned_to")
            }
            areas = self._distinct_field(issues, ("área solicitante", "area solicitante", "área"))
            risks = self._distinct_field(issues, ("risco", "criticidade", "nível de risco"))
            gate_states = self._gate_states(issues)
            options = DashboardOptions(
                tuple(projects),
                tuple(priorities),
                tuple(statuses),
                tuple(
                    {"id": identifier, "firstname": name}
                    for identifier, name in sorted(users.items(), key=lambda pair: pair[1])
                ),
                areas,
                risks,
            )
            return ManagementDashboard(
                selected,
                self._kpis(issues, gate_states),
                self._flow_metrics(issues),
                self._health(issues, gate_states),
                self._distributions(issues),
                self._portfolio(projects, issues, gate_states, inactive, observed_projects),
                self.DEFINITIONS,
                options,
                self._global_scope(user),
                self._scope_label(user),
                len(issues),
                total_available,
                False,
                issues=tuple(issues),
                inactivity=activity,
                inactive_issues=tuple(
                    InactiveDemand(
                        identifier, str(self._value(issue, "subject")), inactive[identifier],
                    )
                    for issue in issues
                    if (identifier := self._value(issue, "id")) in inactive
                ),
            )
        except IncompleteManagementScan:
            return self._empty(
                selected, user, "Consulta incompleta. Restrinja o recorte e consulte novamente.",
            )
        except (httpx.HTTPError, KeyError, TypeError, ValueError, AttributeError) as error:
            LOGGER.warning("Falha sanitizada no dashboard gerencial: %s", type(error).__name__)
            return self._empty(
                selected,
                user,
                "Não foi possível consultar os indicadores reais no Redmine.",
            )

    def _load_issues(self, reader, filters, tracker_id, now):
        issues: list[object] = []
        seen: set[int] = set()
        deadline = monotonic() + MAX_SCAN_SECONDS
        projects = (
            reader.management_projects(filters.project_id)
            if isinstance(reader, ScopedRedmineReader) else (filters.project_id,)
        )
        query = {}
        live_reader = (
            isinstance(reader, RedmineReadService)
            or getattr(reader, "supports_creation_filter", False)
        )
        if filters.period_days and live_reader:
            first_day = now.astimezone(CUIABA).date() - timedelta(days=filters.period_days - 1)
            first_instant = datetime.combine(
                first_day, datetime.min.time(), tzinfo=CUIABA,
            ).astimezone(UTC)
            query["created_on"] = ">=" + first_instant.strftime("%Y-%m-%dT%H:%M:%SZ")
        tracker_ids = {int(identifier) for identifier in tracker_id.split("|")}
        for project in projects:
            offset = 0
            total = None
            while total is None or offset < total:
                if monotonic() >= deadline:
                    raise IncompleteManagementScan()
                page = reader.issues_page(
                    limit=PAGE_SIZE, offset=offset, project_id=project, status_id="*",
                    tracker_id=tracker_id, priority_id=filters.priority_id,
                    assigned_to_id=filters.assigned_to_id, sort="id:asc",
                    **query,
                )
                if total is None:
                    total = page.total_count
                    if total < 0 or len(issues) + total > MAX_SCAN_ROWS:
                        raise IncompleteManagementScan()
                count = len(page.issues)
                if (
                    monotonic() >= deadline or page.total_count != total
                    or getattr(page, "offset", offset) != offset
                    or (not count and offset < total) or offset + count > total
                    or count > PAGE_SIZE
                ):
                    raise IncompleteManagementScan()
                for issue in page.issues:
                    identifier = self._value(issue, "id")
                    if type(identifier) is not int or identifier <= 0 or identifier in seen:
                        raise IncompleteManagementScan()
                    if live_reader and self._nested_id(issue, "tracker") not in tracker_ids:
                        raise IncompleteManagementScan()
                    seen.add(identifier)
                    issues.append(issue)
                offset += count
        issues.sort(key=lambda issue: (
            self._date(self._value(issue, "updated_on")) or datetime.min.replace(tzinfo=UTC),
            self._value(issue, "id"),
        ), reverse=True)
        return issues, len(issues)

    def _apply_filters(self, issues, filters, now):
        since = (
            now.astimezone(CUIABA).date() - timedelta(days=filters.period_days - 1)
            if filters.period_days else None
        )
        result = []
        for issue in issues:
            status = self._name(self._value(issue, "status"))
            stage = WorkflowProgressService.macro_stage_label(status)
            if filters.project_id and self._nested_id(issue, "project") != filters.project_id:
                continue
            if (
                filters.assigned_to_id
                and self._nested_id(issue, "assigned_to") != filters.assigned_to_id
            ):
                continue
            if filters.priority_id:
                priority = self._value(issue, "priority")
                try:
                    observed_priority = int(self._value(priority, "id") or 0)
                except (TypeError, ValueError):
                    observed_priority = 0
                if observed_priority != filters.priority_id:
                    continue
            if filters.status and filters.status not in {status, stage}:
                continue
            if (
                filters.area
                and self._field(issue, "área solicitante", "area solicitante", "área")
                != filters.area
            ):
                continue
            if (
                filters.risk
                and self._field(issue, "risco", "criticidade", "nível de risco") != filters.risk
            ):
                continue
            if filters.gate and self._gate_for_status(status) != filters.gate:
                continue
            if since:
                created = self._date(self._value(issue, "created_on"))
                if created is None or not since <= created.astimezone(CUIABA).date() <= (
                    now.astimezone(CUIABA).date()
                ):
                    continue
            result.append(issue)
        return result

    def _inactivity(self, issues, settings, now, demo, selection):
        if demo or not getattr(settings, "monitor_project_ids", None):
            return (), {}, set()
        allowed = set(configured_projects(settings))
        scoped = {
            issue.id: issue for issue in issues
            if self._nested_id(issue, "project") in allowed and not self._is_closed(issue)
        }
        if not scoped:
            return (), {}, set()
        path = Path(settings.notification_store_path)
        if not path.is_file():
            return (), {}, set()
        try:
            rows, events = MonitorStore.management_snapshot(path, tuple(scoped))
        except sqlite3.Error:
            LOGGER.warning("Projeção de inatividade indisponível")
            return (), {}, set()
        current = {}
        inactive = {}
        for row in rows:
            issue = scoped[row["issue"]]
            if (
                row["project"] != self._nested_id(issue, "project")
                or row["owner"] != (self._nested_id(issue, "assigned_to") or 0)
                or row["state"] != self._name(self._value(issue, "status"))
                or row["disposition"] not in {
                    "em acompanhamento", "inativa", "destinatário indisponível",
                    "gestor indisponível",
                }
                or row["observed"] < now.timestamp() - 7 * 86400
            ):
                continue
            current[row["issue"]] = row
            if row["level"] or row["disposition"] != "em acompanhamento":
                inactive[row["issue"]] = row["age"]
        if not current:
            return (), {}, set()
        if selection == "inactive":
            current = {identifier: current[identifier] for identifier in inactive}
        event_counts = defaultdict(set)
        queue_counts = Counter()
        for event in events:
            if event["issue"] in current:
                event_counts[event["kind"]].add(event["issue"])
                queue_counts[event["status"]] += event["quantity"]
        values = (
            ("monitored", "Demandas observadas", len(current)),
            ("inactive", "Demandas inativas na última observação", len(inactive)),
            ("alerted", "Demandas com primeiro aviso", len(event_counts["inactivity"])),
            ("reminders", "Demandas com lembrete", len(event_counts["inactivity_reminder"])),
            ("escalations", "Demandas escalonadas", len(event_counts["inactivity_escalation"])),
            ("smtp_pending", "Mensagens pendentes", sum(queue_counts[s] for s in (
                "queued", "leased", "sending",
            ))),
            (
                "smtp_failed", "Falhas ou bloqueios SMTP",
                queue_counts["dead"] + queue_counts["blocked"],
            ),
            ("smtp_uncertain", "Envios incertos", queue_counts["uncertain"]),
        )
        return (
            tuple(Metric(key, label, value, str(value)) for key, label, value in values),
            inactive,
            {row["project"] for row in current.values()},
        )

    def _kpis(self, issues, gate_states):
        today = datetime.now(CUIABA).date()
        due_soon = sum(
            not self._is_closed(issue)
            and (due := self._date(self._value(issue, "due_date"))) is not None
            and today <= due.date() <= today + timedelta(days=7)
            for issue in issues
        )
        statuses = Counter(self._name(self._value(issue, "status")) for issue in issues)
        open_count = sum(not self._is_closed(issue) for issue in issues)
        pending_gates = sum(state == "Pendente" for state in gate_states.values())
        blocked_gates = sum(
            self._name(self._value(issue, "status")) == "Bloqueada"
            and gate_states.get(int(self._value(issue, "id") or 0)) == "Pendente"
            for issue in issues
        )
        return (
            Metric("total", "Demandas totais", len(issues), str(len(issues)), "primary"),
            Metric("open", "Demandas abertas", open_count, str(open_count), "primary"),
            Metric(
                "closed",
                "Demandas encerradas",
                len(issues) - open_count,
                str(len(issues) - open_count),
            ),
            Metric(
                "blocked", "Bloqueadas", statuses["Bloqueada"], str(statuses["Bloqueada"]), "danger"
            ),
            Metric(
                "complement",
                "Em complementação",
                statuses["Em Complementação"],
                str(statuses["Em Complementação"]),
                "warning",
            ),
            Metric(
                "correction",
                "Em correção",
                statuses["Em Correção"],
                str(statuses["Em Correção"]),
                "warning",
            ),
            Metric(
                "overdue", "Atrasadas", self._overdue(issues), str(self._overdue(issues)), "danger"
            ),
            Metric("due_soon", "Vencem em até 7 dias", due_soon, str(due_soon), "warning"),
            Metric(
                "unassigned",
                "Sem responsável",
                self._unassigned(issues),
                str(self._unassigned(issues)),
                "warning",
            ),
            Metric(
                "pending",
                "Com pendência",
                self._pending(issues),
                str(self._pending(issues)),
                "warning",
            ),
            Metric(
                "high_priority",
                "Alta / Urgente",
                self._high_priority(issues),
                str(self._high_priority(issues)),
            ),
            Metric(
                "pending_gates", "Gates pendentes", pending_gates, str(pending_gates), "warning"
            ),
            Metric(
                "blocked_gates",
                "Gates bloqueados",
                blocked_gates,
                str(blocked_gates),
                "danger",
            ),
        )

    def _flow_metrics(self, issues):
        wip = sum(not self._is_closed(issue) for issue in issues)
        insufficient = "dados insuficientes"
        return (
            Metric("wip", "WIP", wip, str(wip), "primary", "Demandas PDS ainda abertas."),
            Metric(
                "throughput",
                "Throughput",
                None,
                insufficient,
                note="A listagem não contém a transição de encerramento.",
            ),
            Metric(
                "lead_time",
                "Lead time",
                None,
                insufficient,
                note="Não há data confiável de encerramento sem journals completos.",
            ),
            Metric(
                "cycle_time",
                "Cycle time",
                None,
                insufficient,
                note="Entradas e saídas da Execução exigem journals completos.",
            ),
            Metric(
                "stage_time",
                "Tempo por macroetapa",
                None,
                insufficient,
                note="A listagem resumida não contém todo o histórico de status.",
            ),
            Metric(
                "blocked_time",
                "Tempo em bloqueio",
                None,
                insufficient,
                note="Exige eventos de entrada e saída do estado.",
            ),
            Metric(
                "complement_time",
                "Tempo em complementação",
                None,
                insufficient,
                note="Exige eventos de entrada e saída do estado.",
            ),
            Metric(
                "rework",
                "Taxa de retorno / retrabalho",
                None,
                insufficient,
                note="Exige journals completos de transição.",
            ),
        )

    def _health(self, issues, gate_states):
        pending_homologation = sum(
            canonical_status(self._name(self._value(issue, "status"))) == "Em Homologação"
            for issue in issues
        )
        acceptance_missing = sum(not self._has_acceptance(issue) for issue in issues)
        inconsistent = sum(self._inconsistent(issue) for issue in issues)
        unknown_gates = sum(state == "Dados insuficientes" for state in gate_states.values())
        return (
            Metric(
                "unassigned",
                "Sem responsável",
                self._unassigned(issues),
                str(self._unassigned(issues)),
                "warning",
            ),
            Metric(
                "acceptance",
                "Sem critérios de aceite",
                acceptance_missing,
                str(acceptance_missing),
                "warning",
            ),
            Metric(
                "gate_pending",
                "Gates pendentes",
                sum(v == "Pendente" for v in gate_states.values()),
                str(sum(v == "Pendente" for v in gate_states.values())),
                "warning",
            ),
            Metric(
                "gate_unknown",
                "Gates sem evidência suficiente",
                unknown_gates,
                str(unknown_gates),
                "neutral",
            ),
            Metric(
                "gate_blocked",
                "Gates em demanda bloqueada",
                sum(
                    self._name(self._value(issue, "status")) == "Bloqueada"
                    and gate_states.get(int(self._value(issue, "id") or 0)) == "Pendente"
                    for issue in issues
                ),
                str(
                    sum(
                        self._name(self._value(issue, "status")) == "Bloqueada"
                        and gate_states.get(int(self._value(issue, "id") or 0)) == "Pendente"
                        for issue in issues
                    )
                ),
                "danger",
            ),
            Metric(
                "pending_homologation",
                "Homologações pendentes",
                pending_homologation,
                str(pending_homologation),
            ),
            Metric(
                "documents",
                "Documentos obrigatórios pendentes",
                None,
                "dados insuficientes",
                note="Anexos não são retornados na listagem resumida.",
            ),
            Metric(
                "inconsistent",
                "Status / responsável inconsistentes",
                inconsistent,
                str(inconsistent),
                "warning",
            ),
        )

    def _distributions(self, issues):
        counters = {
            "status": Counter(self._name(self._value(issue, "status")) for issue in issues),
            "entries": Counter(
                created.astimezone(CUIABA).strftime("%Y-%m")
                for issue in issues
                if (created := self._date(self._value(issue, "created_on"))) is not None
            ),
            "stage": Counter(
                WorkflowProgressService.macro_stage_label(self._name(self._value(issue, "status")))
                for issue in issues
            ),
            "priority": Counter(self._name(self._value(issue, "priority")) for issue in issues),
            "area": Counter(
                self._field(issue, "área solicitante", "area solicitante", "área")
                or "Não informada"
                for issue in issues
            ),
            "risk": Counter(
                self._field(issue, "risco", "criticidade", "nível de risco") or "Não informado"
                for issue in issues
            ),
            "assignee": Counter(self._name(self._value(issue, "assigned_to")) for issue in issues),
            "project": Counter(self._name(self._value(issue, "project")) for issue in issues),
            "aging": Counter(
                self._aging_bucket(issue) for issue in issues if not self._is_closed(issue)
            ),
        }
        return {
            key: tuple(
                Distribution(label, value, round(value * 100 / counter.total(), 1))
                for label, value in (
                    sorted(counter.items())[-12:] if key == "entries" else counter.most_common(12)
                )
            )
            for key, counter in counters.items()
        }

    def _portfolio(self, projects, issues, gate_states, inactive, observed_projects):
        grouped = defaultdict(list)
        for issue in issues:
            grouped[self._nested_id(issue, "project")].append(issue)
        rows = []
        for project in projects:
            project_id = getattr(project, "id", None)
            if project_id is None:
                continue
            project_id = int(project_id)
            project_issues = grouped.get(project_id, [])
            if not project_issues:
                continue
            open_issues = [issue for issue in project_issues if not self._is_closed(issue)]
            priorities = Counter(
                self._name(self._value(issue, "priority")) for issue in open_issues
            )
            stage_indexes = [self._stage_index(issue) for issue in project_issues]
            rows.append(
                ProjectPortfolioRow(
                    project_id,
                    str(getattr(project, "name")),
                    str(getattr(project, "identifier")),
                    len(open_issues),
                    self._overdue(project_issues),
                    sum(
                        self._name(self._value(issue, "status")) == "Bloqueada"
                        for issue in project_issues
                    ),
                    priorities.most_common(1)[0][0] if priorities else "Não informada",
                    round(sum(stage_indexes) * 100 / (len(stage_indexes) * (len(MAIN_FLOW) - 1)))
                    if stage_indexes
                    else None,
                    len(open_issues),
                    "dados insuficientes",
                    sum(
                        gate_states.get(int(self._value(issue, "id") or 0)) == "Pendente"
                        for issue in project_issues
                    ),
                    sum(
                        bool(self._field(issue, "risco", "criticidade", "nível de risco"))
                        for issue in project_issues
                    ),
                    max(
                        (str(self._value(issue, "updated_on") or "") for issue in project_issues),
                        default="Não informada",
                    ),
                    sum(self._value(issue, "id") in inactive for issue in project_issues)
                    if project_id in observed_projects else None,
                )
            )
        return tuple(
            sorted(rows, key=lambda row: (row.blocked, row.overdue, row.open_demands), reverse=True)
        )

    def _gate_states(self, issues):
        states = {}
        service = GateService()
        for issue in issues:
            identifier = int(self._value(issue, "id") or 0)
            gate = self._gate_for_status(self._name(self._value(issue, "status")))
            if not gate:
                states[identifier] = "Não aplicável"
                continue
            try:
                evaluation = service.evaluate(gate, issue)
            except AttributeError:
                states[identifier] = "Dados insuficientes"
                continue
            requirement_states = {requirement.state for requirement in evaluation.requirements}
            states[identifier] = (
                "Dados insuficientes"
                if GateState.UNKNOWN in requirement_states
                else "Atendido"
                if evaluation.passed
                else "Pendente"
            )
        return states

    @staticmethod
    def _gate_for_status(status):
        macro = WorkflowProgressService.macro_status(status, [])
        gate = STAGE_EXPERIENCE.get(macro, (None, None, None, None))[3]
        return gate if gate and gate != "—" else None

    def _visible_projects(self, projects, user):
        values = list(projects)
        if user.demo or self._global_scope(user):
            return values
        return [project for project in values if int(getattr(project, "id")) in user.project_ids]

    @staticmethod
    def _global_scope(user):
        return user.demo and AuthorizationService().can(user, "view_governance")

    def _scope_label(self, user):
        if self._global_scope(user):
            return "Visão executiva global autorizada"
        if user.demo:
            return "Escopo de homologação do perfil simulado"
        return "Projetos associados às memberships do usuário"

    def _empty(self, filters, user, error):
        return ManagementDashboard(
            filters,
            (),
            (),
            (),
            {},
            (),
            self.DEFINITIONS,
            DashboardOptions(),
            self._global_scope(user),
            self._scope_label(user),
            0,
            0,
            False,
            error,
        )

    def _overdue(self, issues):
        today = datetime.now(CUIABA).date()
        return sum(
            not self._is_closed(issue)
            and (due := self._date(self._value(issue, "due_date"))) is not None
            and due.date() < today
            for issue in issues
        )

    def _unassigned(self, issues):
        return sum(
            self._value(issue, "assigned_to") in (None, {}, "")
            for issue in issues
            if not self._is_closed(issue)
        )

    def _pending(self, issues):
        return sum(
            self._name(self._value(issue, "status")) in TRANSVERSE_STATUSES for issue in issues
        )

    def _high_priority(self, issues):
        return sum(
            self._name(self._value(issue, "priority")).casefold() in {"alta", "urgente", "imediata"}
            for issue in issues
        )

    def _has_acceptance(self, issue):
        return bool(self._field(issue, "critérios de aceite", "criterios de aceite"))

    def _inconsistent(self, issue):
        status = self._name(self._value(issue, "status"))
        return int(
            not self._is_closed(issue)
            and self._value(issue, "assigned_to") in (None, {}, "")
            and status not in {"Em Complementação", "Suspensa"}
        )

    def _aging_bucket(self, issue):
        created = self._date(self._value(issue, "created_on"))
        if created is None:
            return "Sem data"
        days = (datetime.now(UTC) - created).days
        if days <= 7:
            return "0–7 dias"
        if days <= 30:
            return "8–30 dias"
        if days <= 90:
            return "31–90 dias"
        return "Mais de 90 dias"

    def _stage_index(self, issue):
        status = WorkflowProgressService.macro_status(self._name(self._value(issue, "status")), [])
        return MAIN_FLOW.index(status) if status in MAIN_FLOW else 0

    def _distinct_field(self, issues, names):
        return tuple(
            sorted(
                {value for issue in issues if (value := self._field(issue, *names))},
                key=str.casefold,
            )
        )

    def _field(self, issue, *names):
        accepted = {name.casefold() for name in names}
        for field in self._value(issue, "custom_fields") or []:
            if str(self._value(field, "name") or "").casefold() in accepted:
                value = self._value(field, "value")
                if isinstance(value, list):
                    return ", ".join(str(item) for item in value)
                return str(value).strip() if value not in (None, "") else None
        return None

    def _is_closed(self, issue):
        status = self._value(issue, "status")
        closed = self._value(status, "is_closed")
        return (
            bool(closed)
            if closed is not None
            else canonical_status(self._name(status))
            in {"Encerrada", "Rejeitada", "Cancelada", "Duplicada"}
        )

    @staticmethod
    def _date(value):
        if not value:
            return None
        try:
            parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
            return parsed if parsed.tzinfo else parsed.replace(tzinfo=UTC)
        except ValueError:
            return None

    @staticmethod
    def _value(item, name):
        return item.get(name) if isinstance(item, dict) else getattr(item, name, None)

    def _name(self, item):
        return str(self._value(item, "name") or "Não informado")

    def _nested_id(self, issue, name):
        value = self._value(issue, name)
        identifier = self._value(value, "id") if value else None
        try:
            return int(identifier)
        except (TypeError, ValueError):
            return None
