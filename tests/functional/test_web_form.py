from fastapi.testclient import TestClient

from app.modules.redmine.application.models import IssuePriority, Project, Tracker
from app.web import main


class FakeReader:
    def demand_options(self):
        projects = [Project(id=1, name="PDS", identifier="pds")]
        priorities = [IssuePriority(id=1, name="Normal")]
        return projects, priorities, []

    def trackers(self):
        return [Tracker(id=2, name="Demanda")]

    def users(self):
        return []

    def custom_fields(self):
        return []


class FakeWriter:
    demand = None

    def execute(self, demand):
        from app.modules.redmine.application.models import CreatedIssue

        self.demand = demand
        return CreatedIssue(id=9, subject=demand.title)


def test_web_form_creates_and_displays_issue(monkeypatch) -> None:
    writer = FakeWriter()
    monkeypatch.setattr(
        main,
        "_services",
        lambda: (FakeReader(), writer, "http://redmine"),
    )
    client = TestClient(main.app)

    response = client.post(
        "/demands",
        data={
            "project_id": "1",
            "requester_area": "TI",
            "title": "Demanda web",
            "description": "Descrição válida",
            "requester": "Ana",
            "perceived_impact": "Alto",
        },
    )

    assert response.status_code == 200
    assert "criada e registrada com sucesso no Redmine" in response.text
    assert "Demanda #9" in response.text
    assert "PDS" in response.text
    assert "Demanda" in response.text
    assert "Normal" in response.text
    assert "## Necessidade" in response.text
    assert "http://redmine/issues/9" in response.text
    assert "Registrar nova demanda" in response.text
    assert "Ver Dashboard" in response.text
    assert "Ver Demandas" in response.text
    assert "Acompanhar no GovFlow" in response.text
    assert 'href="/demands/9"' in response.text
    assert "Abrir no Redmine" in response.text
    assert writer.demand is not None
    assert "Impacto percebido: Alto" in writer.demand.description
