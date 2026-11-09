from types import SimpleNamespace

import httpx
import pytest
from fastapi.testclient import TestClient

from app.web import main


def _settings():
    return SimpleNamespace(redmine_url="http://redmine.test", redmine_api_key="secret")


def test_liveness_does_not_require_redmine() -> None:
    response = TestClient(main.app).get("/health/live")
    assert response.status_code == 200
    assert response.json() == {"application": "up"}


def test_readiness_reports_redmine_without_disclosing_credentials(monkeypatch) -> None:
    monkeypatch.setattr(main, "ConfigManager", lambda: SimpleNamespace(load=_settings))
    monkeypatch.setattr(
        main.httpx,
        "get",
        lambda *_args, **_kwargs: httpx.Response(
            200, json={"issues": []}, request=httpx.Request("GET", "http://redmine.test/issues.json")
        ),
    )
    ready = TestClient(main.app).get("/health/ready")
    assert ready.status_code == 200
    assert ready.json() == {"application": "up", "redmine": "up", "ready": True}
    assert "secret" not in ready.text


def test_readiness_survives_timeout_and_invalid_payload(monkeypatch) -> None:
    monkeypatch.setattr(main, "ConfigManager", lambda: SimpleNamespace(load=_settings))
    client = TestClient(main.app)
    for result in (
        httpx.ConnectTimeout("timeout"),
        httpx.Response(200, text="invalid", request=httpx.Request("GET", "http://redmine.test")),
    ):
        def redmine_get(*_args, **_kwargs):
            if isinstance(result, Exception):
                raise result
            return result

        monkeypatch.setattr(main.httpx, "get", redmine_get)
        response = client.get("/health/ready")
        assert response.status_code == 503
        assert response.json() == {"application": "up", "redmine": "down", "ready": False}


@pytest.mark.parametrize("status", [401, 403, 404, 500])
def test_redmine_http_errors_render_safe_retry_page(monkeypatch, status: int) -> None:
    settings = SimpleNamespace(demo_mode=True)
    monkeypatch.setattr(main, "ConfigManager", lambda: SimpleNamespace(load=lambda: settings))
    request = httpx.Request("GET", "http://redmine.test/issues.json")
    response = httpx.Response(status, request=request)

    def unavailable():
        raise httpx.HTTPStatusError("Redmine failed", request=request, response=response)

    monkeypatch.setattr(main, "_services", unavailable)
    page = TestClient(main.app).get("/demands")

    assert page.status_code == 503
    assert "Atualize a página para tentar novamente" in page.text
    assert "Traceback" not in page.text
