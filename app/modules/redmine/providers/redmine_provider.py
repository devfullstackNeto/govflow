"""Composição read-only dos repositórios da integração Redmine."""

from app.modules.redmine.client import RedmineClient
from app.modules.redmine.repositories import (
    CustomFieldsRepository,
    IssuePrioritiesRepository,
    IssuesRepository,
    IssueStatusesRepository,
    PluginsRepository,
    ProjectMembershipsRepository,
    ProjectsRepository,
    RolesRepository,
    TrackersRepository,
    UsersRepository,
)


class RedmineProvider:
    """Agrupa consultas permitidas pela primeira versão do módulo Redmine."""

    def __init__(self, client: RedmineClient) -> None:
        self.client = client
        self.users = UsersRepository(client)
        self.projects = ProjectsRepository(client)
        self.project_memberships = ProjectMembershipsRepository(client)
        self.trackers = TrackersRepository(client)
        self.roles = RolesRepository(client)
        self.issue_statuses = IssueStatusesRepository(client)
        self.custom_fields = CustomFieldsRepository(client)
        self.issue_priorities = IssuePrioritiesRepository(client)
        self.issues = IssuesRepository(client)
        self.plugins = PluginsRepository(client)
