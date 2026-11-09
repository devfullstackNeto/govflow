from types import SimpleNamespace

import httpx
import pytest
from fastapi.testclient import TestClient

from app.web import main
from app.web.services.notification_service import NotificationService


@pytest.fixture(autouse=True)
def isolate_demand_queries_from_notification_refresh(monkeypatch):
    monkeypatch.setattr(NotificationService, "refresh_recent", lambda *_args: 0)


def _issue(issue_id: int = 9) -> SimpleNamespace:
    return SimpleNamespace(
        id=issue_id,
        subject="Demanda real",
        project={"id": 1, "name": "PDS"},
        tracker={"id": 2, "name": "Demanda"},
        status={"id": 1, "name": "Nova"},
        priority={"name": "Normal"},
        assigned_to={"name": "Ana"},
        author={"name": "Carlos"},
        created_on="2026-08-11T10:00:00Z",
        updated_on="2026-08-11T11:00:00Z",
        description="Descrição",
        custom_fields=[{"id": 1, "name": "Área Solicitante", "value": "CSTI"}],
        journals=[],
        relations=[],
    )


class Reader:
    def __init__(self) -> None:
        self.kwargs: dict[str, object] = {}
        self.issue_calls: list[int] = []

    def demand_options(self):
        return (
            [SimpleNamespace(id=1, name="PDS")],
            [SimpleNamespace(id=2, name="Normal")],
            [SimpleNamespace(id=3, name="Nova")],
        )

    def trackers(self):
        return [SimpleNamespace(id=4, name="Demanda")]

    def users(self):
        return [SimpleNamespace(id=5, firstname="Ana", login="ana")]

    def issues_page(self, **kwargs):
        self.kwargs = kwargs
        return SimpleNamespace(issues=[_issue()], total_count=76)

    def issue(self, issue_id):
        self.issue_calls.append(issue_id)
        if issue_id == 404:
            request = httpx.Request("GET", "https://redmine.example/issues/404.json")
            raise httpx.HTTPStatusError("not found", request=request, response=httpx.Response(404))
        return _issue(issue_id)


@pytest.mark.usefixtures("demo_portal")
@pytest.mark.parametrize("text", ["17006", "#17006"])
def test_demand_center_resolves_exact_issue_id_without_subject_search(
    monkeypatch,
    text: str,
) -> None:
    reader = Reader()
    monkeypatch.setattr(main, "_services", lambda: (reader, None, "http://redmine"))

    response = TestClient(main.app).get("/demands", params={"text": text})

    assert response.status_code == 200
    assert reader.issue_calls == [17006]
    assert reader.kwargs == {}
    assert "#17006" in response.text


@pytest.mark.usefixtures("demo_portal")
def test_demand_center_keeps_text_search_for_subject(monkeypatch) -> None:
    reader = Reader()
    monkeypatch.setattr(main, "_services", lambda: (reader, None, "http://redmine"))

    response = TestClient(main.app).get("/demands?text=integração")

    assert response.status_code == 200
    assert reader.issue_calls == []
    assert reader.kwargs["subject"] == "~integração"


def test_direct_issue_accepts_tracker_inside_redmine_multi_id_filter() -> None:
    service = main.DemandCenterService()

    assert service._matches_direct_filters(
        _issue(17006),
        main.DemandFilters(project_id=1),
        "1|2|3|4|5",
    )


@pytest.mark.usefixtures("demo_portal")
def test_demand_center_lists_first_page_without_filters(monkeypatch) -> None:
    reader = Reader()
    monkeypatch.setattr(main, "_services", lambda: (reader, None, "http://redmine"))

    response = TestClient(main.app).get("/demands")

    assert response.status_code == 200
    assert reader.kwargs["offset"] == 0
    assert reader.kwargs["project_id"] is None
    assert reader.kwargs["status_id"] is None


