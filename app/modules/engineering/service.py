"""Composição declarativa da POC de engenharia."""

from app.infrastructure.configuration.settings import Settings
from app.modules.engineering.application import EnsureEngineeringPackageForDemand
from app.modules.engineering.domain import TraceabilityDTO
from app.modules.engineering.providers import DemoEnterpriseArchitectProvider


class EnterpriseArchitectUnavailableError(RuntimeError):
    pass


class EngineeringService:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.demo = DemoEnterpriseArchitectProvider()

    def health(self) -> tuple[bool, str]:
        if self.settings.engineering_provider == "demo":
            return True, "Enterprise Architect — Provider de demonstração"
        if self.settings.engineering_provider == "disabled":
            return False, "Enterprise Architect — Não configurado"
        return False, "Enterprise Architect — Indisponível: provider real não configurado"

    def traceability(self, issue_id: int, title: str) -> TraceabilityDTO:
        if self.settings.engineering_provider == "disabled":
            return TraceabilityDTO(issue_id, None, (), "Enterprise Architect — Não configurado")
        if self.settings.engineering_provider != "demo":
            raise EnterpriseArchitectUnavailableError(
                "Enterprise Architect provider não configurado/disponível"
            )
        return EnsureEngineeringPackageForDemand(self.demo).execute(issue_id, title)
