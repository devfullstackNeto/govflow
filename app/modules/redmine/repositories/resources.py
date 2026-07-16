"""Repositórios especializados que delegam somente consultas ao cliente Redmine."""

from app.modules.redmine.application.models import (
    CustomField,
    Issue,
    IssuePriority,
    IssueStatus,
    Plugin,
    Project,
    Role,
    Tracker,
    User,
)
from app.modules.redmine.client import RedmineClient


class UsersRepository:
    def __init__(self, client: RedmineClient) -> None:
        self._client = client

    def list(self) -> list[User]:
        return self._client.get_users(User)


class ProjectsRepository:
    def __init__(self, client: RedmineClient) -> None:
        self._client = client

    def list(self) -> list[Project]:
        return self._client.get_projects(Project)


class TrackersRepository:
    def __init__(self, client: RedmineClient) -> None:
        self._client = client

    def list(self) -> list[Tracker]:
        return self._client.get_trackers(Tracker)


class RolesRepository:
    def __init__(self, client: RedmineClient) -> None:
        self._client = client

    def list(self) -> list[Role]:
        return self._client.get_roles(Role)


class IssueStatusesRepository:
    def __init__(self, client: RedmineClient) -> None:
        self._client = client

    def list(self) -> list[IssueStatus]:
        return self._client.get_issue_statuses(IssueStatus)


class CustomFieldsRepository:
    def __init__(self, client: RedmineClient) -> None:
        self._client = client

    def list(self) -> list[CustomField]:
        return self._client.get_custom_fields(CustomField)


class IssuePrioritiesRepository:
    def __init__(self, client: RedmineClient) -> None:
        self._client = client

    def list(self) -> list[IssuePriority]:
        return self._client.get_issue_priorities(IssuePriority)


class IssuesRepository:
    def __init__(self, client: RedmineClient) -> None:
        self._client = client

    def list(self, project_id: int | None = None, status_id: int | None = None) -> list[Issue]:
        return self._client.get_issues(Issue, project_id, status_id)


class PluginsRepository:
    def __init__(self, client: RedmineClient) -> None:
        self._client = client

    def list(self) -> list[Plugin] | None:
        return self._client.get_plugins(Plugin)