@pytest.mark.usefixtures("demo_portal")
@pytest.mark.parametrize(
    ("query", "project_id", "status_id"),
    [
        ("project_id=3", 3, None),
        ("status_id=2", None, 2),
        ("project_id=3&status_id=2", 3, 2),
    ],
)
def test_demand_center_accepts_independent_project_and_status_filters(
    monkeypatch,
    query: str,
    project_id: int | None,
    status_id: int | None,
) -> None:
    reader = Reader()
    monkeypatch.setattr(main, "_services", lambda: (reader, None, "http://redmine"))

    response = TestClient(main.app).get(f"/demands?{query}")

    assert response.status_code == 200
    assert reader.kwargs["project_id"] == project_id
    assert reader.kwargs["status_id"] == status_id


@pytest.mark.usefixtures("demo_portal")
@pytest.mark.parametrize("query", ["tracker_id=", "priority_id=", "assigned_to_id="])
def test_demand_center_treats_empty_optional_ids_as_no_filter(
    monkeypatch,
    query: str,
) -> None:
    reader = Reader()
    monkeypatch.setattr(main, "_services", lambda: (reader, None, "http://redmine"))

    response = TestClient(main.app).get(f"/demands?{query}")

    assert response.status_code == 200
    assert reader.kwargs["tracker_id"] is None
    assert reader.kwargs["priority_id"] is None
    assert reader.kwargs["assigned_to_id"] is None


@pytest.mark.usefixtures("demo_portal")
def test_demand_center_lists_real_fields_and_combined_filters(monkeypatch) -> None:
    reader = Reader()
    monkeypatch.setattr(main, "_services", lambda: (reader, None, "http://redmine"))

    response = TestClient(main.app).get(
        "/demands?project_id=1&status_id=3&tracker_id=4&priority_id=2&assigned_to_id=5&page=2"
    )

    assert response.status_code == 200
    assert "Central de Demandas" in response.text
    assert "Demanda real" in response.text
    assert "Carlos" in response.text
    assert "http://redmine/issues/9" in response.text
    assert "page=3" in response.text
    assert reader.kwargs["project_id"] == 1
    assert reader.kwargs["status_id"] == 3
    assert reader.kwargs["tracker_id"] == 4
    assert reader.kwargs["priority_id"] == 2
    assert reader.kwargs["assigned_to_id"] == 5


@pytest.mark.usefixtures("demo_portal")
def test_demand_center_preserves_status_filter_and_pagination(monkeypatch) -> None:
    reader = Reader()
    monkeypatch.setattr(main, "_services", lambda: (reader, None, "http://redmine"))

    response = TestClient(main.app).get("/demands?status=open")

    assert response.status_code == 200
    assert reader.kwargs["status_id"] == "open"
    assert "status=open&amp;page=2" in response.text
    assert "Limpar filtros" in response.text


@pytest.mark.usefixtures("demo_portal")
def test_demand_detail_displays_journals_and_redmine_link(monkeypatch) -> None:
    reader = Reader()
    issue = _issue()
    issue.journals = [
        {
            "created_on": "2026-08-11",
            "user": {"name": "Ana"},
            "notes": "Comentário",
            "details": [],
        }
    ]
    reader.issue = lambda _issue_id: issue
    monkeypatch.setattr(main, "_services", lambda: (reader, None, "http://redmine"))

    response = TestClient(main.app).get("/demands/9")

    assert response.status_code == 200
    assert "Histórico" in response.text
    assert "Fluxo institucional" in response.text
    assert "Comentário" in response.text
    assert "Realizar triagem" in response.text
    assert "Próximo papel esperado" in response.text
    assert "Saúde da demanda" in response.text
    assert "Tempo no estado" in response.text
    assert "Documentos pendentes" in response.text
    assert "<dd>Analista CSTI</dd>" in response.text
    assert "http://redmine/issues/9" in response.text
    assert response.text.count("data-stage-open=") == 12
    assert 'id="homologation"' in response.text
    assert 'id="fiscal"' in response.text
    assert "/static/js/demand_actions.js" in response.text


