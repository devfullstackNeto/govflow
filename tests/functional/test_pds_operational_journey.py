from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from app.modules.identity import CurrentUser, DemoRole, ProjectRoleAssignment
from app.modules.redmine.application.gate_service import GateBlockedError
from app.modules.redmine.application.governed_operations_service import GovernedOperationsService
from app.modules.redmine.application.models import Issue, IssuePage, IssueStatus, RedmineOverview
from app.modules.redmine.application.workflow_service import (
    RedmineWorkflowService,
    WorkflowTransitionError,
)
from app.web import main
from app.web.services.demand_center_service import DemandCenterService, DemandFilters
from app.web.services.kanban_service import KanbanService
from app.web.services.management_dashboard_service import (
    DashboardFilters,
    ManagementDashboardService,
)
from app.web.services.my_work_service import MyWorkService
from app.web.services.notification_service import NotificationService
from app.web.services.workflow_progress_service import WorkflowProgressService

STAGES = (
    "Nova", "Em Triagem", "Em Análise", "Priorizada", "Planejada", "Em Execução",
    "Em Validação Técnica", "Em Homologação", "Pronta para Implantação", "Implantada",
    "Em Recebimento", "Encerrada", "Em Complementação", "Bloqueada", "Em Correção",
    "Suspensa", "Rejeitada", "Cancelada", "Duplicada",
)


class MemoryRedmine:
    """An isolated Redmine contract with one official issue and its recorded history."""

    def __init__(self):
        self.catalog = [IssueStatus(id=i, name=name) for i, name in enumerate(STAGES, 1)]
        self.current = Issue(
            id=88, subject="Jornada PDS sintética", description="Solicitação sintética validável",
            project={"id": 42, "name": "Projeto sintético"},
            tracker={"id": 2, "name": "Demanda"}, status={"id": 1, "name": "Nova"},
            assigned_to={"id": 5, "name": "Responsável sintético"},
            author={"id": 8, "name": "Demandante sintético"},
            priority={"id": 2, "name": "Normal"}, due_date="2026-11-30",
            updated_on="2026-11-09T10:00:00Z", created_on="2026-11-09T09:00:00Z",
            custom_fields=[
                {"id": 1, "name": "Área Solicitante", "value": "CSTI"},
                {"id": 2, "name": "Urgência Declarada", "value": "Alta"},
                {"id": 3, "name": "Critérios de Aceite", "value": "Consulta disponível"},
            ],
            journals=[],
        )
        self.writes = []

    def issue(self, identifier):
        assert identifier == self.current.id
        return self.current.model_copy(deep=True)

    def update(self, identifier, changes):
        assert identifier == self.current.id
        self.writes.append(changes)
        old = self.current.status["id"]
        new = changes.get("status_id", old)
        self.current.status = next(item.model_dump() for item in self.catalog if item.id == new)
        self.current.journals.append({
            "id": len(self.writes), "created_on": self.current.updated_on,
            "notes": changes.get("notes", ""), "user": {"name": "Operador sintético"},
            "details": [{
                "property": "attr", "name": "status_id",
                "old_value": str(old), "new_value": str(new),
            }],
        })

    def statuses(self):
        return self.catalog

    def trackers(self):
        return [SimpleNamespace(id=2, name="Demanda")]

    def projects(self):
        return [SimpleNamespace(id=42, name="Projeto sintético", identifier="sintetico")]

    def users(self):
        return [SimpleNamespace(id=5, firstname="Responsável sintético", login="sintetico")]

    def demand_options(self):
        return self.projects(), [SimpleNamespace(id=2, name="Normal")], self.catalog

    def issues_page(self, *, limit, offset, status_id=None, project_id=None, **_filters):
        status = self.current.status["id"]
        matches = (
            status_id in (None, "*")
            or status_id == "open" and status != 12
            or status_id == "closed" and status == 12
            or str(status) in str(status_id).split("|")
        )
        total = int(matches and project_id in (None, 42))
        issues = [self.issue(88)] if total and not offset else []
        return IssuePage(issues=issues, total_count=total, limit=limit, offset=offset)

    def overview(self):
        return RedmineOverview(projects=1, users=1, trackers=1, roles=1, statuses=len(STAGES))

    def project_details(self, _project_id):
        return SimpleNamespace(enabled_modules=[])

    def project_memberships(self, _project_id):
        return [SimpleNamespace(user=SimpleNamespace(id=5, name="Responsável sintético"))]

    def project_versions(self, _project_id):
        return []

    def project_categories(self, _project_id):
        return []

    def custom_fields(self):
        return []


