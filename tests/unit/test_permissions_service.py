from app.modules.identity import CurrentUser, DemoRole, ProjectRoleAssignment
from app.modules.redmine.application.models import Issue
from app.web.services.permissions_service import PermissionCatalogService


def _issue(*, assignee_id: int = 20) -> Issue:
    return Issue(
        id=17002,
        subject="Demanda institucional",
        project={"id": 1197, "name": "Projeto piloto"},
        status={"id": 188, "name": "Em Complementação"},
        priority={"id": 3, "name": "Normal"},
        author={"id": 10, "name": "Demandante"},
        assigned_to={"id": assignee_id, "name": "Analista"},
        description="Descrição confirmada",
        custom_fields=[{"name": "Área Solicitante", "value": "CSTI"}],
        journals=[],
    )


def test_profiles_are_derived_from_central_authorization_and_workflow() -> None:
    service = PermissionCatalogService()
    profiles = {profile.role: profile for profile in service.profiles()}

    assert set(profiles) == set(DemoRole)
    analyst = profiles[DemoRole.ANALISTA]
    assert {"Triagem", "Análise"}.issubset(set(analyst.stages))
    assert {"G1", "G2"}.issubset(set(analyst.gates))
    assert any(action.key == "request_complement" for action in analyst.exceptions)
    assert all(action.key != "homologate" for action in analyst.actions)
    assert "Não executa homologação funcional." in analyst.restrictions


def test_demo_user_summary_changes_with_the_selected_profile() -> None:
    service = PermissionCatalogService()
    requester = service.for_user(CurrentUser("Demo", DemoRole.DEMANDANTE))
    validator = service.for_user(CurrentUser("Demo", DemoRole.VALIDADOR))

    assert requester.roles == ("Demandante",)
    assert validator.roles == ("Validador Técnico",)
    assert "Triagem" in requester.stages
    assert "Validação Técnica" in validator.stages
    assert requester.actions != validator.actions


def test_real_user_summary_preserves_project_memberships() -> None:
    user = CurrentUser(
        "Analista real",
        DemoRole.ANALISTA,
        demo=False,
        redmine_user_id=20,
        project_roles=(
            ProjectRoleAssignment(1197, frozenset({DemoRole.ANALISTA})),
        ),
    )

    summary = PermissionCatalogService().for_user(user, {1197: "Projeto piloto"})

    assert summary.roles == ("Analista CSTI",)
    assert summary.memberships[0].project_name == "Projeto piloto"
    assert summary.memberships[0].roles == ("Analista CSTI",)


def test_demand_context_uses_the_same_backend_authorization() -> None:
    user = CurrentUser(
        "Demandante real",
        DemoRole.DEMANDANTE,
        demo=False,
        redmine_user_id=10,
        project_roles=(
            ProjectRoleAssignment(1197, frozenset({DemoRole.DEMANDANTE})),
        ),
    )

    context = PermissionCatalogService().for_demand(
        user,
        _issue(),
        "Em Complementação",
        "Analista",
        "Demandante",
        "G1",
    )

    assert context.roles == ("Demandante",)
    assert [action.action for action in context.actions] == ["complement_demand"]
    assert context.gate == "G1"
    assert context.gate_state == "Atendido"


def test_unassigned_real_user_receives_sanitized_denial_reason() -> None:
    user = CurrentUser(
        "Analista real",
        DemoRole.ANALISTA,
        demo=False,
        redmine_user_id=30,
        project_roles=(
            ProjectRoleAssignment(1197, frozenset({DemoRole.ANALISTA})),
        ),
    )

    context = PermissionCatalogService().for_demand(
        user,
        _issue(assignee_id=20),
        "Em Triagem",
        "Outro analista",
        "Analista CSTI",
        "G1",
    )

    assert context.actions == ()
    assert any("não está atribuída" in reason for reason in context.unavailable_reasons)
