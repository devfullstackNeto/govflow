from app.modules.identity import (
    AuthorizationService,
    CurrentUser,
    DemoRole,
    ProjectRoleAssignment,
)


def test_roles_are_enforced_by_the_backend_policy() -> None:
    policy = AuthorizationService()
    demandante = CurrentUser("Ana", DemoRole.DEMANDANTE)
    executor = CurrentUser("Eduardo", DemoRole.EXECUTOR)
    homologador = CurrentUser("Gabriela", DemoRole.HOMOLOGADOR)
    assert policy.can(demandante, "create_demand")
    assert not policy.can(demandante, "technical_validation")
    assert not policy.can(executor, "homologate")
    assert policy.can(homologador, "homologate")


def test_institutional_actions_are_centrally_constrained() -> None:
    policy = AuthorizationService()
    demandante = CurrentUser("Ana", DemoRole.DEMANDANTE)
    executor = CurrentUser("Eduardo", DemoRole.EXECUTOR)
    homologador = CurrentUser("Gabriela", DemoRole.HOMOLOGADOR)
    administrator = CurrentUser("Rui", DemoRole.ADMINISTRADOR)

    assert not policy.can(demandante, "technical_validate")
    assert not policy.can(executor, "homologate")
    assert not policy.can(homologador, "start_execution")
    assert not policy.can(CurrentUser("Analista", DemoRole.ANALISTA), "technical_validate")
    assert policy.can(homologador, "homologate_with_reservation")
    assert policy.can(CurrentUser("Fiscal", DemoRole.FISCAL), "record_receipt")
    assert not policy.can(executor, "record_receipt")
    assert policy.can(administrator, "administrative_configuration")


def test_evidence_roles_follow_the_governed_cycle() -> None:
    policy = AuthorizationService()
    allowed = {
        DemoRole.DEMANDANTE,
        DemoRole.ANALISTA,
        DemoRole.EXECUTOR,
        DemoRole.VALIDADOR,
        DemoRole.HOMOLOGADOR,
        DemoRole.ADMINISTRADOR,
    }

    for role in DemoRole:
        assert policy.can(CurrentUser(role.value, role), "add_evidence") is (role in allowed)


def test_real_rbac_requires_project_membership_and_current_assignment() -> None:
    policy = AuthorizationService()
    assignment = ProjectRoleAssignment(1197, frozenset({DemoRole.ANALISTA}))
    analyst = CurrentUser(
        "Analista A",
        DemoRole.ANALISTA,
        demo=False,
        redmine_user_id=1378,
        login="analista.a",
        project_roles=(assignment,),
    )
    own_issue = {
        "project": {"id": 1197},
        "author": {"id": 1376},
        "assigned_to": {"id": 1378},
    }
    another_users_issue = {**own_issue, "assigned_to": {"id": 1377}}
    another_project = {**own_issue, "project": {"id": 9999}}

    assert policy.can(analyst, "triage", own_issue)
    assert not policy.can(analyst, "triage", another_users_issue)
    assert not policy.can(analyst, "view_demand", another_project)
    assert policy.can(analyst, "suspend_demand", own_issue)
    assert not policy.can(analyst, "suspend_demand", another_users_issue)
    assert policy.can(analyst, "resume_demand", own_issue)
    assert not policy.can(analyst, "resume_demand", another_users_issue)


def test_real_requester_can_only_complement_own_issue() -> None:
    requester = CurrentUser(
        "Demandante",
        DemoRole.DEMANDANTE,
        demo=False,
        redmine_user_id=1376,
        login="demandante",
        project_roles=(
            ProjectRoleAssignment(1197, frozenset({DemoRole.DEMANDANTE})),
        ),
    )
    policy = AuthorizationService()

    assert policy.can(
        requester,
        "complement_demand",
        {"project": {"id": 1197}, "author": {"id": 1376}},
    )
    assert not policy.can(
        requester,
        "complement_demand",
        {"project": {"id": 1197}, "author": {"id": 1400}},
    )
