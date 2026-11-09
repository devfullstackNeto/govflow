"""Fila operacional real por persona, consultada no Redmine."""

from __future__ import annotations

import logging
from dataclasses import dataclass

import httpx

from app.modules.identity import CurrentUser
from app.modules.redmine.application.issue_classification_service import (
    IssueClassification,
    IssueClassificationService,
)
from app.modules.redmine.application.pds_status import canonical_status
from app.modules.redmine.application.read_service import RedmineReadService
from app.web.services.role_experience_service import RoleExperienceService
from app.web.services.workflow_progress_service import (
    EXPECTED_OWNER,
    NEXT_ACTION,
    TRANSVERSE_STATUSES,
    WorkflowProgressService,
)

LOGGER = logging.getLogger(__name__)


@dataclass(frozen=True)
class WorkItem:
    issue_id: int
    demand_key: str
    subject: str
    stage: str
    macro_stage: str
    operational_state: str | None
    current_owner: str
    expected_owner: str
    next_action: str
    project: str
    updated_at: str


@dataclass(frozen=True)
class MyWorkData:
    assigned: tuple[WorkItem, ...]
    blocked: tuple[WorkItem, ...]
    validations: tuple[WorkItem, ...]
    homologations: tuple[WorkItem, ...]
    error: str | None = None


class MyWorkService:
    """Consulta a fila pessoal real; o simulador preserva a fila por papel."""

    def build(
        self,
        reader: RedmineReadService | None,
        user: CurrentUser,
    ) -> MyWorkData:
        if reader is None:
            return MyWorkData((), (), (), (), "Redmine não configurado.")
        if not user.authenticated:
            return MyWorkData(
                (),
                (),
                (),
                (),
                "Identidade institucional não disponível.",
            )
        try:
            _, _, statuses = reader.demand_options()
            trackers = reader.trackers()
            experience = RoleExperienceService()
            focus = experience.focus_statuses(user)
            status_ids = [
                str(status.id)
                for status in statuses
                if canonical_status(status.name) in (*focus, "Bloqueada")
            ]
            if not status_ids:
                return MyWorkData((), (), (), ())
            tracker_filter = IssueClassificationService().tracker_filter(
                IssueClassification.PDS,
                trackers,
            )
            query: dict[str, object] = {
                "limit": 50,
                "offset": 0,
                "status_id": "|".join(status_ids),
                "tracker_id": tracker_filter,
                "sort": "updated_on:desc",
            }
            if not user.demo:
                if user.redmine_user_id is None:
                    return MyWorkData((), (), (), (), "Identidade institucional não disponível.")
                query["assigned_to_id"] = user.redmine_user_id
            page = reader.issues_page(**query)
            issues = list(page.issues)
            if not user.demo:
                authored_query = dict(query)
                authored_query.pop("assigned_to_id", None)
                authored_query["author_id"] = user.redmine_user_id
                authored = reader.issues_page(**authored_query).issues
                issues = list(
                    {
                        int(getattr(issue, "id")): issue
                        for issue in (*issues, *authored)
                    }.values()
                )
                issues = [
                    issue
                    for issue in issues
                    if any(
                        str((getattr(issue, field, None) or {}).get("id") or "")
                        == str(user.redmine_user_id)
                        for field in ("author", "assigned_to")
                    )
                    and (experience.contextual_actions(
                        user,
                        str((getattr(issue, "status", None) or {}).get("name") or ""),
                        issue,
                    )
                    or (
                        str((getattr(issue, "status", None) or {}).get("name") or "") == "Bloqueada"
                        and (getattr(issue, "assigned_to", None) or {}).get("id")
                        == user.redmine_user_id
                    ))
                ]
            items = tuple(self._item(issue) for issue in issues)
            blocked = tuple(item for item in items if item.stage == "Bloqueada")
            validations = tuple(
                item for item in items
                if canonical_status(item.stage) == "Em Validação Técnica"
            )
            homologations = tuple(
                item for item in items
                if canonical_status(item.stage) == "Em Homologação"
            )
            assigned = tuple(
                item
                for item in items
                if item not in blocked and item not in validations and item not in homologations
            )
            return MyWorkData(assigned, blocked, validations, homologations)
        except (httpx.HTTPError, KeyError, TypeError, ValueError, AttributeError) as error:
            LOGGER.warning(
                "Falha sanitizada ao consultar Meu Trabalho: %s",
                type(error).__name__,
            )
            return MyWorkData(
                (),
                (),
                (),
                (),
                "Não foi possível consultar sua fila no Redmine.",
            )

    @staticmethod
    def _item(issue: object) -> WorkItem:
        identifier = int(getattr(issue, "id"))
        status = getattr(issue, "status", {}) or {}
        assigned_to = getattr(issue, "assigned_to", None) or {}
        project = getattr(issue, "project", None) or {}
        stage = str(status.get("name") or "Não informado")
        canonical = canonical_status(stage)
        return WorkItem(
            issue_id=identifier,
            demand_key=f"DEM-{identifier}",
            subject=str(getattr(issue, "subject", "Sem assunto")),
            stage=stage,
            macro_stage=WorkflowProgressService.macro_stage_label(stage),
            operational_state=stage if stage in TRANSVERSE_STATUSES else None,
            current_owner=str(assigned_to.get("name") or "Não atribuído"),
            expected_owner=EXPECTED_OWNER.get(canonical, "Responsável não definido"),
            next_action=MyWorkService._next_action(canonical),
            project=str(project.get("name") or "Projeto não informado"),
            updated_at=str(getattr(issue, "updated_on", None) or "Indisponível"),
        )

    @staticmethod
    def _next_action(stage: str) -> str:
        return NEXT_ACTION.get(stage, "Acompanhar demanda")
