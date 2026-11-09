from __future__ import annotations

import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass

import httpx

from app.modules.redmine.application.read_service import RedmineReadService


@dataclass(frozen=True)
class ProjectDemandEligibility:
    project: object
    state: str
    demand_tracker_id: int | None
    reason: str


@dataclass(frozen=True)
class DemandProjectCatalog:
    visible: tuple[object, ...]
    evaluations: tuple[ProjectDemandEligibility, ...]
    enabled: tuple[object, ...]
    confirmed: tuple[object, ...]
    indeterminate: tuple[object, ...]
    incompatible: tuple[object, ...]
    filtered: tuple[ProjectDemandEligibility, ...]
    demand_tracker_id: int | None


class DemandProjectCatalogService:
    """Filtra projetos somente quando o Redmine confirma o tracker Demanda."""

    def __init__(self, ttl_seconds: float = 60.0) -> None:
        self._ttl_seconds = ttl_seconds
        self._cache: dict[str, tuple[float, DemandProjectCatalog]] = {}

    def build(
        self,
        reader: RedmineReadService,
        *,
        cache_key: str | None = None,
        refresh: bool = False,
    ) -> DemandProjectCatalog:
        if cache_key and not refresh:
            cached = self._cache.get(cache_key)
            if cached and time.monotonic() - cached[0] < self._ttl_seconds:
                return cached[1]

        projects, _, _ = reader.demand_options()
        projects = tuple(projects)
        if projects:
            with ThreadPoolExecutor(max_workers=min(8, len(projects))) as executor:
                eligibility = tuple(
                    executor.map(
                        lambda project: self._eligibility(reader, project),
                        projects,
                    )
                )
        else:
            eligibility = ()
        confirmed = tuple(
            item.project for item in eligibility if item.state == "confirmed"
        )
        indeterminate = tuple(
            item.project for item in eligibility if item.state == "indeterminate"
        )
        incompatible = tuple(
            item.project for item in eligibility if item.state == "incompatible"
        )
        enabled = confirmed + indeterminate
        tracker_ids = {
            item.demand_tracker_id
            for item in eligibility
            if item.state == "confirmed" and item.demand_tracker_id is not None
        }
        result = DemandProjectCatalog(
            visible=projects,
            evaluations=eligibility,
            enabled=enabled,
            confirmed=confirmed,
            indeterminate=indeterminate,
            incompatible=incompatible,
            filtered=tuple(
                item for item in eligibility if item.state == "incompatible"
            ),
            demand_tracker_id=next(iter(tracker_ids)) if len(tracker_ids) == 1 else None,
        )
        if cache_key:
            self._cache[cache_key] = (time.monotonic(), result)
        return result

    @staticmethod
    def _eligibility(
        reader: RedmineReadService,
        project: object,
    ) -> ProjectDemandEligibility:
        try:
            details = reader.project_details(int(getattr(project, "id")))
        except (AttributeError, httpx.HTTPError, KeyError, TypeError, ValueError):
            return ProjectDemandEligibility(
                project=project,
                state="indeterminate",
                demand_tracker_id=None,
                reason="Compatibilidade não confirmada pela API do Redmine.",
            )
        trackers = getattr(details, "trackers", None)
        if not trackers:
            return ProjectDemandEligibility(
                project=project,
                state="indeterminate",
                demand_tracker_id=None,
                reason=(
                    "O Redmine retornou trackers=[]; a compatibilidade não pôde "
                    "ser determinada por esta API."
                ),
            )
        tracker = next(
            (
                item
                for item in trackers
                if str(getattr(item, "name", "")).strip().casefold() == "demanda"
            ),
            None,
        )
        if tracker is None:
            return ProjectDemandEligibility(
                project=project,
                state="incompatible",
                demand_tracker_id=None,
                reason="Tracker Demanda não habilitado no projeto.",
            )
        return ProjectDemandEligibility(
            project=project,
            state="confirmed",
            demand_tracker_id=int(getattr(tracker, "id")),
            reason="Projeto habilitado para novas demandas PDS 2.0.",
        )
