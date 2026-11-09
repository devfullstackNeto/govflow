from types import SimpleNamespace

import httpx
import pytest
from starlette.requests import Request

from app.modules.redmine.application.models import CreatedIssue
from app.web import main


class Reader:
    def demand_options(self):
        return (
            [SimpleNamespace(id=1, name="PDS")],
            [SimpleNamespace(id=2, name="Normal", is_default=True)],
            [],
        )

    def trackers(self):
        return [SimpleNamespace(id=3, name="Demanda")]

    def users(self):
        return [SimpleNamespace(id=4, firstname="Ana", login="ana")]

    def custom_fields(self):
        return []

    def project_details(self, project_id):
        return SimpleNamespace(
            id=project_id,
            trackers=self.trackers(),
            issue_custom_fields=[],
        )


class Writer:
    def __init__(self) -> None:
        self.called = False
        self.demand = None

    def execute(self, _demand):
        self.called = True
        self.demand = _demand
        return CreatedIssue(id=1)


def _request() -> Request:
    return Request({"type": "http", "method": "POST", "path": "/demands", "headers": []})


def _create(**overrides):
    values = {
        "project_id": 1,
        "requester_area": "TI",
        "title": "Demanda válida",
        "description": "Descrição válida",
        "priority_id": 2,
        "requester": "Ana",
        "sistema": "PDS",
        "objetivo": "Melhorar o serviço",
        "beneficio_esperado": None,
        "tracker_id": 3,
        "assigned_to_id": 4,
        "urgencia": "Normal",
        "due_date": None,
    }
    values.update(overrides)
    return main.create_demand(_request(), **values)


@pytest.mark.usefixtures("demo_portal")
def test_invalid_validation_does_not_call_use_case(monkeypatch) -> None:
    writer = Writer()
    monkeypatch.setattr(main, "_services", lambda: (Reader(), writer, "http://redmine"))

    response = _create(project_id=999)

    assert response.status_code == 200
    assert writer.called is False


@pytest.mark.usefixtures("demo_portal")
def test_valid_validation_calls_use_case(monkeypatch) -> None:
    writer = Writer()
    monkeypatch.setattr(main, "_services", lambda: (Reader(), writer, "http://redmine"))

    response = _create()

    assert response.status_code == 200
    assert writer.called is True


@pytest.mark.usefixtures("demo_portal")
def test_problem_frequency_is_registered_in_structured_description(monkeypatch) -> None:
    writer = Writer()
    monkeypatch.setattr(main, "_services", lambda: (Reader(), writer, "http://redmine"))

    response = _create(problem_frequency="Diária")

    assert response.status_code == 200
    assert "Frequência do problema: Diária" in writer.demand.description


@pytest.mark.usefixtures("demo_portal")
def test_catalogue_failure_does_not_call_use_case(monkeypatch) -> None:
    class UnavailableReader(Reader):
        def demand_options(self):
            raise httpx.ConnectError(
                "Redmine indisponível",
                request=httpx.Request("GET", "http://redmine/projects.json"),
            )

    writer = Writer()
    monkeypatch.setattr(
        main,
        "_services",
        lambda: (UnavailableReader(), writer, "http://redmine"),
    )

    response = _create()

    assert response.status_code == 200
    assert writer.called is False