def record(title, fields):
    return {"notes": "\n".join([f"## {title}", *(f"**{k}:** {v}" for k, v in fields.items())])}


@pytest.mark.usefixtures("demo_portal")
def test_pds_full_journey_and_shared_official_state(monkeypatch):
    remote = MemoryRedmine()
    workflow = RedmineWorkflowService(remote, remote)
    operations = GovernedOperationsService(workflow)
    analyst = CurrentUser("Analista", DemoRole.ANALISTA)
    visited = [remote.current.status["name"]]

    def move(action, role, destination, fields=None):
        result = workflow.transition(
            88, CurrentUser(role.value, role), action, record_changes=fields
        )
        assert result.issue.status["name"] == destination
        assert remote.writes[-1]["status_id"] == result.target_status_id
        visited.append(destination)

    move("triage", DemoRole.ANALISTA, "Em Triagem")
    with pytest.raises(ValueError, match="justificativa"):
        operations.request_complement(88, analyst, "")
    assert len(remote.writes) == 1
    assert operations.request_complement(88, analyst, "Detalhar o escopo").status["id"] == 13
    requester = CurrentUser("Demandante", DemoRole.DEMANDANTE)
    assert operations.complement_demand(88, requester, "Escopo detalhado").status["id"] == 2
    move("analyze", DemoRole.ANALISTA, "Em Análise")
    move("prioritize", DemoRole.GESTOR, "Priorizada")
    move("plan", DemoRole.GESTOR, "Planejada")
    move("start_execution", DemoRole.EXECUTOR, "Em Execução")
    with pytest.raises(GateBlockedError, match="G4"):
        workflow.transition(88, CurrentUser("Executor", DemoRole.EXECUTOR), "send_to_validation")
    assert remote.current.status["name"] == "Em Execução"
    move("send_to_validation", DemoRole.EXECUTOR, "Em Validação Técnica", record(
        "Conclusão da Execução", dict.fromkeys([
            "Resumo do que foi executado", "Versão, build ou release",
            "Revisão técnica ou por pares", "Testes básicos executados",
            "Critérios aplicáveis verificados", "Evidências técnicas",
        ], "Conferido")
    ))
    move("technical_validate", DemoRole.VALIDADOR, "Em Homologação", record("Validação Técnica", {
        **{f"VT{i:02d} - item sintético": "Conforme" for i in range(1, 11)},
        "Versão validada": "1.0", "Ambiente validado": "Piloto",
        "Resultado dos critérios de aceite": "Conforme",
        "Evidências e referências": "Relatório VT", "Decisão": "Aprovar validação",
    }))
    move("homologate", DemoRole.HOMOLOGADOR, "Pronta para Implantação", record(
        "Homologação", {"Resultado": "Homologada"}
    ))
    move("deploy", DemoRole.HOMOLOGADOR, "Implantada", record("Registro de Implantação", {
        "Plano de implantação": "Aprovado", "Plano de rollback": "Validado",
        "Verificação de segurança": "Conferida", "Preparação da operação": "Concluída",
        "Evidências da implantação": "Relatório de implantação",
        "Resultado da implantação": "Implantada com sucesso",
        "Versão implantada": "1.0", "Monitoramento inicial": "Ativo",
    }))
    move("send_to_receipt", DemoRole.FISCAL, "Em Recebimento", record(
        "Preparação do Recebimento", {
            "Evidências de recebimento": "Aceite anexado", "Aceite da entrega": "Aceita",
            "Medição realizada": "Sim", "Verificação de SLA": "Atendido",
            "Parecer de recebimento": "Favorável", "Documentação conferida": "Sim",
        }
    ))
    move("record_receipt", DemoRole.FISCAL, "Encerrada", record("Encerramento Institucional", {
        "Documentação final": "Disponível", "Pendências remanescentes": "Nenhuma",
        "Transição para operação ou sustentação": "Concluída",
        "Lições aprendidas": "Registradas", "Evidências de encerramento": "Termo final",
    }))
    assert visited == list(STAGES[:12])
    assert len(remote.writes) == len(remote.current.journals) == 13

    monkeypatch.setenv("GOVFLOW_ENGINEERING_PROVIDER", "disabled")
    monkeypatch.setattr(main, "_services", lambda: (remote, None, "http://redmine"))
    monkeypatch.setattr(NotificationService, "refresh_recent", lambda *_args: 0)
    client = TestClient(main.app)
    for path in ("/demands/88", "/demands?view=kanban", "/projects/sintetico?tab=demands"):
        result = client.get(path)
        assert result.status_code == 200
        assert remote.current.subject in result.text
        assert "Encerrada" in result.text
    for path in ("/", "/portfolio"):
        result = client.get(path)
        assert result.status_code == 200
        assert "Projeto sintético" in result.text


