"""Bootstrap declarativo e idempotente da configuração SEMA no Redmine."""

import json
from datetime import datetime
from pathlib import Path

import httpx
from pydantic import BaseModel

from app.infrastructure.parsers import parse_yaml_file
from app.modules.redmine.client import RedmineClient
from app.modules.redmine.providers import RedmineProvider


class BootstrapAction(BaseModel):
    resource: str
    name: str
    action: str
    detail: str


class SemaBootstrap:
    """Planeja e aplica apenas operações suportadas pela REST API padrão."""

    def __init__(self, base_url: str, api_key: str | None, directory: Path) -> None:
        self._url, self._key, self._directory = base_url.rstrip("/"), api_key, directory
        self._documents = {path.name: parse_yaml_file(path) for path in directory.glob("*.yaml")}
        self._provider = RedmineProvider(RedmineClient(self._url, api_key))

    def plan(self) -> list[BootstrapAction]:
        project = self._documents["project.yaml"]
        identifier = project["spec"]["identifier"]
        projects = self._provider.projects.list()
        actions = [
            BootstrapAction(
                resource="project",
                name=project["metadata"]["name"],
                action="existing" if self._project_exists(projects, identifier) else "create",
                detail=identifier,
            )
        ]
        for filename, resource in (
            ("trackers.yaml", "tracker"),
            ("statuses.yaml", "status"),
            ("priorities.yaml", "priority"),
            ("roles.yaml", "role"),
            ("custom_fields.yaml", "custom_field"),
        ):
            for item in self._documents[filename]["spec"]["items"]:
                actions.append(
                    BootstrapAction(
                        resource=resource,
                        name=item["name"],
                        action="manual_required",
                        detail="API REST padrão não oferece criação administrativa.",
                    )
                )
        return actions

    def apply(self, actions: list[BootstrapAction]) -> list[BootstrapAction]:
        self._backup()
        project = self._documents["project.yaml"]
        for action in actions:
            if action.resource == "project" and action.action == "create":
                headers = {"X-Redmine-API-Key": self._key} if self._key else {}
                payload = {**project["spec"], "name": project["metadata"]["name"]}
                response = httpx.post(
                    f"{self._url}/projects.json",
                    headers=headers,
                    json={"project": payload},
                    timeout=10,
                )
                response.raise_for_status()
                action.action, action.detail = "created", str(response.json()["project"]["id"])
        self._audit(actions)
        return actions

    def _backup(self) -> None:
        data = {
            "projects": [item.model_dump() for item in self._provider.projects.list()],
            "trackers": [item.model_dump() for item in self._provider.trackers.list()],
        }
        path = Path("backups") / f"bootstrap-{datetime.now():%Y%m%d-%H%M%S}.json"
        path.parent.mkdir(exist_ok=True)
        path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")

    def _audit(self, actions: list[BootstrapAction]) -> None:
        path = Path("logs") / "bootstrap.jsonl"
        path.parent.mkdir(exist_ok=True)
        with path.open("a", encoding="utf-8") as file:
            for action in actions:
                record = {"timestamp": datetime.now().isoformat(), **action.model_dump()}
                file.write(json.dumps(record, ensure_ascii=False) + "\n")

    @staticmethod
    def _project_exists(projects: list[object], identifier: str) -> bool:
        return any(getattr(item, "identifier", None) == identifier for item in projects)
