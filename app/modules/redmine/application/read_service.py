"""Caso de uso de leitura que produz o resumo do Redmine para o Runtime."""

from app.modules.redmine.application.models import (
    Issue,
    IssuePage,
    ProjectCategory,
    ProjectVersion,
    RedmineOverview,
)
from app.modules.redmine.providers import RedmineProvider


class RedmineReadService:
    """Consulta recursos Redmine sem possuir nenhuma operação de escrita."""

    def __init__(self, provider: RedmineProvider) -> None:
        self._provider = provider

    def overview(self) -> RedmineOverview:
        """Retorna quantidades dos recursos exigidos pelo diagnóstico."""

        projects = self._provider.projects.list()
        users = self._provider.users.list()
        trackers = self._provider.trackers.list()
        roles = self._provider.roles.list()
        statuses = self._provider.issue_statuses.list()
        plugins = self._provider.plugins.list()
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
        tracker_id: int | None = None,
        priority_id: int | None = None,
        assigned_to_id: int | None = None,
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
        )

    def issue(self, issue_id: int) -> Issue:
        """Consulta uma issue com journals quando a API os disponibilizar."""

        return self._provider.issues.get(issue_id)

    def demand_options(self):
        """Retorna catálogos necessários às telas, sem expor o provider."""

        return (
            self._provider.projects.list(),
            self._provider.issue_priorities.list(),
            self._provider.issue_statuses.list(),
        )

    def tracker_id(self, name: str) -> int | None:
        """Localiza um tracker pelo nome para configuração automática do portal."""

        return next((item.id for item in self._provider.trackers.list() if item.name == name), None)

    def trackers(self):
        """Lista trackers para as telas read-only do Portal."""

        return self._provider.trackers.list()

    def users(self):
        """Lista responsáveis quando a API permitir sua consulta."""

        return self._provider.users.list()

    def custom_fields(self):
        """Lista campos personalizados por meio da API exclusivamente de leitura."""

        return self._provider.custom_fields.list()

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
