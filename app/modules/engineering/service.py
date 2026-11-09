"""Composição declarativa da POC de engenharia."""

from urllib.parse import urlsplit

from app.infrastructure.configuration.identity_policy import institutional
from app.infrastructure.configuration.settings import Settings
from app.modules.engineering.application import EnsureEngineeringPackageForDemand
from app.modules.engineering.domain import (
    EngineeringHealthDTO,
    EngineeringRepositoryPort,
    TraceabilityDTO,
)
from app.modules.engineering.enterprise_architect import EnterpriseArchitectRepository
from app.modules.engineering.exceptions import EngineeringIntegrationError
from app.modules.engineering.providers import DemoEnterpriseArchitectProvider


class EnterpriseArchitectUnavailableError(RuntimeError):
    pass


class EngineeringService:
    def __init__(
        self,
        settings: Settings,
        repository: EngineeringRepositoryPort | None = None,
    ) -> None:
        self.settings = settings
        self.demo = DemoEnterpriseArchitectProvider()
        self.repository = repository or self._repository()

    def _repository(self) -> EnterpriseArchitectRepository | None:
        if self.settings.engineering_provider != "enterprise_architect":
            return None
        if not self.settings.enterprise_architect_endpoint:
            return None
        if institutional(self.settings):
            endpoint = urlsplit(self.settings.enterprise_architect_endpoint)
            if (
                endpoint.scheme != "https" or not endpoint.hostname or endpoint.username
                or endpoint.password or endpoint.query or endpoint.fragment
                or not self.settings.enterprise_architect_verify_tls
                or not self.settings.enterprise_architect_token
            ):
                return None
        return EnterpriseArchitectRepository(
            self.settings.enterprise_architect_endpoint,
            self.settings.enterprise_architect_token,
            timeout=self.settings.enterprise_architect_timeout,
            verify_tls=self.settings.enterprise_architect_verify_tls,
            failure_threshold=self.settings.enterprise_architect_circuit_failures,
            reset_seconds=self.settings.enterprise_architect_circuit_reset_seconds,
        )

    def health_status(self) -> EngineeringHealthDTO:
        if self.settings.engineering_provider == "demo":
            return self.demo.health()
        if self.settings.engineering_provider == "disabled":
            return EngineeringHealthDTO(
                "NÃO CONFIGURADO", "Integração Enterprise Architect desabilitada.", "EA"
            )
        if self.repository is None:
            return EngineeringHealthDTO(
                "NÃO CONFIGURADO", "Endpoint do EA Integration Agent ausente.", "EA REAL"
            )
        try:
            return self.repository.health()
        except EngineeringIntegrationError:
            return EngineeringHealthDTO(
                "INDISPONÍVEL", "Engenharia temporariamente indisponível.", "EA REAL"
            )

    def health(self) -> tuple[bool, str]:
        status = self.health_status()
        return status.available, f"{status.provider} — {status.status}: {status.detail}"

    def traceability(self, issue_id: int, title: str) -> TraceabilityDTO:
        if self.settings.engineering_provider == "disabled":
            return TraceabilityDTO(issue_id, None, (), "Enterprise Architect — Não configurado")
        if self.settings.engineering_provider == "demo":
            return EnsureEngineeringPackageForDemand(self.demo).execute(issue_id, title)
        if self.repository is None:
            raise EnterpriseArchitectUnavailableError(
                "Enterprise Architect provider não configurado/disponível"
            )
        try:
            return self.repository.traceability(issue_id)
        except EngineeringIntegrationError as error:
            raise EnterpriseArchitectUnavailableError(
                "Engenharia temporariamente indisponível"
            ) from error
