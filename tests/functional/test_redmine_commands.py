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
                demo_mode=True,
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

    response = client.post(
        "/demands/18/commands",
        data={"action": "technical_validate"},
        headers={"Origin": "http://testserver"},
    )

    assert response.status_code == 403
    assert response.headers["content-type"].startswith("application/json")
    assert response.json() == {
        "ok": False,
        "error": "forbidden",
        "message": "Demandante não possui permissão para technical_validate.",
        "details": [],
    }
    assert writer.calls == []


def test_comment_command_writes_then_returns_the_reread_issue(monkeypatch) -> None:
    writer = _configure(monkeypatch)

    response = TestClient(main.app).post(
        "/demands/18/commands",
        data={"action": "comment", "notes": "Evidência analisada."},
    )

    assert response.status_code == 200
    assert response.json()["ok"] is True
    assert response.json()["issue_id"] == 18
    assert response.json()["status"] == "Nova"
    assert response.json()["issue"]["subject"] == "Estado confirmado"
    assert writer.calls == [(18, {"notes": "Evidência analisada."})]


def test_invalid_command_returns_json_instead_of_an_html_error_page(monkeypatch) -> None:
    _configure(monkeypatch)

    response = TestClient(main.app).post(
        "/demands/18/commands",
        data={"action": "unknown"},
    )

    assert response.status_code == 422
    assert response.headers["content-type"].startswith("application/json")
    assert response.json()["ok"] is False
    assert response.json()["error"] == "invalid_command"
    assert "<!doctype" not in response.text.lower()


def test_stale_browser_command_is_rejected_before_writing(monkeypatch) -> None:
    writer = _configure(monkeypatch)

    response = TestClient(main.app).post(
        "/demands/18/commands",
        data={"action": "comment", "notes": "Não gravar", "expected_updated_on": "antigo"},
        headers={"Origin": "http://testserver", "Sec-Fetch-Site": "same-origin"},
    )

    assert response.status_code == 409
    assert "Atualize a página" in response.json()["message"]
    assert writer.calls == []


def test_action_script_handles_non_json_response_without_exposing_raw_html() -> None:
    response = TestClient(main.app).get("/static/js/demand_actions.js")

    assert response.status_code == 200
    assert 'response.headers.get("content-type")' in response.text
    assert "return await response.json()" in response.text
    assert "if (!contentType.includes" in response.text
    assert "Consulte o histórico oficial antes de reenviar" in response.text
    assert 'fetch(form.getAttribute("action")' in response.text
    assert "showRequiredSummary" in response.text
    assert "campo(s) obrigatório(s)" in response.text
    assert "form.noValidate = true" in response.text
    assert "Unexpected token" not in response.text
