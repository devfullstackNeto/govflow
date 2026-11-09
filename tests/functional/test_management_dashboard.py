from types import SimpleNamespace

from fastapi.testclient import TestClient

from app.modules.redmine.application.models import Issue, IssuePage
from app.web import main


class Reader:
    def overview(self):
        return SimpleNamespace(projects=1, users=1, trackers=1, statuses=2)

    def projects(self):
        return [SimpleNamespace(id=1197, name="Piloto", identifier="piloto", description="")]

    def demand_options(self):
        return (
            self.projects(),
            [SimpleNamespace(id=3, name="Alta")],
            [
                SimpleNamespace(id=1, name="Nova"),
                SimpleNamespace(id=2, name="Bloqueada"),
            ],
        )

    def trackers(self):
        return [SimpleNamespace(id=2, name="Demanda")]

    def users(self):
        return []

    def issues_page(self, **kwargs):
        issue = Issue.model_validate(
            {
                "id": 17008,
                "subject": "Demanda real",
                "project": {"id": 1197, "name": "Piloto"},
                "tracker": {"id": 2, "name": "Demanda"},
                "status": {"id": 1, "name": "Nova"},
                "priority": {"id": 3, "name": "Alta"},
                "updated_on": "2026-09-20T10:00:00Z",
            }
        )
        return IssuePage(
            issues=[issue] if kwargs.get("limit") != 1 and kwargs.get("offset", 0) == 0 else [],
            total_count=1,
            limit=kwargs["limit"],
            offset=kwargs["offset"],
        )


def test_dashboard_and_portfolio_render_real_scope_filters_and_insufficient_states(monkeypatch):
    monkeypatch.setattr(main, "_services", lambda: (Reader(), None, "http://redmine"))
    monkeypatch.setattr(
        main,
        "_current_user",
        lambda _request: main.CurrentUser(
            "Governança",
            main.DemoRole.GOVERNANCA,
            demo=True,
        ),
    )
    client = TestClient(main.app)

    dashboard = client.get("/?project_id=1197&period=90")
    portfolio = client.get("/portfolio?project_id=1197")

    assert dashboard.status_code == 200
    assert "Saúde do portfólio PDS" in dashboard.text
    assert "dados insuficientes" in dashboard.text
    assert 'option value="1197" selected' in dashboard.text
    assert "Golden Path" not in dashboard.text
    assert portfolio.status_code == 200
    assert "Piloto" in portfolio.text
    assert 'href="/projects/piloto"' in portfolio.text
