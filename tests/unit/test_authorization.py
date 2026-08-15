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
