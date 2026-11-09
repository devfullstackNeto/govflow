"""Caso de uso de leitura que produz o resumo do Redmine para o Runtime."""

import httpx
from starlette.exceptions import HTTPException

from app.modules.redmine.application.models import (
    Issue,
    IssuePage,
    ProjectCategory,
    ProjectPage,
    ProjectVersion,
    RedmineOverview,
)
from app.modules.redmine.domain import RedmineIssueUpdateError
from app.modules.redmine.providers import RedmineProvider


def confirm_updated_issue(reader, issue_id: int) -> Issue:
    try:
        issue = reader.issue(issue_id)
        if issue.id != issue_id:
            raise ValueError("Redmine returned a different issue")
    except (
        httpx.HTTPError, HTTPException, ValueError, KeyError, TypeError, AttributeError,
    ) as error:
        raise RedmineIssueUpdateError.unconfirmed() from error
    return issue


def require_issue_version(observed: Issue, expected: Issue | None) -> None:
    if expected is not None and (
        observed.id != expected.id or observed.updated_on != expected.updated_on
        or observed.status.get("id") != expected.status.get("id")
    ):
        raise RedmineIssueUpdateError("A demanda foi alterada. Atualize a página.", 409)


class RedmineReadService:
    """Consulta recursos Redmine sem possuir nenhuma operação de escrita."""

    def __init__(self, provider: RedmineProvider) -> None:
        self._provider = provider
        self._cache: dict[str, list[object] | None] = {}

    def for_issue_actor(self, login: str, user_id: int) -> "RedmineReadService":
        return RedmineReadService(
            RedmineProvider(self._provider.client.for_issue_actor(login, user_id))
        )

    def overview(self) -> RedmineOverview:
        """Retorna quantidades dos recursos exigidos pelo diagnóstico."""

        projects = self.projects()
        users = self.users()
        trackers = self.trackers()
        roles = self.roles()
        statuses = self.statuses()
        plugins = self.plugins()
        return RedmineOverview(
            version=self._provider.client.api_version,
            projects=len(projects),
            users=len(users),
            trackers=len(trackers),
            roles=len(roles),
            statuses=len(statuses),
            plugins=None if plugins is None else len(plugins),
        )

    def issues(self, project_id: int | None = None, status_id: int | None = None):
        """Lista demandas recentes com filtros simples."""

        return self._provider.issues.list(project_id, status_id)

    def issues_page(
        self,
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
        created_on: str | None = None,
        sort: str = "updated_on:desc",
    ) -> IssuePage:
        """Lista somente a página necessária para a Central de Demandas."""

        return self._provider.issues.page(
            limit=limit,
            offset=offset,
            project_id=project_id,
            status_id=status_id,
            tracker_id=tracker_id,
            priority_id=priority_id,
            assigned_to_id=assigned_to_id,
            author_id=author_id,
            subject=subject,
            created_on=created_on,
            sort=sort,
        )

    def issue(self, issue_id: int) -> Issue:
        """Consulta uma issue com journals quando a API os disponibilizar."""

        return self._provider.issues.get(issue_id)

    def demand_options(self):
        """Retorna catálogos necessários às telas, sem expor o provider."""

        return (
            self.projects(),
            self.priorities(),
            self.statuses(),
        )

    def projects(self):
        return self._cached("projects", self._provider.projects.list)

    def projects_page(self, *, limit: int, offset: int) -> ProjectPage:
        return self._provider.projects.page(limit=limit, offset=offset)

    def tracker_id(self, name: str) -> int | None:
        """Localiza um tracker pelo nome para configuração automática do portal."""

        return next((item.id for item in self.trackers() if item.name == name), None)

    def trackers(self):
        """Lista trackers para as telas read-only do Portal."""

        return self._cached("trackers", self._provider.trackers.list)

    def users(self):
        """Lista responsáveis quando a API permitir sua consulta."""

        return self._cached("users", self._provider.users.list)

    def user(self, user_id: int):
        """Obtém identidade e memberships do usuário oficial do Redmine."""

        return self._provider.users.get(user_id)

    def roles(self):
        return self._cached("roles", self._provider.roles.list)

    def statuses(self):
        return self._cached("statuses", self._provider.issue_statuses.list)

    def priorities(self):
        return self._cached("priorities", self._provider.issue_priorities.list)

    def plugins(self):
        return self._cached("plugins", self._provider.plugins.list)

    def custom_fields(self):
        """Lista campos personalizados por meio da API exclusivamente de leitura."""

        return self._cached("custom_fields", self._provider.custom_fields.list)

    def project_details(self, project_id: int):
        """Consulta associações declaradas pelo Redmine para um projeto."""

        return self._provider.projects.details(project_id)

    def project_memberships(self, project_id: int):
        """Lista memberships de um projeto sem alterar a configuração."""

        return self._provider.project_memberships.list(project_id)

    def project_categories(self, project_id: int):
        return self._provider.client.get_project_categories(project_id, ProjectCategory)

    def project_versions(self, project_id: int):
        return self._provider.client.get_project_versions(project_id, ProjectVersion)

    def _cached(self, key: str, loader):
        if key not in self._cache:
            self._cache[key] = loader()
        return self._cache[key]