def test_configured_alias_keeps_official_label_and_same_stage_across_modules():
    remote = MemoryRedmine()
    remote.current.custom_fields = []
    remote.catalog.append(IssueStatus(id=22, name="Em Teste"))
    remote.current.status = {"id": 22, "name": "Em Teste"}
    user = CurrentUser("Validador", DemoRole.VALIDADOR)
    center = DemandCenterService().list(remote, DemandFilters(), None)
    assert center.issues[0].classification == "PDS 2.0"
    assert center.issues[0].status == "Em Teste"
    board = KanbanService().build(center, remote, user)
    assert board.cards[0].column.macro_state == "Em Validação Técnica"
    assert KanbanService().preview(remote.current, user, "homologacao").action.action == (
        "technical_validate"
    )
    progress = WorkflowProgressService().build(remote.current, remote.catalog)
    assert progress.current_status == "Em Teste"
    assert progress.current_macro_status == "Em Validação Técnica"
    assert progress.recognized
    assert MyWorkService().build(remote, user).validations[0].stage == "Em Teste"


def test_unrelated_blocked_item_does_not_enter_personal_queue():
    remote = MemoryRedmine()
    remote.current.status = {"id": 14, "name": "Bloqueada"}
    user = CurrentUser(
        "Analista", DemoRole.ANALISTA, demo=False, redmine_user_id=17,
        project_roles=(ProjectRoleAssignment(42, frozenset({DemoRole.ANALISTA})),),
    )
    work = MyWorkService().build(remote, user)
    assert work.error is None
    assert not work.blocked


@pytest.mark.parametrize("status", ["Concluído", "Duplicada"])
def test_management_counts_configured_terminal_status_as_closed(status):
    remote = MemoryRedmine()
    remote.current.status = {"id": 22, "name": status}
    dashboard = ManagementDashboardService().build(
        remote, CurrentUser("Governança", DemoRole.GOVERNANCA),
        DashboardFilters(period_days=None),
    )
    metrics = {metric.key: metric.value for metric in dashboard.kpis}
    assert metrics["closed"] == 1
    assert metrics["open"] == 0


def test_duplicate_relation_requires_access_to_both_issues(monkeypatch):
    remote = MemoryRedmine()
    remote.current.status = {"id": 2, "name": "Em Triagem"}
    user = CurrentUser(
        "Analista", DemoRole.ANALISTA, demo=False, redmine_user_id=5,
        project_roles=(ProjectRoleAssignment(42, frozenset({DemoRole.ANALISTA})),),
    )
    original = remote.current.model_copy(update={"id": 99, "project": {"id": 43}})
    issue = remote.issue
    monkeypatch.setattr(remote, "issue", lambda identifier: original if identifier == 99 else (
        issue(identifier)
    ))
    operations = GovernedOperationsService(RedmineWorkflowService(remote, remote))
    with pytest.raises(PermissionError, match="original"):
        operations.mark_duplicate(88, user, 99, "Mesmo escopo")
    assert remote.writes == []
    assert remote.current.status["name"] == "Em Triagem"


def test_reopen_cannot_bypass_registration_gate_via_same_target():
    remote = MemoryRedmine()
    with pytest.raises(WorkflowTransitionError, match="não é permitida"):
        GovernedOperationsService(RedmineWorkflowService(remote, remote)).reopen(
            88, CurrentUser("Admin", DemoRole.ADMINISTRADOR), "Motivo da reabertura"
        )
    assert remote.writes == []
