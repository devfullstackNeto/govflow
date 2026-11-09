from types import SimpleNamespace

from fastapi.testclient import TestClient

from app.modules.identity import CurrentUser, DemoRole
from app.web import main
from app.web.services.demand_center_service import DemandCenterService, DemandFilters
from app.web.services.kanban_service import KanbanService

STATUS_IDS = {
    "Nova": 7,
    "Em Triagem": 8,
    "Em Análise": 9,
    "Priorizada": 10,
    "Planejada": 11,
    "Em Execução": 12,
    "Em Validação Técnica": 13,
    "Em Homologação": 14,
    "Pronta para Implantação": 15,
    "Em Complementação": 16,
    "Em Correção": 17,
    "Bloqueada": 18,
    "Suspensa": 19,
}


def issue(
    status: str = "Nova",
    area: str = "CSTI",
    origin: str | None = None,
) -> SimpleNamespace:
    fields = []
    if area:
        fields.append({"id": 1, "name": "Área Solicitante", "value": area})
    fields.extend(
        [
            {"id": 2, "name": "Risco", "value": "Médio"},
            {"id": 3, "name": "Urgência Declarada", "value": "Alta"},
        ]
    )
    return SimpleNamespace(
        id=19,
        subject="Kanban operacional",
        project={"id": 1197, "name": "SEMA Piloto"},
        tracker={"id": 2, "name": "Demanda"},
        status={"id": STATUS_IDS[status], "name": status},
        priority={"id": 2, "name": "Normal"},
        assigned_to={"id": 1377, "name": "Piloto Analista"},
        author={"id": 1, "name": "Demandante"},
        created_on="2026-09-15T12:00:00Z",
        updated_on="2026-09-15T13:00:00Z",
        due_date="2026-10-15",
        description="Descrição real",
        custom_fields=fields,
        journals=(
            [
                {
                    "created_on": "2026-09-15T12:30:00Z",
                    "details": [
                        {
                            "property": "attr",
                            "name": "status_id",
                            "old_value": str(STATUS_IDS[origin]),
                            "new_value": str(STATUS_IDS[status]),
                        }
                    ],
                }
            ]
            if origin
            else []
        ),
        relations=[],
        attachments=[],
    )


class Reader:
    def __init__(
        self,
        source: SimpleNamespace | None = None,
        total_count: int = 1,
    ) -> None:
        self.source = source or issue()
        self.total_count = total_count

    def demand_options(self):
        return (
            [SimpleNamespace(id=1197, name="SEMA Piloto")],
            [SimpleNamespace(id=2, name="Normal")],
            [SimpleNamespace(id=identifier, name=name) for name, identifier in STATUS_IDS.items()],
        )

    def trackers(self):
        return [SimpleNamespace(id=2, name="Demanda")]

    def users(self):
        return [SimpleNamespace(id=1377, firstname="Piloto", login="piloto")]

    def issues_page(self, **_kwargs):
        return SimpleNamespace(issues=[self.source], total_count=self.total_count)

    def issue(self, _issue_id: int):
        return self.source


def analyst() -> CurrentUser:
    return CurrentUser("Piloto Analista", DemoRole.ANALISTA, demo=True)


def test_kanban_uses_central_source_and_official_status_column(monkeypatch) -> None:
    reader = Reader()
    monkeypatch.setattr(main, "_services", lambda: (reader, None, "http://redmine"))
    monkeypatch.setattr(main, "_current_user", lambda _request: analyst())

    response = TestClient(main.app).get("/demands?view=kanban&project_id=1197")

    assert response.status_code == 200
    assert "Kanban PDS" in response.text
    assert 'data-kanban-column="registro"' in response.text
    assert 'data-issue-id="19"' in response.text
    assert 'data-status="Nova"' in response.text
    assert 'data-allowed-targets="triagem"' in response.text
    assert "Piloto Analista" in response.text
    assert "Realizar triagem" in response.text
    assert "Médio" in response.text
    assert "G1" in response.text
    assert "project_id=1197" in response.text
    assert 'data-kanban-focus' in response.text
    assert 'data-kanban-column-toggle' in response.text
    assert 'data-kanban-filter="gate"' in response.text
    assert 'data-kanban-group' in response.text
    assert 'data-kanban-preset-select' in response.text
    assert 'data-gate-state="met"' in response.text
    assert 'data-sidebar-toggle' in response.text
    assert "/static/js/sidebar.js" in response.text


