from app.modules.identity import AuthorizationService, CurrentUser, DemoRole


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
