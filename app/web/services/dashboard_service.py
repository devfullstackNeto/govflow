"""Agregação resiliente e paginada dos dados executivos do Dashboard."""

import logging
from collections import Counter
from dataclasses import dataclass
from datetime import datetime

import httpx

from app.application.dto.runtime import CheckResult
from app.modules.redmine.application.issue_classification_service import (
    IssueClassification,
    IssueClassificationService,
)
from app.modules.redmine.application.read_service import RedmineReadService

LOGGER = logging.getLogger(__name__)
CHART_SAMPLE_SIZE = 100


@dataclass(frozen=True)
class DashboardData:
    cards: dict[str, str]
    issues: list[object]
    projects: list[object]
    charts: dict[str, dict[str, int]]
    health: list[CheckResult]
    error: str | None
    updated_at: str
    redmine_url: str | None
    workflow: tuple["WorkflowStageData", ...]
    chart_scope: str = ""


@dataclass(frozen=True)
class WorkflowStageData:
    name: str
    label: str
    count: int
    status_id: int | None


class DashboardService:
    """Usa contagens no servidor e limita amostras de gráficos e atividade."""

    def build(
        self,
        reader: RedmineReadService | None,
        health: list[CheckResult],
        redmine_url: str | None = None,
    ) -> DashboardData:
        empty = {"status": {}, "project": {}, "priority": {}}
        labels = (
            "Projetos",
            "Demandas",
            "Abertas",
            "Encerradas",
            "PDS 2.0",
            "Legado SEMA",
            "Usuários",
            "Trackers",
            "Status",
            "Redmine",
        )
        unavailable = {key: "Indisponível" for key in labels}
        if reader is None:
            return DashboardData(
                unavailable,
                [],
                [],
                empty,
                health,
                "Redmine não configurado.",
                self._time(),
                None,
                (),
            )
        try:
            overview = reader.overview()
            projects, _, statuses = reader.demand_options()
            trackers = reader.trackers()
            pds_filter = IssueClassificationService().tracker_filter(
                IssueClassification.PDS,
                trackers,
            )
            total = self._count(reader, status_id="*")
            opened = self._count(reader, status_id="open")
            closed = self._count(reader, status_id="closed")
            pds = self._count(reader, status_id="*", tracker_id=pds_filter)
            recent = reader.issues_page(
                limit=10,
                offset=0,
                status_id="*",
                sort="updated_on:desc",
            ).issues
            sample = reader.issues_page(
                limit=CHART_SAMPLE_SIZE,
                offset=0,
                status_id="*",
                tracker_id=pds_filter,
                sort="updated_on:desc",
            ).issues
            charts = self._charts(sample)
            cards = {
                "Projetos": str(overview.projects),
                "Demandas": str(total),
                "Abertas": str(opened),
                "Encerradas": str(closed),
                "PDS 2.0": str(pds),
                "Legado SEMA": str(max(0, total - pds)),
                "Usuários": str(overview.users),
                "Trackers": str(overview.trackers),
                "Status": str(overview.statuses),
                "Redmine": "OK",
            }
            status_ids = {item.name: item.id for item in statuses if getattr(item, "name", None)}
            workflow = tuple(
                WorkflowStageData(
                    name,
                    label,
                    charts["status"].get(name, 0),
                    status_ids.get(name),
                )
                for name, label in self._workflow_labels()
            )
            return DashboardData(
                cards,
                recent,
                projects[:10],
                charts,
                health,
                None,
                self._time(),
                redmine_url,
                workflow,
                f"Últimas {len(sample)} issues PDS retornadas pelo Redmine.",
            )
        except (httpx.HTTPError, KeyError, TypeError, ValueError, AttributeError) as error:
            LOGGER.warning(
                "Falha sanitizada ao montar Dashboard: %s",
                type(error).__name__,
            )
            return DashboardData(
                unavailable,
                [],
                [],
                empty,
                health,
                "Não foi possível consultar os indicadores no Redmine.",
                self._time(),
                redmine_url,
                (),
            )

    @staticmethod
    def _count(
        reader: RedmineReadService,
        *,
        status_id: str,
        tracker_id: int | str | None = None,
    ) -> int:
        return reader.issues_page(
            limit=1,
            offset=0,
            status_id=status_id,
            tracker_id=tracker_id,
        ).total_count

    @staticmethod
    def _charts(issues: list[object]) -> dict[str, dict[str, int]]:
        charts: dict[str, Counter[str]] = {
            "status": Counter(),
            "project": Counter(),
            "priority": Counter(),
        }
        for issue in issues:
            charts["status"][str(issue.status.get("name", "Sem dados"))] += 1
            charts["project"][str(issue.project.get("name", "Sem dados"))] += 1
            charts["priority"][str((issue.priority or {}).get("name", "Sem dados"))] += 1
        return {key: dict(values) for key, values in charts.items()}

    @staticmethod
    def _workflow_labels() -> tuple[tuple[str, str], ...]:
        return (
            ("Nova", "Registro"),
            ("Em Triagem", "Triagem"),
            ("Em Análise", "Análise"),
            ("Priorizada", "Priorização"),
            ("Planejada", "Planejamento"),
            ("Em Execução", "Execução"),
            ("Em Validação Técnica", "Validação"),
            ("Em Homologação", "Homologação"),
            ("Pronta para Implantação", "Implantação"),
            ("Implantada", "Produção"),
            ("Em Recebimento", "Recebimento"),
            ("Encerrada", "Encerramento"),
        )

    @staticmethod
    def _time() -> str:
        return datetime.now().strftime("%d/%m/%Y %H:%M")