def test_allowed_drag_preflight_returns_existing_action_and_form(monkeypatch) -> None:
    reader = Reader()
    monkeypatch.setattr(main, "_services", lambda: (reader, None, "http://redmine"))
    monkeypatch.setattr(main, "_current_user", lambda _request: analyst())

    response = TestClient(main.app).get(
        "/api/demands/19/kanban-transition?target=triagem&from_status=Nova"
    )

    assert response.status_code == 200
    assert response.json()["action"] == "triage"
    assert response.json()["requires_form"] is True
    assert response.json()["url"] == "/demands/19?action=triage"


def test_kanban_loads_each_column_with_bounded_incremental_fragment(monkeypatch) -> None:
    reader = Reader(total_count=76)
    monkeypatch.setattr(main, "_services", lambda: (reader, None, "http://redmine"))
    monkeypatch.setattr(main, "_current_user", lambda _request: analyst())
    client = TestClient(main.app)

    board = client.get("/demands?view=kanban&project_id=1197")
    fragment = client.get(
        "/demands/kanban-column?column=registro&project_id=1197&page=1"
    )

    assert board.status_code == 200
    assert board.text.count('data-column-exceptional="false"') == 12
    assert 'data-kanban-column="encerramento"' in board.text
    assert 'Página 1 de' not in board.text
    assert fragment.status_code == 200
    assert 'data-kanban-column-fragment' in fragment.text
    assert 'data-column="registro"' in fragment.text
    assert 'data-kanban-card' in fragment.text
    assert '<html' not in fragment.text
    assert 'page=2' in fragment.text


def test_exceptional_action_uses_existing_detail_command_and_not_drag(monkeypatch) -> None:
    reader = Reader(issue(status="Em Triagem"))
    monkeypatch.setattr(main, "_services", lambda: (reader, None, "http://redmine"))
    monkeypatch.setattr(main, "_current_user", lambda _request: analyst())

    response = TestClient(main.app).get("/demands?view=kanban&project_id=1197")

    assert response.status_code == 200
    assert 'data-allowed-targets="analise"' in response.text
    assert 'data-allowed-targets="complementacao"' not in response.text
    assert "⋯ Mais ações" in response.text
    assert '/demands/19?action=request_complement' in response.text
    assert "Solicitar complementação" in response.text


def test_gate_and_role_reject_drag_without_moving_card(monkeypatch) -> None:
    reader = Reader(issue(area=""))
    monkeypatch.setattr(main, "_services", lambda: (reader, None, "http://redmine"))
    monkeypatch.setattr(main, "_current_user", lambda _request: analyst())
    client = TestClient(main.app)

    blocked = client.get(
        "/api/demands/19/kanban-transition?target=triagem&from_status=Nova"
    )
    assert blocked.status_code == 409
    assert blocked.json()["error"] == "gate_blocked"
    assert "Área Solicitante" in blocked.json()["details"][0]

    monkeypatch.setattr(
        main,
        "_current_user",
        lambda _request: CurrentUser("Demandante", DemoRole.DEMANDANTE, demo=True),
    )
    forbidden = client.get(
        "/api/demands/19/kanban-transition?target=triagem&from_status=Nova"
    )
    assert forbidden.status_code == 403
    assert forbidden.json()["error"] == "forbidden"


