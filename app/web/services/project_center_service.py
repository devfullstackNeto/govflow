"""Visões eficientes e read-only do catálogo real de projetos do Redmine."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from math import ceil

import httpx

from app.modules.redmine.application.issue_classification_service import (
    IssueClassification,
    IssueClassificationService,
)
from app.modules.redmine.application.models import Issue
from app.modules.redmine.application.read_service import RedmineReadService

LOGGER = logging.getLogger(__name__)
PROJECT_PAGE_SIZE = 18


@dataclass(frozen=True)
class ProjectSummary:
    id: int
    name: str
    identifier: str
    description: str
    status: str
    parent: str | None
    total_demands: int | None
    open_demands: int | None
    closed_demands: int | None
    pds_demands: int | None
    legacy_demands: int | None
    updated_on: str | None
    redmine_url: str | None
    warning: str | None = None


@dataclass(frozen=True)
class ProjectCenter:
    projects: tuple[ProjectSummary, ...]
    available: bool
    page: int = 1
    total_pages: int = 1
    total_count: int = 0
    query: str = ""
    error_message: str | None = None


@dataclass(frozen=True)
class ProjectDetail:
    project: ProjectSummary
    issues: tuple[Issue, ...]
    subprojects: tuple[ProjectSummary, ...]
    memberships: tuple[object, ...]
    versions: tuple[object, ...]
    categories: tuple[object, ...]
    agile_enabled: bool
    warnings: tuple[str, ...]


class ProjectCenterService:
    """Evita N+1 no catálogo e limita consultas operacionais no Project 360."""

    def filter(self, center: ProjectCenter, query: str | None) -> ProjectCenter:
        needle = (query or "").casefold().strip()
        if not needle or not center.available:
            return center
        projects = tuple(
            project
            for project in center.projects
            if needle in f"{project.name} {project.identifier} {project.description}".casefold()
        )
        return ProjectCenter(
            projects,
            True,
            total_count=len(projects),
            query=needle,
        )

    def catalog(
        self,
        reader: RedmineReadService | None,
        redmine_url: str | None,
        *,
        query: str | None = None,
        page: int = 1,
    ) -> ProjectCenter:
        if reader is None:
            return ProjectCenter((), False, error_message="O Redmine não está configurado.")
        try:
            projects = reader.projects()
        except (httpx.HTTPError, KeyError, TypeError, ValueError) as error:
            LOGGER.warning(
                "Falha sanitizada ao consultar projetos: %s",
                type(error).__name__,
            )
            return ProjectCenter(
                (),
                False,
                error_message="Não foi possível consultar os projetos no Redmine agora.",
            )
        needle = (query or "").casefold().strip()
        if needle:
            projects = [
                project
                for project in projects
                if needle
                in (
                    f"{project.name} {project.identifier} "
                    f"{getattr(project, 'description', '') or ''}"
                ).casefold()
            ]
        current_page = max(1, page)
        total_count = len(projects)
        total_pages = max(1, ceil(total_count / PROJECT_PAGE_SIZE))
        current_page = min(current_page, total_pages)
        start = (current_page - 1) * PROJECT_PAGE_SIZE
        selected = projects[start : start + PROJECT_PAGE_SIZE]
        return ProjectCenter(
            tuple(self._catalog_summary(project, redmine_url) for project in selected),
            True,
            current_page,
            total_pages,
            total_count,
            query or "",
        )

    def detail(
        self,
        reader: RedmineReadService | None,
        identifier: str,
        redmine_url: str | None,
    ) -> ProjectDetail | None:
        if reader is None:
            return None
        projects = reader.projects()
        project = next((item for item in projects if item.identifier == identifier), None)
        if project is None:
            return None
        details = reader.project_details(project.id)
        trackers = reader.trackers()
        pds_tracker_filter = IssueClassificationService().tracker_filter(
            IssueClassification.PDS,
            trackers,
        )
        recent = self._page(reader, project.id, status_id="*", limit=20)
        open_page = self._page(reader, project.id, status_id="open", limit=1)
        closed_page = self._page(reader, project.id, status_id="closed", limit=1)
        pds_page = self._page(
            reader,
            project.id,
            status_id="*",
            tracker_id=pds_tracker_filter,
            limit=1,
        )
        total = recent.total_count
        pds_total = pds_page.total_count if pds_tracker_filter else 0
        summary = self._catalog_summary(project, redmine_url)
        summary = ProjectSummary(
            **{
                **summary.__dict__,
                "total_demands": total,
                "open_demands": open_page.total_count,
                "closed_demands": closed_page.total_count,
                "pds_demands": pds_total,
                "legacy_demands": max(0, total - pds_total),
                "updated_on": next(
                    (item.updated_on for item in recent.issues if item.updated_on),
                    getattr(project, "updated_on", None),
                ),
            }
        )
        warnings: list[str] = []
        memberships = self._optional_collection(
            reader.project_memberships,
            project.id,
            "Os responsáveis do projeto não puderam ser consultados.",
            warnings,
        )
        versions = self._optional_collection(
            reader.project_versions,
            project.id,
            "As versões do projeto não puderam ser consultadas.",
            warnings,
        )
        categories = self._optional_collection(
            reader.project_categories,
            project.id,
            "As categorias do projeto não puderam ser consultadas.",
            warnings,
        )
        subprojects = tuple(
            self._catalog_summary(candidate, redmine_url)
            for candidate in projects
            if self._parent_id(candidate) == project.id
        )
        return ProjectDetail(
            summary,
            tuple(recent.issues),
            subprojects,
            tuple(memberships),
            tuple(versions),
            tuple(categories),
            self._agile_enabled(details),
            tuple(warnings),
        )

    @staticmethod
    def _page(
        reader: RedmineReadService,
        project_id: int,
        *,
        status_id: str,
        limit: int,
        tracker_id: int | str | None = None,
    ):
        return reader.issues_page(
            limit=limit,
            offset=0,
            project_id=project_id,
            status_id=status_id,
            tracker_id=tracker_id,
        )

    @staticmethod
    def _catalog_summary(
        project: object,
        redmine_url: str | None,
    ) -> ProjectSummary:
        base = redmine_url.rstrip("/") if redmine_url else None
        parent = getattr(project, "parent", None) or {}
        status_code = getattr(project, "status", None)
        return ProjectSummary(
            id=int(getattr(project, "id")),
            name=str(getattr(project, "name")),
            identifier=str(getattr(project, "identifier")),
            description=str(getattr(project, "description", "") or ""),
            status="Ativo" if status_code in (None, 1) else "Arquivado",
            parent=(
                str(parent.get("name")) if isinstance(parent, dict) and parent.get("name") else None
            ),
            total_demands=None,
            open_demands=None,
            closed_demands=None,
            pds_demands=None,
            legacy_demands=None,
            updated_on=getattr(project, "updated_on", None),
            redmine_url=(f"{base}/projects/{getattr(project, 'identifier')}" if base else None),
        )

    @staticmethod
    def _parent_id(project: object) -> int | None:
        parent = getattr(project, "parent", None)
        value = parent.get("id") if isinstance(parent, dict) else None
        return value if isinstance(value, int) else None

    @staticmethod
    def _agile_enabled(details: object) -> bool:
        modules = getattr(details, "enabled_modules", None) or []
        return any(
            str(module.get("name") or module.get("id") or "").casefold() == "agile"
            for module in modules
            if isinstance(module, dict)
        )

    @staticmethod
    def _optional_collection(loader, project_id: int, warning: str, warnings: list[str]):
        try:
            return loader(project_id)
        except (AttributeError, httpx.HTTPError, KeyError, TypeError, ValueError) as error:
            LOGGER.warning(
                "Falha sanitizada em coleção de projeto: %s",
                type(error).__name__,
            )
            warnings.append(warning)
            return []