@pytest.mark.usefixtures("demo_portal")
def test_demand_detail_separates_process_documents_and_external_evidence(
    monkeypatch,
) -> None:
    reader = Reader()
    issue = _issue()
    issue.attachments = [
        SimpleNamespace(
            id=71,
            filename="relatorio.pdf",
            filesize=2048,
            content_type="application/pdf",
            description="GovFlow Evidence | origin=Etapa Em Execução",
            content_url="http://redmine/attachments/71",
            created_on="2026-08-27T10:00:00Z",
            author={"name": "Executor"},
        )
    ]
    reader.issue = lambda _issue_id: issue
    monkeypatch.setattr(main, "_services", lambda: (reader, None, "http://redmine"))

    response = TestClient(main.app).get("/demands/9")

    assert response.status_code == 200
    assert "Documentos do processo" in response.text
    assert "Evidências e anexos" in response.text
    assert "relatorio.pdf" in response.text
    assert "Etapa Em Execução" in response.text
    assert "2048 bytes" in response.text
    assert 'href="http://redmine/attachments/71"' in response.text
    assert 'name="evidence" type="file" multiple' in response.text


def test_demand_detail_exposes_only_actions_allowed_for_current_role(monkeypatch) -> None:
    monkeypatch.setattr(main, "_services", lambda: (Reader(), None, "http://redmine"))
    monkeypatch.setattr(
        main,
        "ConfigManager",
        lambda: SimpleNamespace(
            load=lambda: SimpleNamespace(
                demo_mode=True,
                presentation_mode=False,
                engineering_provider="demo",
            )
        ),
    )
    client = TestClient(main.app)
    client.cookies.set("govflow_demo_role", "Analista CSTI")

    response = client.get("/demands/9")

    assert response.status_code == 200
    assert 'data-action-open="triage"' in response.text
    assert 'data-action-open="start_execution"' not in response.text
    assert "Seu papel nesta demanda" in response.text
    assert "Analista CSTI" in response.text
    assert "Avançar para triagem" in response.text
    assert "G1 · Atendido" in response.text


def test_suspended_detail_shows_origin_reason_and_authorized_resume(monkeypatch) -> None:
    reader = Reader()
    issue = _issue()
    issue.status = {"id": 19, "name": "Suspensa"}
    issue.journals = [
        {
            "created_on": "2026-10-14T10:00:00Z",
            "user": {"name": "Ana"},
            "notes": "Motivo da suspensão: Aguardar parecer\nResponsável atual: Ana",
            "details": [
                {
                    "property": "attr",
                    "name": "status_id",
                    "old_value": "9",
                    "new_value": "19",
                }
            ],
        }
    ]
    reader.issue = lambda _issue_id: issue
    reader.demand_options = lambda: (
        [], [], [
            SimpleNamespace(id=9, name="Em Análise"),
            SimpleNamespace(id=19, name="Suspensa"),
        ]
    )
    monkeypatch.setattr(main, "_services", lambda: (reader, None, "http://redmine"))
    monkeypatch.setattr(
        main,
        "ConfigManager",
        lambda: SimpleNamespace(
            load=lambda: SimpleNamespace(
                demo_mode=True,
                presentation_mode=False,
                engineering_provider="demo",
            )
        ),
    )
    client = TestClient(main.app)
    client.cookies.set("govflow_demo_role", "Analista CSTI")

    response = client.get("/demands/9")

    assert response.status_code == 200
    assert "Suspensão na macroetapa Em Análise / Refinamento" in response.text
    assert "Aguardar parecer" in response.text
    assert 'data-action-open="resume_demand"' in response.text
    assert "Motivo da retomada" in response.text

    client.cookies.set("govflow_demo_role", "Demandante")
    denied = client.get("/demands/9")
    assert denied.status_code == 200
    assert 'data-action-open="resume_demand"' not in denied.text


