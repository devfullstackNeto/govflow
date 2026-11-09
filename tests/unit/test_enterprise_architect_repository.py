from types import SimpleNamespace

import httpx
import pytest

from app.infrastructure.configuration.settings import Settings
from app.modules.engineering.domain import EngineeringArtifactDTO
from app.modules.engineering.enterprise_architect import EnterpriseArchitectRepository
from app.modules.engineering.exceptions import (
    EngineeringAuthenticationError,
    EngineeringContractError,
    EngineeringUnavailableError,
)
from app.modules.engineering.service import EngineeringService


def _repository(handler, **values) -> EnterpriseArchitectRepository:
    client = httpx.Client(transport=httpx.MockTransport(handler))
    return EnterpriseArchitectRepository(
        "https://ea-agent.internal/v1",
        "sensitive-token",
        client=client,
        **values,
    )


def test_real_repository_reads_traceability_with_correlation_and_auth() -> None:
    observed = {}

    def handler(request: httpx.Request) -> httpx.Response:
        observed["path"] = request.url.path
        observed["correlation"] = request.headers.get("X-Correlation-ID")
        observed["authorization"] = request.headers.get("Authorization")
        return httpx.Response(
            200,
            json={
                "package": {"id": "PKG-42", "name": "Demanda 42"},
                "artifacts": [
                    {"id": "REQ-42", "name": "Consultar dados", "kind": "Requirement"}
                ],
            },
        )

    trace = _repository(handler).traceability(42)

    assert observed == {
        "path": "/v1/demands/42/engineering",
        "correlation": observed["correlation"],
        "authorization": "Bearer sensitive-token",
    }
    assert observed["correlation"]
    assert trace.provider_status == "EA REAL"
    assert trace.package and trace.package.external_id == "PKG-42"
    assert trace.artifacts[0].external_id == "REQ-42"


def test_real_repository_creates_context_and_supported_artifact() -> None:
    requests: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request.url.path)
        if request.url.path.endswith("/context"):
            return httpx.Response(200, json={"package": {"id": "PKG-7", "name": "D7"}})
        return httpx.Response(
            201,
            json={
                "artifact": {"id": "REQ-7", "name": "Requisito", "kind": "Requirement"}
            },
        )

    repository = _repository(handler)
    package = repository.get_or_create_package(7, "D7")
    artifact = repository.get_or_create_artifact(
        package,
        EngineeringArtifactDTO("REQ-7", "Requisito", "Requirement", 7),
    )

    assert requests == ["/v1/demands/7/engineering/context", "/v1/requirements"]
    assert artifact.external_id == "REQ-7"


def test_real_repository_sanitizes_authentication_error() -> None:
    repository = _repository(lambda request: httpx.Response(401, json={"secret": "x"}))

    with pytest.raises(EngineeringAuthenticationError, match="recusou a autenticação") as error:
        repository.traceability(1)

    assert "sensitive-token" not in str(error.value)


def test_agent_rejects_artifact_from_another_demand() -> None:
    repository = _repository(lambda request: httpx.Response(200, json={
        "package": None,
        "artifacts": [{
            "external_id": "REQ-7", "name": "Requisito", "kind": "Requirement",
            "redmine_issue_id": 7,
        }],
    }))
    with pytest.raises(EngineeringContractError, match="outra demanda"):
        repository.traceability(42)


def test_circuit_opens_after_configured_failures_and_recovers() -> None:
    calls = 0
    clock = SimpleNamespace(value=10.0)

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        return httpx.Response(503)

    repository = _repository(
        handler,
        failure_threshold=2,
        reset_seconds=5,
        clock=lambda: clock.value,
    )
    with pytest.raises(EngineeringUnavailableError):
        repository.traceability(1)
    with pytest.raises(EngineeringUnavailableError):
        repository.traceability(1)
    with pytest.raises(EngineeringUnavailableError, match="circuito"):
        repository.traceability(1)
    assert calls == 2

    clock.value = 16.0
    with pytest.raises(EngineeringUnavailableError):
        repository.traceability(1)
    assert calls == 3


def test_engineering_service_exposes_not_configured_and_real_modes() -> None:
    disabled = EngineeringService(Settings(engineering_provider="disabled"))
    missing_endpoint = EngineeringService(Settings(engineering_provider="enterprise_architect"))

    assert disabled.health_status().status == "NÃO CONFIGURADO"
    assert missing_endpoint.health_status().provider == "EA REAL"
    assert missing_endpoint.health_status().status == "NÃO CONFIGURADO"
