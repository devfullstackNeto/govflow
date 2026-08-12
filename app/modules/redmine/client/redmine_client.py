"""Cliente HTTP que permite exclusivamente requisições GET ao Redmine."""

from typing import TypeVar

import httpx
from pydantic import BaseModel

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

    @property
    def api_version(self) -> str | None:
        """Versão da API exposta pelo cabeçalho do Redmine, quando disponível."""

        return self._api_version

    def get_users(self, model: type[Model]) -> list[Model]:
        return self._get_collection("/users.json", "users", model)

    def get_projects(self, model: type[Model]) -> list[Model]:
        return self._get_collection("/projects.json", "projects", model)

    def get_project_details(self, project_id: int, model: type[Model]) -> Model:
        response = self._client.get(
            f"/projects/{project_id}.json",
            params={"include": "trackers,issue_custom_fields"},
        )
        response.raise_for_status()
        self._api_version = response.headers.get("X-Redmine-API-Version", self._api_version)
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
        tracker_id: int | None = None,
        priority_id: int | None = None,
        assigned_to_id: int | None = None,
    ) -> tuple[list[Model], int, int, int]:
        """Obtém uma única página para evitar carregar todas as issues."""

        params: dict[str, int | str] = {"limit": limit, "offset": offset}
        filters = {
            "project_id": project_id,
            "status_id": status_id,
            "tracker_id": tracker_id,
            "priority_id": priority_id,
            "assigned_to_id": assigned_to_id,
            "sort": "updated_on:desc",
        }
        params.update({key: value for key, value in filters.items() if value is not None})
        response = self._client.get("/issues.json", params=params)
        response.raise_for_status()
        self._api_version = response.headers.get("X-Redmine-API-Version", self._api_version)
        payload = response.json()
        values = payload.get("issues", [])
        if not isinstance(values, list):
            raise ValueError("A resposta de /issues.json não contém uma coleção 'issues'.")
        issues = [model.model_validate(value) for value in values]
        return (
            issues,
            self._integer(payload.get("total_count"), len(issues)),
            self._integer(payload.get("limit"), limit),
            self._integer(payload.get("offset"), offset),
        )

    def get_issue(self, issue_id: int, model: type[Model]) -> Model:
        """Consulta uma issue com journals, exclusivamente por GET."""

        response = self._client.get(f"/issues/{issue_id}.json", params={"include": "journals"})
        response.raise_for_status()
        self._api_version = response.headers.get("X-Redmine-API-Version", self._api_version)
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
        query: dict[str, int | None] | None = None,
    ) -> list[Model]:
        offset = 0
        result: list[Model] = []
        while True:
            params = {"limit": 100, "offset": offset}
            params.update({key: value for key, value in (query or {}).items() if value is not None})
            response = self._client.get(endpoint, params=params)
            response.raise_for_status()
            self._api_version = response.headers.get("X-Redmine-API-Version", self._api_version)
            payload = response.json()
            values = payload.get(key, [])
            if not isinstance(values, list):
                raise ValueError(f"A resposta de {endpoint} não contém uma coleção '{key}'.")
            result.extend(model.model_validate(value) for value in values)
            total = payload.get("total_count", len(result))
            if not isinstance(total, int) or len(result) >= total or not values:
                return result
            offset += len(values)

    @staticmethod
    def _integer(value: object, default: int) -> int:
        return value if isinstance(value, int) else default
