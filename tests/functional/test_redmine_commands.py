from types import SimpleNamespace

from fastapi.testclient import TestClient

from app.modules.redmine.application.models import Issue
from app.web import main


class Reader:
    def issue(self, issue_id: int) -> Issue:
        return Issue(
            id=issue_id,
            subject="Estado confirmado",
            project={"name": "PDS"},
            status={"name": "Nova"},
        )


class Writer:
    def __init__(self) -> None:
        self.calls: list[tuple[int, dict[str, object]]] = []

    def update(self, issue_id: int, changes: dict[str, object]) -> None:
        self.calls.append((issue_id, changes))


def _configure(monkeypatch) -> Writer:
    writer = Writer()
    monkeypatch.setattr(main, "_services", lambda: (Reader(), None, "https://redmine.example"))
    monkeypatch.setattr(
        main,
        "ConfigManager",
        lambda: SimpleNamespace(
            load=lambda: SimpleNamespace(
                redmine_url="https://redmine.example",
                redmine_api_key="key",
                demo_mode=False,
                presentation_mode=False,
            )
        ),
    )
    monkeypatch.setattr(main, "IssueWriter", lambda *_args: writer)
    return writer


def test_command_endpoint_returns_403_before_any_write_for_forbidden_role(monkeypatch) -> None:
    writer = _configure(monkeypatch)
    client = TestClient(main.app)
    client.cookies.set("govflow_demo_role", "Demandante")

    response = client.post("/demands/18/commands", data={"action": "technical_validate"})

    assert response.status_code == 403
    assert writer.calls == []


def test_comment_command_writes_then_returns_the_reread_issue(monkeypatch) -> None:
    writer = _configure(monkeypatch)

    response = TestClient(main.app).post(
        "/demands/18/commands",
        data={"action": "comment", "notes": "Evidência analisada."},
    )

    assert response.status_code == 200
    assert response.json()["issue"]["subject"] == "Estado confirmado"
    assert writer.calls == [(18, {"notes": "Evidência analisada."})]
