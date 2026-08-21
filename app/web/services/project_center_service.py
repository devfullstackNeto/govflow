"""Visões read-only do catálogo real de projetos do Redmine."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime

import httpx

from app.modules.redmine.application.models import Issue
from app.modules.redmine.application.read_service import RedmineReadService


@dataclass(frozen=True)
class ProjectSummary:
    id: int
    name: str
    identifier: str
    description: str
    total_demands: int | None
    open_demands: int | None
    in_execution: int | None
    blocked: int | None
    in_homologation: int | None
    in_analysis: int | None
    updated_on: str | None
    updated_label: str
    redmine_url: str | None
    warning: str | None = None


@dataclass(frozen=True)
class ProjectCenter:
    projects: tuple[ProjectSummary, ...]
    available: bool
    error_message: str | None = None


@dataclass(frozen=True)
class ProjectDetail:
    project: ProjectSummary
    issues: tuple[Issue, ...]


class ProjectCenterService:
    """Consolida projetos visíveis sem substituir o catálogo por uma seleção."""

    _PAGE_SIZE = 100

    def filter(self, center: ProjectCenter, query: str | None) -> ProjectCenter:
        needle = (query or "").casefold().strip()
        if not needle or not center.available:
            return center
        return ProjectCenter(
            tuple(
                project
                for project in center.projects
                if needle
                in f"{project.name} {project.identifier} {project.description}".casefold()
            ),
            True,
        )

    def catalog(
        self,
        reader: RedmineReadService | None,
        redmine_url: str | None,
    ) -> ProjectCenter:
        if reader is None:
            return ProjectCenter((), False, "O Redmine não está configurado.")
        try:
            projects, _, statuses = reader.demand_options()
        except (httpx.HTTPError, KeyError, TypeError, ValueError):
            return ProjectCenter(
                (),
                False,
                "Não foi possível consultar os projetos no Redmine agora.",
            )
        closed = {item.name for item in statuses if item.is_closed}
        summaries = tuple(
            self._summary(reader, project, closed, redmine_url) for project in projects
        )
        return ProjectCenter(summaries, True)

    def detail(
        self,
        reader: RedmineReadService | None,
        identifier: str,
        redmine_url: str | None,
    ) -> ProjectDetail | None:
        if reader is None:
            return None
        projects, _, statuses = reader.demand_options()
        project = next((item for item in projects if item.identifier == identifier), None)
        if project is None:
            return None
        issues = self._issues(reader, project.id)
        closed = {item.name for item in statuses if item.is_closed}
        return ProjectDetail(
            self._summary_from_issues(project, issues, closed, redmine_url),
            tuple(issues),
        )

    def _summary(
        self,
        reader: RedmineReadService,
        project: object,
        closed: set[str],
        redmine_url: str | None,
    ) -> ProjectSummary:
        try:
            issues = self._issues(reader, project.id)
        except (httpx.HTTPError, KeyError, TypeError, ValueError):
            base = redmine_url.rstrip("/") if redmine_url else None
            return ProjectSummary(
                project.id,
                project.name,
                project.identifier,
                project.description or "",
                None,
                None,
                None,
                None,
                None,
                None,
                None,
                "Atualização indisponível",
                f"{base}/projects/{project.identifier}" if base else None,
                "As demandas deste projeto não puderam ser consultadas.",
            )
        return self._summary_from_issues(project, issues, closed, redmine_url)

    def _issues(self, reader: RedmineReadService, project_id: int) -> list[Issue]:
        issues: list[Issue] = []
        offset = 0
        while True:
            page = reader.issues_page(
                limit=self._PAGE_SIZE,
                offset=offset,
                project_id=project_id,
                status_id="*",
            )
            issues.extend(page.issues)
            offset += len(page.issues)
            if not page.issues or offset >= page.total_count:
                return issues

    def _summary_from_issues(
        self,
        project: object,
        issues: list[Issue],
        closed: set[str],
        redmine_url: str | None,
    ) -> ProjectSummary:
        status_names = [str(issue.status.get("name") or "") for issue in issues]
        updated_on = max((issue.updated_on for issue in issues if issue.updated_on), default=None)
        base = redmine_url.rstrip("/") if redmine_url else None
        return ProjectSummary(
            project.id,
            project.name,
            project.identifier,
            project.description or "",
            len(issues),
            sum(name not in closed for name in status_names),
            status_names.count("Em Execução"),
            status_names.count("Bloqueada"),
            status_names.count("Em Homologação"),
            status_names.count("Em Análise"),
            updated_on,
            self._updated_label(updated_on),
            f"{base}/projects/{project.identifier}" if base else None,
        )

    @staticmethod
    def _updated_label(value: str | None) -> str:
        if not value:
            return "Sem atualização registrada"
        try:
            observed = datetime.fromisoformat(value.replace("Z", "+00:00"))
            observed = observed if observed.tzinfo else observed.replace(tzinfo=UTC)
            elapsed = datetime.now(UTC) - observed.astimezone(UTC)
            hours = max(0, int(elapsed.total_seconds() / 3600))
        except ValueError:
            return "Atualização registrada"
        if hours < 1:
            return "Atualizado agora"
        if hours < 24:
            return f"Atualizado há {hours}h"
        if hours < 48:
            return "Atualizado ontem"
        return f"Atualizado em {observed.astimezone().strftime('%d/%m/%Y')}"
