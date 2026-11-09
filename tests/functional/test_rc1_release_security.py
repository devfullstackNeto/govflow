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


def test_cookie_backed_post_rejects_foreign_or_missing_origin(monkeypatch) -> None:
    monkeypatch.setattr(
        main,
        "ConfigManager",
        lambda: SimpleNamespace(load=lambda: _settings(demo_mode=True)),
    )
    client = TestClient(main.app)
    client.cookies.set("govflow_demo_role", "Demandante")

    for headers in ({"Origin": "https://outside.example"}, {}):
        response = client.post(
            "/demo/role",
            data={"role": "Administrador"},
            headers=headers,
            follow_redirects=False,
        )
        assert response.status_code == 403
    allowed = client.post(
        "/demo/role",
        data={"role": "Administrador"},
        headers={"Origin": "http://testserver"},
        follow_redirects=False,
    )
    assert allowed.status_code == 303


def test_cross_site_fetch_metadata_is_rejected_without_cookie(monkeypatch) -> None:
    monkeypatch.setattr(
        main,
        "ConfigManager",
        lambda: SimpleNamespace(load=lambda: _settings(demo_mode=True)),
    )
    response = TestClient(main.app).post(
        "/demo/role",
        data={"role": "Administrador"},
        headers={"Sec-Fetch-Site": "cross-site"},
    )
    assert response.status_code == 403


def test_real_mode_without_identity_fails_closed(monkeypatch) -> None:
    monkeypatch.setattr(
        main,
        "ConfigManager",
        lambda: SimpleNamespace(load=lambda: _settings(demo_mode=False)),
    )
    client = TestClient(main.app)

    assert client.get("/demands/17013").status_code == 403
    assert client.post("/demands", headers={"Origin": "http://testserver"}).status_code == 403
    assert client.get("/health/live").status_code == 200


def test_demo_cookie_is_secure_over_https(monkeypatch) -> None:
    monkeypatch.setattr(
        main,
        "ConfigManager",
        lambda: SimpleNamespace(load=lambda: _settings(demo_mode=True)),
    )
    response = TestClient(main.app, base_url="https://testserver").post(
        "/demo/role", data={"role": "Demandante"}, follow_redirects=False
    )

    assert response.status_code == 303
    assert "Secure" in response.headers["set-cookie"]
    assert "HttpOnly" in response.headers["set-cookie"]
    assert "SameSite=lax" in response.headers["set-cookie"]
