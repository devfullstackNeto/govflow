from types import SimpleNamespace

import httpx

from app.web.services.demand_project_catalog_service import (
    DemandProjectCatalogService,
)


def project(project_id: int, name: str):
    return SimpleNamespace(id=project_id, name=name, identifier=f"p{project_id}")


class Reader:
    def __init__(self) -> None:
        self.projects = [
            project(1, "Projeto habilitado"),
            project(2, "Projeto sem Demanda"),
            project(3, "Projeto sem confirmação"),
            project(4, "Projeto com trackers vazio"),
        ]
        self.calls = 0

    def demand_options(self):
        return self.projects, [], []

    def project_details(self, project_id: int):
        self.calls += 1
        if project_id == 3:
            raise httpx.ConnectError("indisponível")
        if project_id == 4:
            return SimpleNamespace(trackers=[])
        tracker_name = "Demanda" if project_id == 1 else "Tarefa"
        return SimpleNamespace(
            trackers=[SimpleNamespace(id=10 + project_id, name=tracker_name)]
        )


def test_catalog_only_exposes_projects_confirmed_with_demand_tracker() -> None:
    reader = Reader()
    catalog = DemandProjectCatalogService().build(reader)

    assert [item.id for item in catalog.visible] == [1, 2, 3, 4]
    assert [item.id for item in catalog.enabled] == [1, 3, 4]
    assert [item.id for item in catalog.confirmed] == [1]
    assert [item.id for item in catalog.indeterminate] == [3, 4]
    assert [item.project.id for item in catalog.filtered] == [2]
    assert catalog.demand_tracker_id == 11
    assert catalog.filtered[0].reason == "Tracker Demanda não habilitado no projeto."
    assert catalog.indeterminate == (
        reader.projects[2],
        reader.projects[3],
    )


def test_catalog_cache_is_controlled_and_can_be_refreshed() -> None:
    reader = Reader()
    service = DemandProjectCatalogService(ttl_seconds=60)

    first = service.build(reader, cache_key="redmine")
    cached = service.build(reader, cache_key="redmine")
    refreshed = service.build(reader, cache_key="redmine", refresh=True)

    assert cached is first
    assert refreshed is not first
    assert reader.calls == 8
