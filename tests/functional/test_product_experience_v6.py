from types import SimpleNamespace

from fastapi.testclient import TestClient

from app.web import main

app = main.app


def _client_for(role: str, monkeypatch) -> TestClient:
    settings = SimpleNamespace(demo_mode=True, presentation_mode=False)
    monkeypatch.setattr(main, "ConfigManager", lambda: SimpleNamespace(load=lambda: settings))
    client = TestClient(app)
    response = client.post(
        "/demo/role",
        data={"role": role, "next_url": "/my-work"},
        follow_redirects=False,
    )
    assert response.status_code == 303
    return client


def test_demandante_navigation_is_focused_on_work(monkeypatch) -> None:
    response = _client_for("Demandante", monkeypatch).get("/my-work")

    assert response.status_code == 200
    assert "Meu Trabalho" in response.text
    assert 'href="/demands/new"' in response.text
    assert "Administração" not in response.text
    assert 'href="/engineering"' not in response.text


def test_governance_and_admin_navigation_follow_role(monkeypatch) -> None:
    governance = _client_for("Governança / CPQSI", monkeypatch).get("/my-work")
    admin = _client_for("Administrador", monkeypatch).get("/my-work")

    assert 'href="/governance/gates"' in governance.text
    assert 'href="/admin/infrastructure"' not in governance.text
    assert 'href="/admin/infrastructure"' in admin.text


def test_v6_shell_exposes_search_profile_and_demo_disclaimer(monkeypatch) -> None:
    settings = SimpleNamespace(demo_mode=True, presentation_mode=False)
    monkeypatch.setattr(main, "ConfigManager", lambda: SimpleNamespace(load=lambda: settings))
    response = _client_for("Validador Técnico", monkeypatch).get("/my-work")

    assert "/static/css/design-system-v6.css" in response.text
    assert 'role="search"' in response.text
    assert "Visualizar como" in response.text
    assert "Modo demonstração" in response.text
    assert "Validação técnica" in response.text
