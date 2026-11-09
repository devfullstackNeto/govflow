"""Repositórios especializados que delegam somente consultas ao cliente Redmine."""

from app.modules.redmine.application.models import (
    CustomField,
    Issue,
    IssuePage,
    IssuePriority,
    IssueStatus,
    Plugin,
    Project,
    ProjectDetails,
    ProjectMembership,
    ProjectPage,
    Role,
    Tracker,
    User,
    UserDetails,
)
from app.modules.redmine.client import RedmineClient


class UsersRepository:
    def __init__(self, client: RedmineClient) -> None:
        self._client = client

    def list(self) -> list[User]:
        return self._client.get_users(User)

    def get(self, user_id: int) -> UserDetails:
        return self._client.get_user(user_id, UserDetails)


class ProjectsRepository:
    def __init__(self, client: RedmineClient) -> None:
        self._client = client

    def list(self) -> list[Project]:
        return self._client.get_projects(Project)

    def page(self, *, limit: int, offset: int) -> ProjectPage:
        page = self._client.get_projects_page(
            Project,
            limit=limit,
            offset=offset,
        )
        return ProjectPage(
            projects=page.items,
            total_count=page.total_count,
            limit=page.limit,
            offset=page.offset,
        )

    def details(self, project_id: int) -> ProjectDetails:
        return self._client.get_project_details(project_id, ProjectDetails)


class ProjectMembershipsRepository:
    def __init__(self, client: RedmineClient) -> None:
        self._client = client

    def list(self, project_id: int) -> list[ProjectMembership]:
        return self._client.get_project_memberships(project_id, ProjectMembership)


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

    def page(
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
        issues, total_count, response_limit, response_offset = self._client.get_issues_page(
            Issue,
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
        return IssuePage(
            issues=issues,
            total_count=total_count,
            limit=response_limit,
            offset=response_offset,
        )

    def get(self, issue_id: int) -> Issue:
        return self._client.get_issue(issue_id, Issue)


class PluginsRepository:
    def __init__(self, client: RedmineClient) -> None:
        self._client = client

    def list(self) -> list[Plugin] | None:
        return self._client.get_plugins(Plugin)