def test_prioritization_dialog_keeps_context_help_and_accessible_footer(monkeypatch) -> None:
    reader = Reader()
    issue = _issue()
    issue.status = {"id": 10, "name": "Priorizada"}
    reader.issue = lambda _issue_id: issue
    monkeypatch.setattr(main, "_services", lambda: (reader, None, "http://redmine"))
    monkeypatch.setattr(
        main,
        "ConfigManager",
        lambda: SimpleNamespace(
            load=lambda: SimpleNamespace(
                demo_mode=True,
                presentation_mode=False,
                engineering_provider="demo",
            )
        ),
    )
    client = TestClient(main.app)
    client.cookies.set("govflow_demo_role", "Analista CSTI")

    response = client.get("/demands/9")

    assert response.status_code == 200
    assert 'class="action-dialog action-dialog-long"' in response.text
    assert "? Ajuda do Planejamento" in response.text
    assert 'class="dialog-body"' in response.text
    assert 'data-help-mode="nonblocking"' in response.text


def test_all_institutional_action_dialogs_use_internal_viewport_scroll() -> None:
    styles = TestClient(main.app).get("/static/css/demands.css")

    assert styles.status_code == 200
    assert ".action-dialog { max-height: calc(100dvh - 24px); }" in styles.text
    assert ".action-dialog .dialog-shell {" in styles.text
    assert "flex-direction: column" in styles.text
    assert "flex: 1 1 auto" in styles.text
    assert "overscroll-behavior: contain" in styles.text
    assert "scrollbar-width: thin" in styles.text


@pytest.mark.parametrize(
    ("status_id", "status_name", "role", "action", "expected"),
    [
        (
            10,
            "Priorizada",
            "Analista CSTI",
            "plan",
            "conduz a demanda de Priorizada para Planejada",
        ),
        (11, "Planejada", "Administrador", "start_execution", "valida o G3 existente"),
    ],
)
def test_priority_and_planning_dialogs_use_inherited_structured_context(
    monkeypatch,
    status_id: int,
    status_name: str,
    role: str,
    action: str,
    expected: str,
) -> None:
    reader = Reader()
    issue = _issue()
    issue.status = {"id": status_id, "name": status_name}
    issue.custom_fields.append(
        {
            "id": 12,
            "name": "Critérios de Aceite",
            "value": (
                "## Critérios de aceite estruturados — GovFlow v1\n"
                "1. [Obrigatório] Permitir consulta"
            ),
        }
    )
    reader.issue = lambda _issue_id: issue
    monkeypatch.setattr(main, "_services", lambda: (reader, None, "http://redmine"))
    monkeypatch.setattr(
        main,
        "ConfigManager",
        lambda: SimpleNamespace(
            load=lambda: SimpleNamespace(
                demo_mode=True,
                presentation_mode=False,
                engineering_provider="demo",
            )
        ),
    )
    client = TestClient(main.app)
    client.cookies.set("govflow_demo_role", role)

    response = client.get("/demands/9")

    assert response.status_code == 200
    assert f'data-action-open="{action}"' in response.text
    assert "Resumo herdado" in response.text
    assert "Indicadores" in response.text
    assert "Permitir consulta" in response.text
    assert expected in response.text


@pytest.mark.usefixtures("demo_portal")
def test_demand_detail_shows_journal_limitation_when_not_returned(monkeypatch) -> None:
    monkeypatch.setattr(main, "_services", lambda: (Reader(), None, "http://redmine"))

    response = TestClient(main.app).get("/demands/9")

    assert response.status_code == 200
    assert "O Redmine não retornou eventos de histórico" in response.text


