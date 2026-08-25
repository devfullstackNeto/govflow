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
from app.modules.redmine.application.read_service import RedmineReadService
from app.web.services.role_experience_service import RoleExperienceService

LOGGER = logging.getLogger(__name__)


@dataclass(frozen=True)
class WorkItem:
    issue_id: int
    demand_key: str
    subject: str
    stage: str
    current_owner: str
    next_action: str


@dataclass(frozen=True)
class MyWorkData:
    assigned: tuple[WorkItem, ...]
    blocked: tuple[WorkItem, ...]
    validations: tuple[WorkItem, ...]
    homologations: tuple[WorkItem, ...]
    error: str | None = None


class MyWorkService:
    """Consulta estados relevantes ao papel, inclusive Nova sem responsável."""

    def build(
        self,
        reader: RedmineReadService | None,
        user: CurrentUser,
    ) -> MyWorkData:
        if reader is None:
            return MyWorkData((), (), (), (), "Redmine não configurado.")
        try:
            _, _, statuses = reader.demand_options()
            trackers = reader.trackers()
            focus = RoleExperienceService().for_user(user).focus_statuses
            status_ids = [
                str(status.id)
                for status in statuses
                if status.name in focus or status.name == "Bloqueada"
            ]
            if not status_ids:
                return MyWorkData((), (), (), ())
            tracker_filter = IssueClassificationService().tracker_filter(
                IssueClassification.PDS,
                trackers,
            )
            page = reader.issues_page(
                limit=50,
                offset=0,
                status_id="|".join(status_ids),
                tracker_id=tracker_filter,
                sort="updated_on:desc",
            )
            items = tuple(self._item(issue) for issue in page.issues)
            blocked = tuple(item for item in items if item.stage == "Bloqueada")
            validations = tuple(item for item in items if item.stage == "Em Validação Técnica")
            homologations = tuple(item for item in items if item.stage == "Em Homologação")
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
        stage = str(status.get("name") or "Não informado")
        return WorkItem(
            issue_id=identifier,
            demand_key=f"DEM-{identifier}",
            subject=str(getattr(issue, "subject", "Sem assunto")),
            stage=stage,
            current_owner=str(assigned_to.get("name") or "Não atribuído"),
            next_action=MyWorkService._next_action(stage),
        )

    @staticmethod
    def _next_action(stage: str) -> str:
        return {
            "Nova": "Realizar triagem",
            "Em Triagem": "Concluir triagem",
            "Em Análise": "Concluir análise",
            "Planejada": "Iniciar execução",
            "Em Execução": "Atualizar execução",
            "Em Validação Técnica": "Validar tecnicamente",
            "Em Homologação": "Homologar",
            "Implantada": "Enviar para recebimento",
            "Em Recebimento": "Registrar recebimento",
            "Bloqueada": "Tratar impedimento",
        }.get(stage, "Acompanhar demanda")
