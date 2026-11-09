"""Serviços de consulta e apresentação da Central de Demandas."""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass
from dataclasses import field as dataclass_field
from math import ceil
from urllib.parse import urlencode

import httpx

from app.modules.identity import CurrentUser
from app.modules.redmine.application.issue_classification_service import (
    IssueClassification,
    IssueClassificationService,
)
from app.modules.redmine.application.pds_status import canonical_status
from app.modules.redmine.application.read_service import RedmineReadService
from app.web.services.checklist_progress_service import (
    ChecklistProgress,
    ChecklistProgressService,
)
from app.web.services.process_document_service import (
    ProcessDocumentService,
    ProcessDocumentView,
)
from app.web.services.workflow_progress_service import (
    EXPECTED_OWNER,
    NEXT_ACTION,
    WorkflowProgress,
    WorkflowProgressService,
)

LOGGER = logging.getLogger(__name__)
PAGE_SIZE = 25


@dataclass(frozen=True)
class DemandFilters:
    text: str | None = None
    project_id: int | None = None
    status_id: int | str | None = None
    tracker_id: int | None = None
    priority_id: int | None = None
    assigned_to_id: int | None = None
    status: str | None = None
    classification: str | None = None
    view: str = "list"
    page: int = 1

    def query_string(self, page: int | None = None, view: str | None = None) -> str:
        selected_view = self.view if view is None else view
        values: dict[str, int | str | None] = {
            "text": self.text,
            "project_id": self.project_id,
            "status_id": self.status_id,
            "tracker_id": self.tracker_id,
            "priority_id": self.priority_id,
            "assigned_to_id": self.assigned_to_id,
            "status": self.status,
            "classification": self.classification,
            "view": selected_view if selected_view == "kanban" else None,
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
    next_action: str | None
    expected_owner: str | None
    macro_stage: str | None
    operational_state: str | None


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
    description: str | None
    created_at: str
    author: str

    @property
    def origin(self) -> str:
        prefix = "GovFlow Evidence | origin="
        if self.description and self.description.startswith(prefix):
            return self.description.removeprefix(prefix).strip() or "Não informada"
        return "Não informada"

    @property
    def previewable(self) -> bool:
        return (self.content_type or "").casefold() in {
            "application/pdf",
            "image/jpeg",
            "image/png",
            "image/webp",
            "text/plain",
        }


@dataclass(frozen=True)
class DemandDetailView(DemandView):
    description: str
    custom_fields: list[tuple[str, str]]
    journals: list[JournalView]
    relations: list[RelationView]
    attachments: list[AttachmentView]

    @property
    def external_evidence(self) -> list[AttachmentView]:
        prefix = f"DEMANDA-{self.id}_"
        return [item for item in self.attachments if not item.filename.startswith(prefix)]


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
    source_issues: dict[int, object] = dataclass_field(default_factory=dict)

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
    source_issue: object | None = None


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
                source_issues={
                    int(self._value(issue, "id") or 0): issue for issue in issues
                },
            )
        except (httpx.HTTPError, KeyError, TypeError, ValueError) as error:
            LOGGER.warning(
                "Falha sanitizada ao consultar Central de Demandas: %s",
                type(error).__name__,
            )
            return self._empty(filters, "Não foi possível consultar as demandas no Redmine.")

    def personal(
        self,
        reader: RedmineReadService | None,
        user: CurrentUser,
        redmine_url: str | None,
    ) -> DemandCenterData:
        """Lista demandas criadas pelo usuário ou atualmente atribuídas a ele."""

        filters = DemandFilters(classification=IssueClassification.PDS.value)
        if reader is None:
            return self._empty(filters, "Redmine não configurado.")
        if not user.authenticated or user.redmine_user_id is None:
            return self._empty(filters, "Identidade institucional não disponível.")
        try:
            projects, priorities, statuses = reader.demand_options()
            trackers = reader.trackers()
            tracker_filter = self._classifier.tracker_filter(
                IssueClassification.PDS,
                trackers,
            )
            common = {
                "limit": 100,
                "offset": 0,
                "status_id": "*",
                "tracker_id": tracker_filter,
                "sort": "updated_on:desc",
            }
            authored = reader.issues_page(
                **common,
                author_id=user.redmine_user_id,
            ).issues
            assigned = reader.issues_page(
                **common,
                assigned_to_id=user.redmine_user_id,
            ).issues
            unique = {
                int(self._value(issue, "id") or 0): issue for issue in (*authored, *assigned)
            }
            issues = sorted(
                unique.values(),
                key=lambda issue: str(self._value(issue, "updated_on") or ""),
                reverse=True,
            )
            project_ids = user.project_ids
            return DemandCenterData(
                issues=[self._view(issue, redmine_url) for issue in issues],
                projects=[project for project in projects if int(project.id) in project_ids],
                statuses=statuses,
                trackers=trackers,
                priorities=priorities,
                users=[user],
                filters=filters,
                total_count=len(issues),
                total_pages=1,
                error=None,
                source_issues={
                    int(self._value(issue, "id") or 0): issue for issue in issues
                },
            )
        except (httpx.HTTPError, KeyError, TypeError, ValueError, AttributeError) as error:
            LOGGER.warning(
                "Falha sanitizada ao consultar Minhas Demandas: %s",
                type(error).__name__,
            )
            return self._empty(filters, "Não foi possível consultar suas demandas no Redmine.")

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
                issue,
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
        direct_id = re.fullmatch(r"\s*#?(\d+)\s*", filters.text or "")
        if direct_id:
            try:
                issue = reader.issue(int(direct_id.group(1)))
            except httpx.HTTPStatusError as error:
                if error.response.status_code == 404:
                    return [], 0
                raise
            return (
                ([issue], 1)
                if self._matches_direct_filters(issue, filters, tracker_id)
                else ([], 0)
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

    def _matches_direct_filters(
        self,
        issue: object,
        filters: DemandFilters,
        tracker_id: int | str | None,
    ) -> bool:
        """Mantém os filtros ativos ao resolver uma busca exata por ID."""

        expected = (
            ("project", filters.project_id),
            ("status", filters.status_id),
            ("tracker", tracker_id),
            ("priority", filters.priority_id),
            ("assigned_to", filters.assigned_to_id),
        )
        for attribute, selected_id in expected:
            if selected_id is None:
                continue
            observed = self._value(self._value(issue, attribute), "id")
            accepted_ids = str(selected_id).split("|")
            if str(observed) not in accepted_ids:
                return False
        if filters.status:
            is_closed = self._value(self._value(issue, "status"), "is_closed")
            if is_closed is not None and bool(is_closed) != (filters.status == "closed"):
                return False
        return True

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
        classification = self._classifier.classify(issue)
        status = self._name(self._value(issue, "status"))
        canonical = canonical_status(status)
        return DemandView(
            id=int(self._value(issue, "id") or 0),
            subject=str(self._value(issue, "subject") or "Sem assunto"),
            project=self._name(self._value(issue, "project")),
            tracker=self._name(self._value(issue, "tracker")),
            status=status,
            priority=self._name(self._value(issue, "priority")),
            assignee=self._name(self._value(issue, "assigned_to")),
            author=self._name(self._value(issue, "author")),
            created_at=str(self._value(issue, "created_on") or "Indisponível"),
            updated_at=str(self._value(issue, "updated_on") or "Indisponível"),
            redmine_url=redmine_url,
            area=area,
            classification=classification.value,
            next_action=(
                NEXT_ACTION.get(canonical, "Consultar o status no Redmine")
                if classification is IssueClassification.PDS
                else None
            ),
            expected_owner=(
                EXPECTED_OWNER.get(canonical, "Responsável não definido")
                if classification is IssueClassification.PDS
                else None
            ),
            macro_stage=(
                WorkflowProgressService.macro_stage_label(status)
                if classification is IssueClassification.PDS
                else None
            ),
            operational_state=(
                status
                if classification is IssueClassification.PDS
                and status in {"Em Complementação", "Em Correção", "Bloqueada", "Suspensa"}
                else None
            ),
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
                description=(
                    str(self._value(item, "description"))
                    if self._value(item, "description")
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
