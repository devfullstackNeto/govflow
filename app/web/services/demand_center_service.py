"""Serviços de consulta e apresentação da Central de Demandas."""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass
from math import ceil
from urllib.parse import urlencode

import httpx

from app.modules.redmine.application.issue_classification_service import (
    IssueClassification,
    IssueClassificationService,
)
from app.modules.redmine.application.read_service import RedmineReadService
from app.web.services.checklist_progress_service import (
    ChecklistProgress,
    ChecklistProgressService,
)
from app.web.services.process_document_service import (
    ProcessDocumentService,
    ProcessDocumentView,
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
    classification: str | None = None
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
            "classification": self.classification,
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
    classification: str


@dataclass(frozen=True)
class JournalView:
    created_at: str
    user: str
    changes: list[str]
    notes: str | None


@dataclass(frozen=True)
class RelationView:
    issue_id: int
    relation_type: str


@dataclass(frozen=True)
class AttachmentView:
    id: int
    filename: str
    filesize: int | None
    content_type: str | None
    content_url: str | None
    created_at: str
    author: str


@dataclass(frozen=True)
class DemandDetailView(DemandView):
    description: str
    custom_fields: list[tuple[str, str]]
    journals: list[JournalView]
    relations: list[RelationView]
    attachments: list[AttachmentView]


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
    documents: tuple[ProcessDocumentView, ...]
    error: str | None
    status_code: int


class DemandCenterService:
    """Orquestra apenas leituras do Redmine para as telas de acompanhamento."""

    def __init__(self) -> None:
        self._classifier = IssueClassificationService()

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
            trackers = reader.trackers()
            issues, total_count = self._issues_for_filters(reader, filters, trackers)
            return DemandCenterData(
                issues=[self._view(issue, redmine_url) for issue in issues],
                projects=projects,
                statuses=statuses,
                trackers=trackers,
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
            return DemandDetailData(None, None, [], (), "Redmine não configurado.", 503)
        try:
            issue = reader.issue(issue_id)
            classification = self._classifier.classify(issue)
            statuses: list[object] = []
            if classification is IssueClassification.PDS:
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
                    relations=self._relations(issue),
                    attachments=self._attachments(issue),
                ),
                (
                    WorkflowProgressService().build(issue, statuses)
                    if classification is IssueClassification.PDS
                    else None
                ),
                (
                    ChecklistProgressService().build(
                        available_fields,
                        self._value(issue, "custom_fields") or [],
                    )
                    if classification is IssueClassification.PDS
                    else []
                ),
                ProcessDocumentService().catalog(
                    issue,
                    legacy=classification is not IssueClassification.PDS,
                ),
                None,
                200,
            )
        except httpx.HTTPStatusError as error:
            if error.response.status_code == 404:
                return DemandDetailData(None, None, [], (), "Demanda não encontrada.", 404)
            LOGGER.warning(
                "Falha sanitizada ao consultar detalhe de demanda: HTTP %s",
                error.response.status_code,
            )
            return DemandDetailData(
                None,
                None,
                [],
                (),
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
                (),
                "Não foi possível consultar a demanda no Redmine.",
                503,
            )

    def _empty(self, filters: DemandFilters, error: str) -> DemandCenterData:
        return DemandCenterData([], [], [], [], [], [], filters, 0, 1, error)

    def _issues_for_filters(
        self,
        reader: RedmineReadService,
        filters: DemandFilters,
        trackers: list[object],
    ) -> tuple[list[object], int]:
        tracker_id: int | str | None = filters.tracker_id
        if not tracker_id and filters.classification in set(IssueClassification):
            tracker_id = self._classifier.tracker_filter(
                IssueClassification(filters.classification),
                trackers,
            )
        page = reader.issues_page(
            limit=PAGE_SIZE,
            offset=(filters.page - 1) * PAGE_SIZE,
            project_id=filters.project_id,
            status_id=filters.status_id or filters.status,
            tracker_id=tracker_id,
            priority_id=filters.priority_id,
            assigned_to_id=filters.assigned_to_id,
            subject=f"~{filters.text.strip()}" if filters.text else None,
        )
        return page.issues, page.total_count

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
            classification=self._classifier.classify(issue).value,
        )

    def _custom_fields(self, issue: object) -> list[tuple[str, str]]:
        values = self._value(issue, "custom_fields") or []
        result = []
        for field in values:
            name = str(self._value(field, "name") or "Campo personalizado")
            raw_value = self._value(field, "value")
            if raw_value in (None, "", [], {}) or re.match(r"^(VT|H)\d{2}\b", name):
                continue
            result.append((name, self._display_value(raw_value)))
        return result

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

    def _relations(self, issue: object) -> list[RelationView]:
        issue_id = int(self._value(issue, "id") or 0)
        relations: list[RelationView] = []
        for relation in (self._value(issue, "relations") or [])[:50]:
            first = int(self._value(relation, "issue_id") or 0)
            second = int(self._value(relation, "issue_to_id") or 0)
            related_id = second if first == issue_id else first
            if related_id:
                relations.append(
                    RelationView(
                        issue_id=related_id,
                        relation_type=str(self._value(relation, "relation_type") or "relacionada"),
                    )
                )
        return relations

    def _attachments(self, issue: object) -> list[AttachmentView]:
        return [
            AttachmentView(
                id=int(self._value(item, "id") or 0),
                filename=str(self._value(item, "filename") or "Arquivo sem nome"),
                filesize=(
                    int(self._value(item, "filesize"))
                    if self._value(item, "filesize") is not None
                    else None
                ),
                content_type=(
                    str(self._value(item, "content_type"))
                    if self._value(item, "content_type")
                    else None
                ),
                content_url=(
                    str(self._value(item, "content_url"))
                    if self._value(item, "content_url")
                    else None
                ),
                created_at=str(self._value(item, "created_on") or "Indisponível"),
                author=self._name(self._value(item, "author")),
            )
            for item in self._value(issue, "attachments") or []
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
