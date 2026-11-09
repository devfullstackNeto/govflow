"""Provider de escrita limitado à criação de issues."""

import logging
from dataclasses import dataclass

import httpx
from pydantic import ValidationError

from app.modules.redmine.application.models import CreatedIssue
from app.modules.redmine.client.actor import verify_actor
from app.modules.redmine.domain import RedmineIssueCreationError, RedmineIssueUpdateError

logger = logging.getLogger("govflow.redmine.issue_writer")


@dataclass(frozen=True)
class AttachmentUploadResult:
    token: str
    filename: str
    content_type: str
    size: int


class IssueWriter:
    """Escreve no Redmine sem manter qualquer estado local de issues."""

    def __init__(
        self,
        base_url: str,
        api_key: str | None,
        client: httpx.Client | None = None,
        acting_login: str | None = None,
        acting_user_id: int | None = None,
    ) -> None:
        headers = {"X-Redmine-API-Key": api_key} if api_key else {}
        if acting_login:
            headers["X-Redmine-Switch-User"] = acting_login
        self._acting_login = acting_login
        self._acting_user_id = acting_user_id
        self._actor_verified = False
        if client is not None:
            client.headers.update(headers)
            self._client = client
        else:
            self._client = httpx.Client(
                base_url=base_url.rstrip("/"),
                headers=headers,
                timeout=10,
            )

    def _verify_actor(self) -> None:
        if self._acting_login and not self._actor_verified:
            verify_actor(self._client, self._acting_login, self._acting_user_id)
            self._actor_verified = True

    def create(self, issue: dict[str, object]) -> CreatedIssue:
        try:
            self._verify_actor()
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

    def update(self, issue_id: int, changes: dict[str, object]) -> None:
        self._verify_actor()
        try:
            response = self._client.put(f"/issues/{issue_id}.json", json={"issue": changes})
        except httpx.RequestError as error:
            failure = RedmineIssueUpdateError.unconfirmed()
            self._log_update_failure(failure)
            raise failure from error
        if not response.is_success:
            failure = self._update_http_error(response)
            self._log_update_failure(failure)
            raise failure

    def create_relation(
        self,
        issue_id: int,
        related_issue_id: int,
        relation_type: str = "duplicates",
    ) -> None:
        """Cria uma relação oficial entre issues antes de reler a origem."""

        payload = {
            "issue_relation": {
                "issue_id": issue_id,
                "issue_to_id": related_issue_id,
                "relation_type": relation_type,
            }
        }
        self._verify_actor()
        try:
            response = self._client.post("/issue_relations.json", json=payload)
        except httpx.RequestError as error:
            failure = RedmineIssueUpdateError.unconfirmed()
            self._log_update_failure(failure)
            raise failure from error
        if not response.is_success:
            failure = self._update_http_error(response)
            self._log_update_failure(failure)
            raise failure

    def upload_and_attach(
        self,
        issue_id: int,
        content: bytes,
        filename: str,
        *,
        content_type: str = "application/pdf",
        notes: str,
        description: str | None = None,
    ) -> AttachmentUploadResult:
        """Envia arquivo e o associa à issue usando o mecanismo nativo Redmine."""

        if not content or not filename or any(part in filename for part in ("/", "\\", "..")):
            raise ValueError("Arquivo inválido para anexação.")
        try:
            self._verify_actor()
            upload = self._client.post(
                "/uploads.json",
                params={"filename": filename},
                content=content,
                headers={"Content-Type": "application/octet-stream"},
            )
        except httpx.RequestError as error:
            failure = RedmineIssueUpdateError(
                "Documento gerado, mas o Redmine não recebeu o arquivo. Tente novamente."
            )
            self._log_update_failure(failure)
            raise failure from error
        if upload.is_error:
            failure = self._update_http_error(upload)
            self._log_update_failure(failure)
            raise failure
        try:
            token = str(upload.json()["upload"]["token"])
        except (KeyError, TypeError, ValueError) as error:
            failure = RedmineIssueUpdateError(
                "Documento gerado, mas o Redmine não confirmou o upload."
            )
            self._log_update_failure(failure)
            raise failure from error
        upload_reference = {
            "token": token,
            "filename": filename,
            "content_type": content_type,
        }
        if description:
            upload_reference["description"] = description
        self.update(issue_id, {"uploads": [upload_reference], "notes": notes})
        return AttachmentUploadResult(token, filename, content_type, len(content))

    @staticmethod
    def _update_http_error(response: httpx.Response) -> RedmineIssueUpdateError:
        if response.status_code >= 500:
            return RedmineIssueUpdateError.unconfirmed(response.status_code)
        if response.is_redirect:
            return RedmineIssueUpdateError.unconfirmed()
        messages = {
            400: "O Redmine rejeitou a alteração. Revise os dados e tente novamente.",
            401: "Não foi possível autenticar no Redmine. Contate a administração.",
            403: "A credencial não possui permissão para alterar esta demanda.",
            404: "A demanda não foi encontrada no Redmine.",
            409: "O Redmine identificou um conflito. Atualize a demanda e tente novamente.",
            422: "O Redmine rejeitou a alteração. Revise os dados e tente novamente.",
        }
        message = messages.get(response.status_code)
        message = message or (
            "O Redmine está indisponível no momento. Tente novamente em instantes."
            if response.status_code >= 500
            else "Não foi possível alterar a demanda no Redmine."
        )
        return RedmineIssueUpdateError(message, response.status_code)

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
        if "tracker" in errors_text or "tipo" in errors_text and "lista" in errors_text:
            return (
                "tracker",
                "O tracker Demanda não está habilitado para o projeto selecionado.",
            )
        if any(term in errors_text for term in ("assigned", "assignee", "responsável")):
            return (
                "assignee",
                "O responsável selecionado não é válido ou não pertence ao projeto.",
            )
        if "priority" in errors_text or "prioridade" in errors_text:
            return "priority", "A prioridade selecionada não é válida no Redmine."
        if "project" in errors_text or "projeto" in errors_text:
            return "project", "O projeto selecionado não aceita a criação desta demanda."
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

    @staticmethod
    def _log_update_failure(error: RedmineIssueUpdateError) -> None:
        logger.warning(
            "event=redmine_issue_update_failed status_code=%s",
            error.status_code,
        )
