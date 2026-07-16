from fastapi.testclient import TestClient

from app.modules.redmine.application.models import IssuePriority, Project
from app.web import main


class FakeReader:
    def demand_options(self):
        projects = [Project(id=1, name="PDS", identifier="pds")]
        priorities = [IssuePriority(id=1, name="Normal")]
        return projects, priorities, []


class FakeWriter:
    def execute(self, demand):
        from app.modules.redmine.application.models import CreatedIssue

        return CreatedIssue(id=9, subject=demand.title)


def test_web_form_creates_and_displays_issue(monkeypatch) -> None:
    monkeypatch.setattr(main, "_services", lambda: (FakeReader(), FakeWriter(), "http://redmine"))
    client = TestClient(main.app)

    response = client.post(
        "/demands",
        data={
            "project_id": "1",
            "requester_area": "TI",
            "title": "Demanda web",
            "description": "Descrição válida",
            "requester": "Ana",
        },
    )

    assert response.status_code == 200
    assert "Issue #9 criada" in response.text