def test_prioritize_dialog_prefills_demand_and_exposes_advisory_wsjf(monkeypatch) -> None:
    reader = Reader()
    issue = _issue()
    issue.status = {"id": 9, "name": "Em Análise"}
    issue.description = (
        "Problema atual: Consolidação manual dos indicadores\n"
        "Público beneficiado: Gestores e servidores\n"
        "Situação existente: Dados dispersos\n"
        "Impacto percebido: Alto\n"
        "Risco: Médio\n"
        "Benefício: Redução de esforço manual\n"
        "Data prevista: 2026-10-15"
    )
    issue.custom_fields.extend(
        [
            {"id": 2, "name": "Objetivo", "value": "Centralizar indicadores"},
            {"id": 3, "name": "Benefício Esperado", "value": "Decisão mais rápida"},
            {"id": 4, "name": "Urgência Declarada", "value": "Alta"},
        ]
    )
    issue.attachments = []
    reader.issue = lambda _issue_id: issue
    monkeypatch.setattr(main, "_services", lambda: (reader, None, "http://redmine"))
    monkeypatch.setattr(
        main,
        "ConfigManager",
        lambda: SimpleNamespace(
            load=lambda: SimpleNamespace(
                demo_mode=True,
                presentation_mode=False,
                engineering_provider="demo",
            )
        ),
    )
    client = TestClient(main.app)
    client.cookies.set("govflow_demo_role", "Analista CSTI")

    response = client.get("/demands/9")

    assert response.status_code == 200
    assert 'data-action-open="prioritize"' in response.text
    assert "Síntese da demanda" in response.text
    assert "Consolidação manual dos indicadores" in response.text
    assert "Centralizar indicadores" in response.text
    assert 'data-wsjf-component="business_value"' in response.text
    assert 'data-wsjf-score' in response.text
    assert "Apoio à decisão — sujeito à validação institucional." in response.text
    assert "Recomendação da análise" in response.text
    assert 'name="record__final_priority"' in response.text
    assert '<option value="2" selected>Normal</option>' in response.text
    assert "não substitui, a decisão institucional" in response.text


def test_prioritize_dialog_reads_wizard_values_from_compacted_description(monkeypatch) -> None:
    reader = Reader()
    issue = _issue()
    issue.status = {"id": 9, "name": "Em Análise"}
    issue.description = (
        "## Necessidade Problema atual: Falha recorrente Pessoas afetadas: Servidores "
        "Situação existente: Processo manual Benefício: Transparência "
        "Impacto percebido: Alto Risco: Médio Evidências: protocolo 123 "
        "## Classificação Prioridade: 3"
    )
    reader.issue = lambda _issue_id: issue
    monkeypatch.setattr(main, "_services", lambda: (reader, None, "http://redmine"))
    monkeypatch.setattr(
        main,
        "ConfigManager",
        lambda: SimpleNamespace(
            load=lambda: SimpleNamespace(
                demo_mode=True,
                presentation_mode=False,
                engineering_provider="demo",
            )
        ),
    )
    client = TestClient(main.app)
    client.cookies.set("govflow_demo_role", "Analista CSTI")

    response = client.get("/demands/9")

    assert response.status_code == 200
    assert "<dt>Impacto percebido</dt><dd>Alto</dd>" in response.text
    assert "<dt>Benefício principal</dt><dd>Transparência</dd>" in response.text
    assert "Falha recorrente" in response.text


def test_complement_response_form_accepts_evidence_from_requester(monkeypatch) -> None:
    reader = Reader()
    issue = _issue()
    issue.status = {"id": 22, "name": "Em Complementação"}
    reader.issue = lambda _issue_id: issue
    monkeypatch.setattr(main, "_services", lambda: (reader, None, "http://redmine"))
    monkeypatch.setattr(
        main,
        "ConfigManager",
        lambda: SimpleNamespace(
            load=lambda: SimpleNamespace(
                demo_mode=True,
                presentation_mode=False,
                engineering_provider="demo",
            )
        ),
    )
    client = TestClient(main.app)
    client.cookies.set("govflow_demo_role", "Demandante")

    response = client.get("/demands/9")

    assert response.status_code == 200
    assert "Evidências da complementação" in response.text
    assert 'id="complement-response-evidence-9"' in response.text
    assert "<dt>Etapa atual</dt><dd>Triagem</dd>" in response.text
    assert 'data-operational-state="Em Complementação"' in response.text
    assert "Etapa 3 de 12" in response.text
    assert "Etapa 13 de 12" not in response.text


