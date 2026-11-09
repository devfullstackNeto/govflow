from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from app.web import main


class DemoReader:
    def demand_options(self):
        return (
            [
                SimpleNamespace(
                    id=42,
                    identifier="sema-governanca-desenvolvimento",
                    name="Projeto SEMA",
                )
            ],
            [],
            [],
        )

    def issues_page(self, **_kwargs):
        return SimpleNamespace(issues=[], total_count=0)

    def trackers(self):
        return []

    def users(self):
        return []

    def issues(self):
        return [
            SimpleNamespace(
                id=99,
                subject="[GOVFLOW_DEMO_SEMA] DEM-SGLA-001 — Painel Gerencial",
            )
        ]


@pytest.mark.usefixtures("demo_portal")
def test_sema_project_renders_coherent_golden_path(monkeypatch) -> None:
    monkeypatch.setattr(main, "_services", lambda: (DemoReader(), None, "http://redmine"))

    response = TestClient(main.app).get("/projects/sema?tab=team")

    assert response.status_code == 200
    assert "SEMA — Governança e Desenvolvimento de Sistemas" in response.text
    assert "Ana Souza" in response.text
    assert "Demandante" in response.text


@pytest.mark.usefixtures("demo_portal")
def test_sema_demo_links_main_demand_and_states_ea_limitation(monkeypatch) -> None:
    monkeypatch.setattr(main, "_services", lambda: (DemoReader(), None, "http://redmine"))

    response = TestClient(main.app).get("/demo/sema")

    assert response.status_code == 200
    assert 'href="/demands?text=DEM-SGLA-001"' in response.text
    assert "EA real" in response.text
    assert "Não configurado" in response.text
