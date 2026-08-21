from app.modules.engineering.application import EnsureEngineeringPackageForDemand
from app.modules.engineering.providers import DemoEnterpriseArchitectProvider


def test_demo_provider_creates_idempotent_traceability() -> None:
    provider = DemoEnterpriseArchitectProvider()
    use_case = EnsureEngineeringPackageForDemand(provider)
    first = use_case.execute(18, "Fluxo completo")
    second = use_case.execute(18, "Fluxo completo")
    assert first.package.external_id == "DEM-18"
    assert len(first.artifacts) == 4
    assert first.artifacts == second.artifacts
