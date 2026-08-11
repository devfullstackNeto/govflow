from types import SimpleNamespace

from fastapi.testclient import TestClient

from app.web import main


class Reader:
    def demand_options(self):
        projects = [SimpleNamespace(id=1, name="PDS")]
        priorities = [SimpleNamespace(id=2, name="Normal", is_default=True)]
        return projects, priorities, []

    def trackers(self):
        return [SimpleNamespace(id=3, name="Demanda")]

    def users(self):
        return [SimpleNamespace(id=4, firstname="Ana", login="ana")]


def test_wizard_renders_read_only_catalogues(monkeypatch) -> None:
    monkeypatch.setattr(main, "_services", lambda: (Reader(), object(), "http://redmine"))
    response = TestClient(main.app).get("/demands/new")

    assert response.status_code == 200
    assert "1. Origem" in response.text
    assert "PDS" in response.text
    assert "Demanda" in response.text
    assert "Normal" in response.text
    assert "Ana" in response.text
    assert 'value="3" selected' in response.text
    assert "/static/js/demand_wizard.js" in response.text


def test_wizard_warns_when_demand_tracker_is_unavailable(monkeypatch) -> None:
    class ReaderWithoutDemand(Reader):
        def trackers(self):
            return [SimpleNamespace(id=3, name="Tarefa")]

    monkeypatch.setattr(
        main,
        "_services",
        lambda: (ReaderWithoutDemand(), object(), "http://redmine"),
    )
    response = TestClient(main.app).get("/demands/new")

    assert "Tracker Demanda indisponível" in response.text
