"""Agregação resiliente dos dados executivos exibidos no Dashboard."""

from collections import Counter
from dataclasses import dataclass
from datetime import datetime

from app.application.dto.runtime import CheckResult
from app.modules.redmine.application.read_service import RedmineReadService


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


class DashboardService:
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
            "Usuários",
            "Trackers",
            "Status",
            "Redmine",
        )
        unavailable = {key: "Indisponível" for key in labels}
        if reader is None:
            return DashboardData(
                unavailable, [], [], empty, health, "Redmine não configurado.", self._time(), None
            )
        try:
            overview, issues = reader.overview(), reader.issues()
            _, _, statuses = reader.demand_options()
            closed = {item.id for item in statuses if item.is_closed}
            charts = {"status": Counter(), "project": Counter(), "priority": Counter()}
            for issue in issues:
                charts["status"][str(issue.status.get("name", "Sem dados"))] += 1
                charts["project"][str(issue.project.get("name", "Sem dados"))] += 1
                charts["priority"][str((issue.priority or {}).get("name", "Sem dados"))] += 1
            cards = {
                "Projetos": str(overview.projects),
                "Demandas": str(len(issues)),
                "Usuários": str(overview.users),
                "Trackers": str(overview.trackers),
                "Status": str(overview.statuses),
                "Redmine": "OK",
            }
            cards["Abertas"] = str(
                sum(int(issue.status.get("id", 0)) not in closed for issue in issues)
            )
            cards["Encerradas"] = str(
                sum(int(issue.status.get("id", 0)) in closed for issue in issues)
            )
            return DashboardData(
                cards,
                issues[:10],
                reader.demand_options()[0][:10],
                charts,
                health,
                None,
                self._time(),
                redmine_url,
            )
        except Exception as error:
            return DashboardData(
                unavailable,
                [],
                [],
                empty,
                health,
                "Dados indisponíveis: " + str(error),
                self._time(),
                redmine_url,
            )

    @staticmethod
    def _time() -> str:
        return datetime.now().strftime("%d/%m/%Y %H:%M")