def test_analyze_dialog_becomes_complement_evaluation_after_response(monkeypatch) -> None:
    reader = Reader()
    issue = _issue()
    issue.status = {"id": 8, "name": "Em Triagem"}
    issue.attachments = [
        SimpleNamespace(
            id=72,
            filename="resposta.pdf",
            filesize=2048,
            content_type="application/pdf",
            description="GovFlow Evidence | origin=Etapa Em Complementação",
            content_url="http://redmine/attachments/72",
            created_on="2026-09-08T13:47:00Z",
            author={"name": "Demandante"},
        )
    ]
    issue.journals = [
        {
            "created_on": "2026-09-08T13:44:46Z",
            "user": {"name": "Analista"},
            "notes": (
                "Operação governada — Pendências: "
                "Motivo da complementação: Escopo pouco claro\n"
                "O que precisa ser complementado: Delimitar o escopo\n"
                "Orientação ao Demandante: Informar processos abrangidos\n"
                "Prazo sugerido para resposta: 2026-09-10"
            ),
            "details": [],
        },
        {
            "created_on": "2026-09-08T13:46:26Z",
            "user": {"name": "Demandante"},
            "notes": "Operação governada — Complementação respondida: Escopo delimitado.",
            "details": [],
        },
    ]
    reader.issue = lambda _issue_id: issue
    monkeypatch.setattr(main, "_services", lambda: (reader, None, "http://redmine"))
    monkeypatch.setattr(
        main,
        "ConfigManager",
        lambda: SimpleNamespace(
            load=lambda: SimpleNamespace(
                demo_mode=True,
                presentation_mode=False,
                engineering_provider="demo",
            )
        ),
    )
    client = TestClient(main.app)
    client.cookies.set("govflow_demo_role", "Analista CSTI")

    response = client.get("/demands/9")

    assert response.status_code == 200
    assert "Avaliar complementação" in response.text
    assert "Verificar resposta do Demandante" in response.text
    assert "Escopo pouco claro" in response.text
    assert "Escopo delimitado." in response.text
    assert "resposta.pdf" in response.text
    assert response.text.count("data-evaluation-check=") == 6
    assert "Complementação parcialmente atendida" in response.text


@pytest.mark.usefixtures("demo_portal")
def test_demand_detail_handles_not_found_and_redmine_unavailable(monkeypatch) -> None:
    reader = Reader()
    monkeypatch.setattr(main, "_services", lambda: (reader, None, "http://redmine"))
    not_found = TestClient(main.app).get("/demands/404")

    class UnavailableReader(Reader):
        def demand_options(self):
            raise httpx.ConnectError("offline")

    monkeypatch.setattr(main, "_services", lambda: (UnavailableReader(), None, "http://redmine"))
    unavailable = TestClient(main.app).get("/demands")

    assert not_found.status_code == 404
    assert "Demanda não encontrada" in not_found.text
    assert unavailable.status_code == 200
    assert "Dados indisponíveis" in unavailable.text


@pytest.mark.usefixtures("demo_portal")
def test_workflow_demo_lists_live_demands_without_writing(monkeypatch) -> None:
    monkeypatch.setattr(main, "_services", lambda: (Reader(), None, "http://redmine"))

    response = TestClient(main.app).get("/demo/workflow")

    assert response.status_code == 200
    assert "Demonstração ponta a ponta" in response.text
    assert 'href="/demands/9"' in response.text
