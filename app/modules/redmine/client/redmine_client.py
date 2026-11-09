"""Cliente HTTP que permite exclusivamente requisições GET ao Redmine."""

from collections.abc import Mapping
from copy import copy
from typing import TypeVar

import httpx
from pydantic import BaseModel

from app.modules.redmine.client.pagination import RedminePage, RedminePaginator, Scalar

Model = TypeVar("Model", bound=BaseModel)


class RedmineClient:
    """Cliente da API REST do Redmine sem métodos de alteração de estado."""

    def __init__(
        self,
        base_url: str,
        api_key: str | None = None,
        client: httpx.Client | None = None,
    ) -> None:
        headers = {"X-Redmine-API-Key": api_key} if api_key else {}
        self._client = client or httpx.Client(
            base_url=base_url.rstrip("/"),
            headers=headers,
            timeout=10,
        )
        self._api_version: str | None = None
        self._paginator = RedminePaginator(self._client, self._observe_response)
        self._actor: tuple[str, int] | None = None
        self._actor_verified = False

    def for_issue_actor(self, login: str, user_id: int) -> "RedmineClient":
        """Bind issue reads without mutating the shared client's technical headers."""
        client = copy(self)
        client._actor = login, user_id
        client._actor_verified = False
        return client

    def _issue_headers(self) -> dict[str, str] | None:
        if self._actor is None:
            return None
        login, user_id = self._actor
        headers = {"X-Redmine-Switch-User": login}
        if not self._actor_verified:
            try:
                response = self._client.get("/users/current.json", headers=headers)
                response.raise_for_status()
                observed = response.json()["user"]["id"]
                if not login or not user_id or observed != user_id:
                    raise ValueError("Unexpected Redmine actor")
            except (httpx.HTTPError, KeyError, TypeError, ValueError) as error:
                raise httpx.RequestError("Não foi possível confirmar o usuário Redmine.") from error
            self._actor_verified = True
        return headers

    @property
    def api_version(self) -> str | None:
        """Versão da API exposta pelo cabeçalho do Redmine, quando disponível."""

        return self._api_version

    def get_users(self, model: type[Model]) -> list[Model]:
        return self._get_collection("/users.json", "users", model)

    def get_user(self, user_id: int, model: type[Model]) -> Model:
        response = self._client.get(
            f"/users/{user_id}.json",
            params={"include": "memberships"},
        )
        response.raise_for_status()
        self._observe_response(response)
        return model.model_validate(response.json()["user"])

    def get_projects(self, model: type[Model]) -> list[Model]:
        return self._get_collection("/projects.json", "projects", model)

    def get_projects_page(
        self,
        model: type[Model],
        *,
        limit: int,
        offset: int,
    ) -> RedminePage[Model]:
        return self._paginator.page(
            "/projects.json",
            "projects",
            model,
            limit=limit,
            offset=offset,
        )

    def get_project_details(self, project_id: int, model: type[Model]) -> Model:
        response = self._client.get(
            f"/projects/{project_id}.json",
            params={"include": "trackers,issue_custom_fields,enabled_modules"},
        )
        response.raise_for_status()
        self._observe_response(response)
        return model.model_validate(response.json()["project"])

    def get_project_memberships(self, project_id: int, model: type[Model]) -> list[Model]:
        return self._get_collection(
            f"/projects/{project_id}/memberships.json",
            "memberships",
            model,
        )

    def get_project_categories(self, project_id: int, model: type[Model]) -> list[Model]:
        return self._get_collection(
            f"/projects/{project_id}/issue_categories.json", "issue_categories", model
        )

    def get_project_versions(self, project_id: int, model: type[Model]) -> list[Model]:
        return self._get_collection(f"/projects/{project_id}/versions.json", "versions", model)

    def get_trackers(self, model: type[Model]) -> list[Model]:
        return self._get_collection("/trackers.json", "trackers", model)

    def get_roles(self, model: type[Model]) -> list[Model]:
        return self._get_collection("/roles.json", "roles", model)

    def get_issue_statuses(self, model: type[Model]) -> list[Model]:
        return self._get_collection("/issue_statuses.json", "issue_statuses", model)

    def get_custom_fields(self, model: type[Model]) -> list[Model]:
        return self._get_collection("/custom_fields.json", "custom_fields", model)

    def get_issue_priorities(self, model: type[Model]) -> list[Model]:
        return self._get_collection(
            "/enumerations/issue_priorities.json",
            "issue_priorities",
            model,
        )

    def get_issues(
        self,
        model: type[Model],
        project_id: int | None = None,
        status_id: int | None = None,
    ) -> list[Model]:
        query = {"project_id": project_id, "status_id": status_id}
        return self._get_collection("/issues.json", "issues", model, query)

    def get_issues_page(
        self,
        model: type[Model],
        *,
        limit: int,
        offset: int,
        project_id: int | None = None,
        status_id: int | str | None = None,
        tracker_id: int | str | None = None,
        priority_id: int | None = None,
        assigned_to_id: int | None = None,
        author_id: int | None = None,
        subject: str | None = None,
        sort: str = "updated_on:desc",
    ) -> tuple[list[Model], int, int, int]:
        """Obtém uma única página para evitar carregar todas as issues."""

        filters = {
            "project_id": project_id,
            "subproject_id": "!*" if project_id is not None else None,
            "status_id": status_id,
            "tracker_id": tracker_id,
            "priority_id": priority_id,
            "assigned_to_id": assigned_to_id,
            "author_id": author_id,
            "subject": subject,
            "sort": sort,
        }
        page = self._paginator.page(
            "/issues.json",
            "issues",
            model,
            limit=limit,
            offset=offset,
            params=filters,
            headers=self._issue_headers(),
        )
        return (
            page.items,
            page.total_count,
            page.limit,
            page.offset,
        )

    def get_issue(self, issue_id: int, model: type[Model]) -> Model:
        """Consulta uma issue com journals, exclusivamente por GET."""

        response = self._client.get(
            f"/issues/{issue_id}.json",
            params={"include": "journals,relations,attachments"},
            headers=self._issue_headers(),
        )
        response.raise_for_status()
        self._observe_response(response)
        return model.model_validate(response.json()["issue"])

    def get_plugins(self, model: type[Model]) -> list[Model] | None:
        """Consulta plugins quando o endpoint opcional for disponibilizado pelo servidor."""

        try:
            return self._get_collection("/plugins.json", "plugins", model)
        except httpx.HTTPStatusError as error:
            if error.response.status_code == 404:
                return None
            raise

    def _get_collection(
        self,
        endpoint: str,
        key: str,
        model: type[Model],
        query: Mapping[str, Scalar | None] | None = None,
    ) -> list[Model]:
        return self._paginator.all(endpoint, key, model, params=query)

    def _observe_response(self, response: httpx.Response) -> None:
        self._api_version = response.headers.get("X-Redmine-API-Version", self._api_version)
