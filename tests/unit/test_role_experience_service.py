from app.modules.identity import CurrentUser, DemoRole
from app.web.services.role_experience_service import RoleExperienceService


def test_every_institutional_role_has_a_task_oriented_experience() -> None:
    service = RoleExperienceService()

    experiences = {
        role: service.for_user(CurrentUser("Pessoa", role)) for role in DemoRole
    }

    assert len(experiences) == 9
    assert experiences[DemoRole.DEMANDANTE].can_create_demand is True
    assert experiences[DemoRole.ANALISTA].attention_label.startswith("Demandas aguardando")
    assert experiences[DemoRole.HOMOLOGADOR].focus_statuses == ("Em Homologação",)
    assert experiences[DemoRole.GOVERNANCA].show_governance is True
    assert experiences[DemoRole.ADMINISTRADOR].show_admin is True


def test_non_admin_profiles_do_not_receive_administration_navigation() -> None:
    service = RoleExperienceService()

    for role in DemoRole:
        experience = service.for_user(CurrentUser("Pessoa", role))
        assert experience.show_admin is (role is DemoRole.ADMINISTRADOR)


def test_contextual_actions_respect_status_and_backend_authorization() -> None:
    service = RoleExperienceService()
    analyst = CurrentUser("Analista", DemoRole.ANALISTA)
    requester = CurrentUser("Demandante", DemoRole.DEMANDANTE)

    analyst_actions = service.contextual_actions(analyst, "Em Triagem")
    requester_actions = service.contextual_actions(requester, "Em Triagem")

    assert [action.action for action in analyst_actions] == [
        "analyze",
        "request_complement",
    ]
    assert analyst_actions[1].requires_reason is True
    assert requester_actions == ()


def test_analysis_can_request_and_requester_can_answer_complement() -> None:
    service = RoleExperienceService()
    analyst = CurrentUser("Analista", DemoRole.ANALISTA)
    requester = CurrentUser("Demandante", DemoRole.DEMANDANTE)

    assert [item.action for item in service.contextual_actions(analyst, "Em Análise")] == [
        "prioritize",
        "request_complement",
        "suspend_demand",
    ]
    complement = service.contextual_actions(requester, "Em Complementação")
    assert [item.action for item in complement] == ["complement_demand"]
    assert complement[0].requires_reason is True


def test_homologation_actions_never_exceed_existing_rbac_grants() -> None:
    service = RoleExperienceService()
    user = CurrentUser("Homologador", DemoRole.HOMOLOGADOR)

    actions = service.contextual_actions(user, "Em Homologação")

    assert [action.action for action in actions] == [
        "homologate",
        "homologate_with_reservation",
        "reject_homologation",
        "reject_to_correction",
        "block_homologation",
    ]
    assert actions[1].requires_reason is True


def test_post_deployment_actions_are_restricted_to_expected_roles() -> None:
    service = RoleExperienceService()
    fiscal = CurrentUser("Fiscal", DemoRole.FISCAL)
    executor = CurrentUser("Executor", DemoRole.EXECUTOR)

    assert [item.action for item in service.contextual_actions(fiscal, "Implantada")] == [
        "send_to_receipt"
    ]
    assert service.contextual_actions(executor, "Implantada") == ()


def test_correction_and_blocked_resume_reuse_existing_workflow_targets() -> None:
    service = RoleExperienceService()
    executor = CurrentUser("Executor", DemoRole.EXECUTOR)

    assert [item.action for item in service.contextual_actions(executor, "Em Correção")] == [
        "send_to_validation",
    ]
    assert [item.action for item in service.contextual_actions(executor, "Bloqueada")] == [
        "resume_execution"
    ]