def test_preflight_opens_form_when_that_form_can_complete_the_gate(monkeypatch) -> None:
    reader = Reader(issue(status="Em Execução"))
    monkeypatch.setattr(main, "_services", lambda: (reader, None, "http://redmine"))
    monkeypatch.setattr(
        main,
        "_current_user",
        lambda _request: CurrentUser("Executor", DemoRole.EXECUTOR, demo=True),
    )

    response = TestClient(main.app).get(
        "/api/demands/19/kanban-transition?target=validacao-tecnica&from_status=Em%20Execu%C3%A7%C3%A3o"
    )

    assert response.status_code == 200
    assert response.json()["action"] == "send_to_validation"
    assert response.json()["requires_form"] is True


def test_stale_card_is_rejected_and_no_transition_endpoint_is_called(monkeypatch) -> None:
    reader = Reader(issue(status="Em Triagem"))
    monkeypatch.setattr(main, "_services", lambda: (reader, None, "http://redmine"))
    monkeypatch.setattr(main, "_current_user", lambda _request: analyst())

    response = TestClient(main.app).get(
        "/api/demands/19/kanban-transition?target=analise&from_status=Nova"
    )

    assert response.status_code == 409
    assert "atualizada no Redmine" in response.json()["message"]


def test_kanban_projection_maps_exceptions_and_reuses_detail_values() -> None:
    reader = Reader(issue(status="Em Complementação", origin="Em Triagem"))
    center = DemandCenterService().list(
        reader,
        DemandFilters(classification="PDS 2.0", view="kanban"),
        "http://redmine",
    )

    board = KanbanService().build(
        center,
        reader,
        CurrentUser("Demandante", DemoRole.DEMANDANTE, demo=True),
    )

    assert board.cards[0].column.label == "Triagem"
    assert board.cards[0].operational_state == "Em Complementação"
    assert all(column.label != "Complementação" for column in board.columns)
    assert board.cards[0].demand.expected_owner == "Demandante"
    assert board.cards[0].demand.next_action == "Responder à solicitação de complementação"
    assert board.cards[0].allowed_targets == ("triagem",)
    assert board.cards[0].primary_action.action == "complement_demand"
    assert board.cards[0].primary_action.label == "Responder complementação"
    assert board.cards[0].exceptional_actions == ()
    assert board.cards[0].indicator == "Pendência"
    assert board.cards[0].gate_state == "pending"


def test_transverse_fragment_projects_card_into_origin_column(monkeypatch) -> None:
    reader = Reader(issue(status="Em Complementação", origin="Em Triagem"))
    monkeypatch.setattr(main, "_services", lambda: (reader, None, "http://redmine"))
    monkeypatch.setattr(
        main,
        "_current_user",
        lambda _request: CurrentUser("Demandante", DemoRole.DEMANDANTE, demo=True),
    )

    response = TestClient(main.app).get(
        "/demands/kanban-column?column=complementacao&project_id=1197"
    )

    assert response.status_code == 200
    assert 'data-column="complementacao"' in response.text
    assert 'data-column="triagem"' in response.text
    assert 'data-operational-state="Em Complementação"' in response.text
    assert '/demands/19?action=complement_demand' in response.text


def test_transverse_states_keep_their_real_origin_macro_stage() -> None:
    scenarios = (
        ("Em Complementação", "Em Análise", "Análise"),
        ("Em Correção", "Em Validação Técnica", "Validação Técnica"),
        ("Bloqueada", "Em Homologação", "Homologação"),
        ("Suspensa", "Priorizada", "Priorização"),
    )

    for status, origin, expected_column in scenarios:
        reader = Reader(issue(status=status, origin=origin))
        center = DemandCenterService().list(
            reader,
            DemandFilters(classification="PDS 2.0", view="kanban"),
            "http://redmine",
        )
        board = KanbanService().build(
            center,
            reader,
            CurrentUser("Administrador", DemoRole.ADMINISTRADOR, demo=True),
        )

        assert board.cards[0].column.label == expected_column
        assert board.cards[0].operational_state == status


