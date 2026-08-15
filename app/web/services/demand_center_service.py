"""Serviços de consulta e apresentação da Central de Demandas."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from math import ceil
from urllib.parse import urlencode

import httpx

from app.modules.redmine.application.read_service import RedmineReadService
from app.web.services.checklist_progress_service import (
    ChecklistProgress,
    ChecklistProgressService,
)
from app.web.services.workflow_progress_service import WorkflowProgress, WorkflowProgressService

LOGGER = logging.getLogger(__name__)
PAGE_SIZE = 25


@dataclass(frozen=True)
class DemandFilters:
    text: str | None = None
    project_id: int | None = None
    status_id: int | None = None
    tracker_id: int | None = None
    priority_id: int | None = None
    assigned_to_id: int | None = None
    status: str | None = None
    page: int = 1

    def query_string(self, page: int | None = None) -> str:
        values: dict[str, int | str | None] = {
            "text": self.text,
            "project_id": self.project_id,
            "status_id": self.status_id,
            "tracker_id": self.tracker_id,
            "priority_id": self.priority_id,
            "assigned_to_id": self.assigned_to_id,
            "status": self.status,
        }
        current_page = page if page is not None else self.page
        if current_page > 1:
            values["page"] = current_page
        query_values = {key: value for key, value in values.items() if value not in (None, "")}
        return urlencode(query_values)


@dataclass(frozen=True)
class DemandView:
    id: int
    subject: str
    project: str
    tracker: str
    status: str
    priority: str
    assignee: str
    author: str
    created_at: str
    updated_at: str
    redmine_url: str | None
    area: str


@dataclass(frozen=True)
class JournalView:
    created_at: str
    user: str
    changes: list[str]
    notes: str | None


@dataclass(frozen=True)
class DemandDetailView(DemandView):
    description: str
    custom_fields: list[tuple[str, str]]
    journals: list[JournalView]


@dataclass(frozen=True)
class DemandCenterData:
    issues: list[DemandView]
    projects: list[object]
    statuses: list[object]
    trackers: list[object]
    priorities: list[object]
    users: list[object]
    filters: DemandFilters
    total_count: int
    total_pages: int
    error: str | None

    @property
    def previous_query(self) -> str | None:
        if self.filters.page <= 1:
            return None
        return self.filters.query_string(self.filters.page - 1)

    @property
    def next_query(self) -> str | None:
        if self.filters.page >= self.total_pages:
            return None
        return self.filters.query_string(self.filters.page + 1)


@dataclass(frozen=True)
class DemandDetailData:
    issue: DemandDetailView | None
    workflow: WorkflowProgress | None
    checklists: list[ChecklistProgress]
    error: str | None
    status_code: int


class DemandCenterService:
    """Orquestra apenas leituras do Redmine para as telas de acompanhamento."""

    def list(
        self,
        reader: RedmineReadService | None,
        filters: DemandFilters,
        redmine_url: str | None,
    ) -> DemandCenterData:
        if reader is None:
            return self._empty(filters, "Redmine não configurado.")
        try:
            projects, priorities, statuses = reader.demand_options()
            issues, total_count = self._issues_for_filters(reader, filters)
            return DemandCenterData(
                issues=[self._view(issue, redmine_url) for issue in issues],
                projects=projects,
                statuses=statuses,
                trackers=reader.trackers(),
                priorities=priorities,
                users=reader.users(),
                filters=filters,
                total_count=total_count,
                total_pages=max(1, ceil(total_count / PAGE_SIZE)),
                error=None,
            )
        except (httpx.HTTPError, KeyError, TypeError, ValueError) as error:
            LOGGER.warning(
                "Falha sanitizada ao consultar Central de Demandas: %s",
                type(error).__name__,
            )
            return self._empty(filters, "Não foi possível consultar as demandas no Redmine.")

    def detail(
        self,
        reader: RedmineReadService | None,
        issue_id: int,
        redmine_url: str | None,
    ) -> DemandDetailData:
        if reader is None:
            return DemandDetailData(None, None, [], "Redmine não configurado.", 503)
        try:
            issue = reader.issue(issue_id)
            _, _, statuses = reader.demand_options()
            try:
                available_fields = reader.custom_fields()
            except (AttributeError, httpx.HTTPError, KeyError, TypeError, ValueError):
                available_fields = []
            base = self._view(issue, redmine_url)
            return DemandDetailData(
                DemandDetailView(
                    **base.__dict__,
                    description=str(self._value(issue, "description") or "Sem descrição."),
                    custom_fields=self._custom_fields(issue),
                    journals=self._journals(issue),
                ),
                WorkflowProgressService().build(issue, statuses),
                ChecklistProgressService().build(
                    available_fields,
                    self._value(issue, "custom_fields") or [],
                ),
                None,
                200,
            )
        except httpx.HTTPStatusError as error:
            if error.response.status_code == 404:
                return DemandDetailData(None, None, [], "Demanda não encontrada.", 404)
            LOGGER.warning(
                "Falha sanitizada ao consultar detalhe de demanda: HTTP %s",
                error.response.status_code,
            )
            return DemandDetailData(
                None,
                None,
                [],
                "Não foi possível consultar a demanda no Redmine.",
                503,
            )
        except (httpx.HTTPError, KeyError, TypeError, ValueError) as error:
            LOGGER.warning(
                "Falha sanitizada ao consultar detalhe de demanda: %s",
                type(error).__name__,
            )
            return DemandDetailData(
                None,
                None,
                [],
                "Não foi possível consultar a demanda no Redmine.",
                503,
            )

    def _empty(self, filters: DemandFilters, error: str) -> DemandCenterData:
        return DemandCenterData([], [], [], [], [], [], filters, 0, 1, error)

    def _issues_for_filters(
        self,
        reader: RedmineReadService,
        filters: DemandFilters,
    ) -> tuple[list[object], int]:
        if not filters.text:
            page = reader.issues_page(
                limit=PAGE_SIZE,
                offset=(filters.page - 1) * PAGE_SIZE,
                project_id=filters.project_id,
                status_id=filters.status_id or filters.status,
                tracker_id=filters.tracker_id,
                priority_id=filters.priority_id,
                assigned_to_id=filters.assigned_to_id,
            )
            return page.issues, page.total_count
        return self._text_filtered_page(reader, filters)

    def _text_filtered_page(
        self,
        reader: RedmineReadService,
        filters: DemandFilters,
    ) -> tuple[list[object], int]:
        """Filtra o assunto sem depender de parâmetros não documentados da API."""

        text = filters.text.casefold()
        start = (filters.page - 1) * PAGE_SIZE
        end = start + PAGE_SIZE
        offset = 0
        matches = 0
        selected: list[object] = []
        while True:
            source = reader.issues_page(
                limit=100,
                offset=offset,
                project_id=filters.project_id,
                status_id=filters.status_id or filters.status,
                tracker_id=filters.tracker_id,
                priority_id=filters.priority_id,
                assigned_to_id=filters.assigned_to_id,
            )
            for issue in source.issues:
                if text not in str(self._value(issue, "subject") or "").casefold():
                    continue
                if start <= matches < end:
                    selected.append(issue)
                matches += 1
            offset += len(source.issues)
            if offset >= source.total_count or not source.issues:
                return selected, matches

    def _view(self, issue: object, redmine_url: str | None) -> DemandView:
        custom_fields = self._custom_fields(issue)
        area = next(
            (
                value
                for name, value in custom_fields
                if name.casefold() in {"área solicitante", "area solicitante", "área"}
            ),
            "Não informada",
        )
        return DemandView(
            id=int(self._value(issue, "id") or 0),
            subject=str(self._value(issue, "subject") or "Sem assunto"),
            project=self._name(self._value(issue, "project")),
            tracker=self._name(self._value(issue, "tracker")),
            status=self._name(self._value(issue, "status")),
            priority=self._name(self._value(issue, "priority")),
            assignee=self._name(self._value(issue, "assigned_to")),
            author=self._name(self._value(issue, "author")),
            created_at=str(self._value(issue, "created_on") or "Indisponível"),
            updated_at=str(self._value(issue, "updated_on") or "Indisponível"),
            redmine_url=redmine_url,
            area=area,
        )

    def _custom_fields(self, issue: object) -> list[tuple[str, str]]:
        values = self._value(issue, "custom_fields") or []
        return [
            (
                str(self._value(field, "name") or "Campo personalizado"),
                self._display_value(self._value(field, "value")),
            )
            for field in values
        ]

    def _journals(self, issue: object) -> list[JournalView]:
        journals = self._value(issue, "journals") or []
        return [
            JournalView(
                created_at=str(self._value(journal, "created_on") or "Indisponível"),
                user=self._name(self._value(journal, "user")),
                changes=[
                    self._journal_change(detail) for detail in self._value(journal, "details") or []
                ],
                notes=str(self._value(journal, "notes") or "") or None,
            )
            for journal in journals
        ]

    def _journal_change(self, detail: object) -> str:
        property_name = str(self._value(detail, "property") or "alteração")
        old_value = self._display_value(self._value(detail, "old_value"))
        new_value = self._display_value(self._value(detail, "new_value"))
        return f"{property_name}: {old_value} → {new_value}"

    @staticmethod
    def _value(item: object, name: str) -> object | None:
        if isinstance(item, dict):
            return item.get(name)
        return getattr(item, name, None)

    def _name(self, item: object | None) -> str:
        return str(self._value(item, "name") or "Não informado")

    @staticmethod
    def _display_value(value: object | None) -> str:
        if value in (None, ""):
            return "Não informado"
        if isinstance(value, list):
            return ", ".join(str(item) for item in value)
        return str(value)
