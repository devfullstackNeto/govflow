"""Read project and issue data within the authenticated user's project grants."""

from datetime import UTC, datetime
from heapq import merge
from itertools import islice
from types import SimpleNamespace

import httpx
from fastapi import HTTPException

from app.modules.identity import AuthorizationService, CurrentUser
from app.modules.redmine.application.models import IssuePage, RedmineOverview
from app.modules.redmine.application.read_service import RedmineReadService


def _id(value: object) -> int | None:
    identifier = value.get("id") if isinstance(value, dict) else getattr(value, "id", None)
    try:
        return int(identifier)
    except (TypeError, ValueError):
        return None


def _order(issue):
    try:
        updated = datetime.fromisoformat(issue.updated_on)
        if updated.tzinfo is None:
            updated = updated.replace(tzinfo=UTC)
    except (AttributeError, TypeError, ValueError):
        updated = datetime.min.replace(tzinfo=UTC)
    return updated, issue.id


class ScopedRedmineReader:
    """Scope reads and counts before the portal builds lists, details and metrics."""

    def __init__(self, reader, user: CurrentUser) -> None:
        self._reader = reader
        self._issues = (
            reader.for_issue_actor(user.login or "", user.redmine_user_id or 0)
            if isinstance(reader, RedmineReadService)
            else reader
        )
        self._user = user
        self._authorization = AuthorizationService()
        self._projects = None
        self._memberships = {}
        self._notification_issues = {}

    def _allows_project(self, project_id: int | None) -> bool:
        return self._authorization.can(
            self._user, "view_project", {"project": {"id": project_id}}
        )

    def _require_project(self, project_id: int) -> None:
        if not self._allows_project(project_id):
            raise HTTPException(404, "Projeto não encontrado.")

    def _filter_projects(self, projects):
        result = []
        for project in projects:
            if not self._allows_project(_id(project)):
                continue
            parent = getattr(project, "parent", None)
            if parent and not self._allows_project(_id(parent)):
                project = (
                    project.model_copy(update={"parent": None})
                    if hasattr(project, "model_copy")
                    else SimpleNamespace(**(vars(project) | {"parent": None}))
                )
            result.append(project)
        return result

    def projects(self):
        if self._projects is None:
            self._projects = self._filter_projects(self._reader.projects())
        return self._projects

    def demand_options(self):
        projects, priorities, statuses = self._reader.demand_options()
        return self._filter_projects(projects), priorities, statuses

    def users(self):
        users = {}
        for project_id in sorted(self._user.project_ids):
            for member in self.project_memberships(project_id):
                user = member.user
                if user is not None:
                    users[user.id] = SimpleNamespace(
                        id=user.id, firstname=user.name, lastname=None, login=None
                    )
        return list(users.values())

    def overview(self):
        projects, _, statuses = self.demand_options()
        return RedmineOverview(
            version=None,
            projects=len(projects),
            users=len(self.users()),
            trackers=len(self.trackers()),
            roles=0,
            statuses=len(statuses),
            plugins=None,
        )

    def issue(self, issue_id: int):
        issue = self._issues.issue(issue_id)
        if not self._can_view_issue(issue_id, issue):
            raise HTTPException(403, "Você não participa do projeto desta demanda.")
        if getattr(issue, "fixed_version", None):
            version_id = _id(issue.fixed_version)
            project_id = _id(issue.project)
            try:
                versions = self.project_versions(project_id)
            except (httpx.HTTPError, AttributeError, KeyError, TypeError, ValueError):
                versions = []
            if version_id is None or not any(_id(version) == version_id for version in versions):
                issue = issue.model_copy(update={"fixed_version": None})
        if getattr(issue, "relations", None) or getattr(issue, "parent", None):
            related = {}

            def visible(related_id):
                if related_id not in related:
                    try:
                        related[related_id] = related_id is not None and self._can_view_issue(
                            related_id, self._issues.issue(related_id)
                        )
                    except (httpx.HTTPError, AttributeError, KeyError, TypeError, ValueError):
                        related[related_id] = False
                return related[related_id]

            relations = [
                relation for relation in (issue.relations or [])[:50]
                if visible(
                    _id({"id": relation.get("issue_to_id")})
                    if relation.get("issue_id") == issue_id
                    else _id({"id": relation.get("issue_id")})
                )
            ]
            parent = issue.parent if visible(_id(issue.parent)) else None
            return issue.model_copy(update={"relations": relations, "parent": parent})
        return issue

    def can_view_notification_issue(
        self, issue_id: int, project_id: int, journal: str | None = None
    ) -> bool:
        """Recheck the current issue before displaying a cached notification."""
        if issue_id not in self._notification_issues:
            self._notification_issues[issue_id] = self._issues.issue(issue_id)
        issue = self._notification_issues[issue_id]
        return (
            self._can_view_issue(issue_id, issue) and _id(issue.project) == project_id
            and (journal is None or any(
                str(item.get("id")) == journal for item in issue.journals or []
            ))
        )

    def _can_view_issue(self, issue_id, issue):
        return _id(issue) == issue_id and self._authorization.can(self._user, "view_demand", issue)

    def issues_page(self, *, limit: int, offset: int, project_id=None, **filters):
        if project_id is not None:
            if not self._allows_project(project_id):
                return IssuePage(issues=[], total_count=0, limit=limit, offset=offset)
            return self._project_page(project_id, limit, offset, filters)

        # Collect the prefix of each authorized project, then apply the shared page.
        issues = []
        total = 0
        filters = {**filters, "sort": "updated_on:desc,id:desc"}
        for identifier in sorted(self._user.project_ids):
            count = 0
            while count < limit + offset:
                page = self._project_page(identifier, min(100, limit + offset - count), count,
                                          filters)
                if count == 0:
                    total += page.total_count
                issues.extend(page.issues)
                count += len(page.issues)
                if not page.issues or count >= page.total_count:
                    break
        issues.sort(key=_order, reverse=True)
        return IssuePage(
            issues=issues[offset:offset + limit], total_count=total, limit=limit, offset=offset
        )

    def _project_page(self, project_id, limit, offset, filters):
        page = self._issues.issues_page(
            project_id=project_id, limit=limit, offset=offset, **filters
        )
        if any(
            _id(getattr(issue, "project", None)) != project_id
            or not self._authorization.can(self._user, "view_demand", issue)
            for issue in page.issues
        ):
            # Totals from a response that crossed the project boundary are unsafe too.
            raise ValueError("Resposta Redmine fora do escopo do projeto.")
        return page

    def management_sample(self, limit: int, **filters) -> tuple[list, int]:
        """Merge authorized project streams without rereading their prefixes."""
        sort = {**filters, "sort": "updated_on:desc,id:desc"}
        size = 25
        first = [
            (project, self._project_page(project, size, 0, sort))
            for project in sorted(self._user.project_ids)
        ]

        def stream(project, page):
            offset = 0
            while page.issues:
                yield from page.issues
                offset += len(page.issues)
                if offset >= min(limit, page.total_count):
                    break
                page = self._project_page(project, size, offset, sort)

        rows = merge(*(stream(project, page) for project, page in first), key=_order, reverse=True)
        return list(islice(rows, limit)), sum(page.total_count for _, page in first)

    def management_projects(self, project_id: int | None) -> tuple[int, ...]:
        return tuple(
            identifier for identifier in sorted(self._user.project_ids)
            if project_id is None or identifier == project_id
        )

    @property
    def supports_creation_filter(self) -> bool:
        return isinstance(self._issues, RedmineReadService)

    def project_details(self, project_id):
        self._require_project(project_id)
        return self._reader.project_details(project_id)

    def project_memberships(self, project_id):
        self._require_project(project_id)
        if project_id not in self._memberships:
            self._memberships[project_id] = self._reader.project_memberships(project_id)
        return self._memberships[project_id]

    def project_versions(self, project_id):
        self._require_project(project_id)
        return [
            version for version in self._reader.project_versions(project_id)
            if self._allows_project(_id(getattr(version, "project", None)))
        ]

    def project_categories(self, project_id):
        self._require_project(project_id)
        return self._reader.project_categories(project_id)

    def trackers(self):
        return self._reader.trackers()

    def statuses(self):
        return self._reader.statuses()

    def custom_fields(self):
        return self._reader.custom_fields()