def test_suspended_card_stays_in_origin_and_only_authorized_role_can_resume() -> None:
    reader = Reader(issue(status="Suspensa", origin="Priorizada"))
    center = DemandCenterService().list(
        reader,
        DemandFilters(classification="PDS 2.0", view="kanban"),
        "http://redmine",
    )
    allowed = KanbanService().build(
        center, reader, CurrentUser("Governança", DemoRole.GOVERNANCA, demo=True)
    ).cards[0]
    denied = KanbanService().build(
        center, reader, CurrentUser("Demandante", DemoRole.DEMANDANTE, demo=True)
    ).cards[0]

    assert allowed.column.label == "Priorização"
    assert allowed.operational_state == "Suspensa"
    assert allowed.primary_action.action == "resume_demand"
    assert denied.primary_action is None


def test_demo_profiles_expose_the_same_existing_actions_as_detail() -> None:
    scenarios = (
        ("Em Triagem", DemoRole.ANALISTA, ("analise",), {"request_complement"}),
        ("Priorizada", DemoRole.GESTOR, ("planejamento",), {"suspend_demand"}),
        ("Planejada", DemoRole.EXECUTOR, ("execucao",), set()),
        (
            "Em Validação Técnica",
            DemoRole.VALIDADOR,
            ("homologacao",),
            {"reject_to_correction"},
        ),
        (
            "Em Homologação",
            DemoRole.HOMOLOGADOR,
            ("implantacao",),
            {"reject_homologation", "reject_to_correction", "block_homologation"},
        ),
    )

    for status, role, expected_targets, expected_contextual in scenarios:
        reader = Reader(issue(status=status))
        center = DemandCenterService().list(
            reader,
            DemandFilters(classification="PDS 2.0", view="kanban"),
            "http://redmine",
        )
        card = KanbanService().build(
            center,
            reader,
            CurrentUser("Perfil de demonstração", role, demo=True),
        ).cards[0]

        assert card.allowed_targets == expected_targets
        assert {action.action for action in card.exceptional_actions} == expected_contextual


def test_kanban_javascript_never_reparents_card_before_redmine_confirmation() -> None:
    script = TestClient(main.app).get("/static/js/kanban.js")
    styles = TestClient(main.app).get("/static/css/kanban.css")
    detail_script = TestClient(main.app).get("/static/js/demand_actions.js")

    assert script.status_code == 200
    assert "/kanban-transition" in script.text
    assert "appendChild" not in script.text
    assert "window.location.assign(payload.url)" in script.text
    assert "/demands/kanban-page" not in script.text
    assert "/demands/kanban-column" in script.text
    assert "hydrateColumns(mainColumns)" in script.text
    assert "hydrateTransverse" in script.text
    assert "scrollLeft = horizontalPosition" in script.text
    assert "applyFilters" in script.text
    assert "govflow:kanban:" in script.text
    assert ".kanban-card[hidden]" in styles.text
    assert "requestedAction" in detail_script.text


def test_sidebar_toggle_uses_entire_native_button_without_double_binding() -> None:
    client = TestClient(main.app)
    script = client.get("/static/js/sidebar.js")
    styles = client.get("/static/css/layout.css")
    design_system = client.get("/static/css/design-system-v6.css")

    assert script.status_code == 200
    assert "toggle.onclick =" in script.text
    assert "toggle.onpointerdown =" in script.text
    assert "pointerHandled" in script.text
    assert "window.setTimeout" in script.text
    assert 'toggle.addEventListener("click"' not in script.text
    assert 'addEventListener("keydown"' not in script.text
    assert "event.stopPropagation()" in script.text
    assert "lastActivationAt" not in script.text
    assert ".sidebar-toggle > span" in styles.text
    assert "pointer-events: none" in styles.text
    assert ".sidebar-toggle:focus-visible" in styles.text
    assert "scrollbar-width: none" in styles.text
    assert ".sidebar-nav { scrollbar-width: none; }" in design_system.text
    assert ".sidebar-nav::-webkit-scrollbar" in styles.text
