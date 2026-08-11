"""Provider de escrita limitado à criação de issues."""

import logging

import httpx
from pydantic import ValidationError

from app.modules.redmine.application.models import CreatedIssue
from app.modules.redmine.domain import RedmineIssueCreationError

logger = logging.getLogger("govflow.redmine.issue_writer")


class IssueWriter:
    """Único adaptador de escrita do MVP; emite somente POST /issues.json."""

    def __init__(
        self,
        base_url: str,
        api_key: str | None,
        client: httpx.Client | None = None,
    ) -> None:
        headers = {"X-Redmine-API-Key": api_key} if api_key else {}
        self._client = client or httpx.Client(
            base_url=base_url.rstrip("/"),
            headers=headers,
            timeout=10,
        )

    def create(self, issue: dict[str, object]) -> CreatedIssue:
        try:
            response = self._client.post("/issues.json", json={"issue": issue})
        except httpx.RequestError as error:
            raise self._connection_error(error) from error

        if response.is_error:
            raise self._http_error(response)

        try:
            payload = response.json()
            return CreatedIssue.model_validate(payload["issue"])
        except (KeyError, TypeError, ValueError, ValidationError) as error:
            failure = RedmineIssueCreationError(
                category="invalid_response",
                user_message="O Redmine retornou uma resposta incompleta ao criar a demanda.",
                status_code=response.status_code,
            )
            self._log_failure(failure)
            raise failure from error

    def _connection_error(self, error: httpx.RequestError) -> RedmineIssueCreationError:
        failure = RedmineIssueCreationError(
            category="unavailable",
            user_message="Não foi possível conectar ao Redmine. Tente novamente em instantes.",
        )
        self._log_failure(failure)
        return failure

    def _http_error(self, response: httpx.Response) -> RedmineIssueCreationError:
        errors = self._response_errors(response)
        category, user_message = self._error_details(response.status_code, errors)
        failure = RedmineIssueCreationError(
            category=category,
            user_message=user_message,
            status_code=response.status_code,
            error_count=len(errors),
        )
        self._log_failure(failure)
        return failure

    @staticmethod
    def _response_errors(response: httpx.Response) -> list[str]:
        try:
            payload = response.json()
        except ValueError:
            return []

        if not isinstance(payload, dict):
            return []
        errors = payload.get("errors", payload.get("error", []))
        if isinstance(errors, str):
            return [errors]
        if isinstance(errors, list):
            return [str(error) for error in errors]
        if isinstance(errors, dict):
            return [str(error) for error in errors.values()]
        return []

    @staticmethod
    def _error_details(status_code: int, errors: list[str]) -> tuple[str, str]:
        errors_text = " ".join(errors).lower()
        if "custom field" in errors_text or "campo personalizado" in errors_text:
            return (
                "custom_field",
                (
                    "Um campo personalizado foi rejeitado pelo Redmine. "
                    "Revise os dados e tente novamente."
                ),
            )
        if status_code in {400, 422}:
            return (
                "validation",
                "O Redmine rejeitou os dados da demanda. Revise os campos e tente novamente.",
            )
        if status_code == 401:
            return (
                "authentication",
                "Não foi possível autenticar no Redmine. Contate a administração.",
            )
        if status_code == 403:
            return (
                "authorization",
                "Sua credencial não possui permissão para criar demandas no Redmine.",
            )
        if status_code == 404:
            return "not_found", "O endpoint de criação de demandas não foi encontrado no Redmine."
        if status_code == 409:
            return (
                "conflict",
                "O Redmine identificou um conflito ao criar a demanda. Tente novamente.",
            )
        if status_code >= 500:
            return "server", "O Redmine está indisponível no momento. Tente novamente em instantes."
        return "http", "Não foi possível criar a demanda no Redmine. Tente novamente."

    @staticmethod
    def _log_failure(error: RedmineIssueCreationError) -> None:
        logger.warning(
            "event=redmine_issue_creation_failed category=%s status_code=%s error_count=%s",
            error.category,
            error.status_code,
            error.error_count,
        )
