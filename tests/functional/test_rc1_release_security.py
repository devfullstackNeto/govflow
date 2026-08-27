from types import SimpleNamespace

from fastapi.testclient import TestClient

from app.web import main


def _settings(*, demo_mode: bool) -> SimpleNamespace:
    return SimpleNamespace(
        demo_mode=demo_mode,
        presentation_mode=False,
        engineering_provider="demo",
    )


def test_role_simulator_and_administration_are_closed_outside_demo(monkeypatch) -> None:
    monkeypatch.setattr(
        main,
        "ConfigManager",
        lambda: SimpleNamespace(load=lambda: _settings(demo_mode=False)),
    )
    client = TestClient(main.app)

    role_response = client.post(
        "/demo/role",
        data={"role": "Administrador", "next_url": "/admin/infrastructure"},
    )
    admin_response = client.get("/admin/infrastructure")

    assert role_response.status_code == 403
    assert admin_response.status_code == 403


def test_role_simulator_rejects_network_path_redirect(monkeypatch) -> None:
    monkeypatch.setattr(
        main,
        "ConfigManager",
        lambda: SimpleNamespace(load=lambda: _settings(demo_mode=True)),
    )
    response = TestClient(main.app).post(
        "/demo/role",
        data={"role": "Demandante", "next_url": "//example.invalid"},
        follow_redirects=False,
    )

    assert response.status_code == 303
    assert response.headers["location"] == "/"
    assert "HttpOnly" in response.headers["set-cookie"]
    assert "SameSite=lax" in response.headers["set-cookie"]


def test_operational_security_headers_and_correlation_are_present() -> None:
    response = TestClient(main.app).get("/glossary")

    assert response.headers["X-Correlation-ID"]
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.headers["X-Frame-Options"] == "DENY"
    assert response.headers["Referrer-Policy"] == "same-origin"
