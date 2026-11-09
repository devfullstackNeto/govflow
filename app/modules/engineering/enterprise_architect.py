"""Adapter HTTP para o Enterprise Architect Integration Agent."""

from __future__ import annotations

import time
import uuid
from collections.abc import Callable

import httpx

from app.modules.engineering.domain import (
    EngineeringArtifactDTO,
    EngineeringHealthDTO,
    EngineeringPackageDTO,
    TraceabilityDTO,
)
from app.modules.engineering.exceptions import (
    EngineeringAuthenticationError,
    EngineeringContractError,
    EngineeringUnavailableError,
)

_ARTIFACT_ENDPOINTS = {
    "Requirement": "/requirements",
    "UseCase": "/use-cases",
    "Use Case": "/use-cases",
    "BusinessRule": "/business-rules",
    "NonFunctionalRequirement": "/non-functional-requirements",
}


class EnterpriseArchitectRepository:
    """Implementa a porta de Engenharia sem expor COM ao GovFlow."""

    def __init__(
        self,
        endpoint: str,
        token: str | None,
        *,
        timeout: float = 15.0,
        verify_tls: bool = True,
        failure_threshold: int = 3,
        reset_seconds: float = 30.0,
        client: httpx.Client | None = None,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._endpoint = endpoint.rstrip("/")
        self._token = token
        self._timeout = timeout
        self._failure_threshold = max(1, failure_threshold)
        self._reset_seconds = max(0.0, reset_seconds)
        self._clock = clock
        self._failures = 0
        self._opened_at: float | None = None
        self._client = client or httpx.Client(timeout=timeout, verify=verify_tls)

    def health(self) -> EngineeringHealthDTO:
        try:
            payload = self._request("GET", "/health")
        except EngineeringUnavailableError as error:
            return EngineeringHealthDTO("INDISPONÍVEL", str(error), "EA REAL")
        status = str(payload.get("status", "")).upper()
        if status not in {"ONLINE", "DEGRADADO"}:
            status = "DEGRADADO"
        detail = str(payload.get("detail") or "EA Integration Agent respondeu.")
        return EngineeringHealthDTO(status, detail, "EA REAL")

    def traceability(self, issue_id: int) -> TraceabilityDTO:
        payload = self._request("GET", f"/demands/{issue_id}/engineering")
        return self._traceability(payload, issue_id)

    def get_or_create_package(self, issue_id: int, title: str) -> EngineeringPackageDTO:
        payload = self._request(
            "POST",
            f"/demands/{issue_id}/engineering/context",
            json={"redmine_issue_id": issue_id, "title": title},
        )
        package = payload.get("package", payload)
        return self._package(package, issue_id)

    def get_or_create_artifact(
        self,
        package: EngineeringPackageDTO,
        artifact: EngineeringArtifactDTO,
    ) -> EngineeringArtifactDTO:
        if package.redmine_issue_id != artifact.redmine_issue_id:
            raise EngineeringContractError("Artefato e pacote pertencem a demandas diferentes.")
        endpoint = _ARTIFACT_ENDPOINTS.get(artifact.kind)
        if endpoint is None:
            raise EngineeringContractError("Tipo de artefato não suportado pelo contrato EA.")
        payload = self._request(
            "POST",
            endpoint,
            json={
                "package_id": package.external_id,
                "external_id": artifact.external_id,
                "name": artifact.name,
                "redmine_issue_id": artifact.redmine_issue_id,
            },
        )
        result = self._artifact(payload.get("artifact", payload), artifact.redmine_issue_id)
        if (
            result.external_id != artifact.external_id
            or _ARTIFACT_ENDPOINTS.get(result.kind) != endpoint
        ):
            raise EngineeringContractError("O Agent retornou outro artefato.")
        return result

    def _request(self, method: str, path: str, **kwargs: object) -> dict[str, object]:
        if self._circuit_open():
            raise EngineeringUnavailableError(
                "Engenharia temporariamente indisponível; proteção de circuito ativa."
            )
        correlation_id = str(uuid.uuid4())
        headers = {
            "Accept": "application/vnd.govflow.ea.v1+json",
            "X-Correlation-ID": correlation_id,
        }
        if self._token:
            headers["Authorization"] = f"Bearer {self._token}"
        try:
            response = self._client.request(
                method,
                f"{self._endpoint}{path}",
                headers=headers,
                timeout=self._timeout,
                **kwargs,
            )
        except httpx.HTTPError as error:
            self._record_failure()
            raise EngineeringUnavailableError(
                "Engenharia temporariamente indisponível."
            ) from error
        if response.status_code in {401, 403}:
            self._record_failure()
            raise EngineeringAuthenticationError(
                "EA Integration Agent recusou a autenticação do GovFlow."
            )
        if response.status_code >= 500 or response.status_code == 429:
            self._record_failure()
            raise EngineeringUnavailableError(
                "Engenharia temporariamente indisponível."
            )
        if not response.is_success:
            raise EngineeringContractError(
                f"EA Integration Agent recusou a operação (HTTP {response.status_code})."
            )
        try:
            payload = response.json()
        except ValueError as error:
            self._record_failure()
            raise EngineeringContractError(
                "EA Integration Agent retornou uma resposta inválida."
            ) from error
        if not isinstance(payload, dict):
            raise EngineeringContractError("EA Integration Agent retornou um contrato inválido.")
        self._failures = 0
        self._opened_at = None
        return payload

    def _circuit_open(self) -> bool:
        if self._opened_at is None:
            return False
        if self._clock() - self._opened_at >= self._reset_seconds:
            self._opened_at = None
            self._failures = 0
            return False
        return True

    def _record_failure(self) -> None:
        self._failures += 1
        if self._failures >= self._failure_threshold:
            self._opened_at = self._clock()

    @classmethod
    def _traceability(cls, payload: dict[str, object], issue_id: int) -> TraceabilityDTO:
        package_data = payload.get("package")
        package = cls._package(package_data, issue_id) if isinstance(package_data, dict) else None
        artifact_data = payload.get("artifacts", [])
        if not isinstance(artifact_data, list):
            raise EngineeringContractError("Lista de artefatos inválida no contrato EA.")
        artifacts = {}
        for item in artifact_data:
            artifact = cls._artifact(item, issue_id)
            existing = artifacts.setdefault(artifact.external_id, artifact)
            if existing != artifact:
                raise EngineeringContractError("Identificador EA duplicado com dados divergentes.")
        return TraceabilityDTO(issue_id, package, tuple(artifacts.values()), "EA REAL")

    @staticmethod
    def _package(payload: object, issue_id: int) -> EngineeringPackageDTO:
        if not isinstance(payload, dict):
            raise EngineeringContractError("Pacote inválido no contrato EA.")
        if payload.get("redmine_issue_id", issue_id) != issue_id:
            raise EngineeringContractError("Pacote EA vinculado a outra demanda.")
        external_id = payload.get("external_id") or payload.get("id")
        name = payload.get("name")
        if not external_id or not name:
            raise EngineeringContractError("Pacote EA sem identificador estável ou nome.")
        return EngineeringPackageDTO(str(external_id), str(name), issue_id)

    @staticmethod
    def _artifact(payload: object, issue_id: int) -> EngineeringArtifactDTO:
        if not isinstance(payload, dict):
            raise EngineeringContractError("Artefato inválido no contrato EA.")
        if payload.get("redmine_issue_id", issue_id) != issue_id:
            raise EngineeringContractError("Artefato EA vinculado a outra demanda.")
        external_id = payload.get("external_id") or payload.get("id")
        name = payload.get("name")
        kind = payload.get("kind") or payload.get("type")
        if not external_id or not name or not kind:
            raise EngineeringContractError("Artefato EA incompleto.")
        return EngineeringArtifactDTO(str(external_id), str(name), str(kind), issue_id)
