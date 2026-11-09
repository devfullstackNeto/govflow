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
    assert ">Demandas<" in response.text
    assert "Minhas Demandas" not in response.text
    assert 'href="/demands/new"' in response.text
    assert 'href="/projects"' not in response.text
    assert 'href="/governance/gates"' not in response.text
    assert "Administração" not in response.text
    assert 'href="/engineering"' not in response.text


def test_governance_and_admin_navigation_follow_role(monkeypatch) -> None:
    governance = _client_for("Governança / CPQSI", monkeypatch).get("/my-work")
    admin = _client_for("Administrador", monkeypatch).get("/my-work")

    assert 'href="/governance/gates"' in governance.text
    assert 'href="/admin/infrastructure"' not in governance.text
    assert 'href="/admin/infrastructure"' in admin.text


def test_analyst_and_admin_receive_complete_role_based_navigation(monkeypatch) -> None:
    analyst = _client_for("Analista CSTI", monkeypatch).get("/my-work")
    admin = _client_for("Administrador", monkeypatch).get("/my-work")

    for href in ('href="/projects"', 'href="/governance/gates"', 'href="/engineering"'):
        assert href in analyst.text
        assert href in admin.text
    assert "Homologação" in analyst.text
    assert "Recebimento" in analyst.text
    assert "Administração" not in analyst.text
    assert "Integrações" in admin.text
    assert "Diagnóstico" in admin.text


def test_v6_shell_exposes_search_profile_and_demo_disclaimer(monkeypatch) -> None:
    settings = SimpleNamespace(demo_mode=True, presentation_mode=False)
    monkeypatch.setattr(main, "ConfigManager", lambda: SimpleNamespace(load=lambda: settings))
    response = _client_for("Validador Técnico", monkeypatch).get("/my-work")

    assert "/static/css/design-system-v6.css" in response.text
    assert 'role="search"' in response.text
    assert "Visualizar como" in response.text
    assert "MODO DEMONSTRAÇÃO" in response.text
    assert "Validação técnica" in response.text
    assert 'class="user-menu"' in response.text
    assert 'type="radio" name="role"' in response.text
    assert "Aplicar perfil" in response.text
    assert "Refazer tour" in response.text


def test_role_simulator_lists_all_roles_and_marks_current_role(monkeypatch) -> None:
    response = _client_for("Analista CSTI", monkeypatch).get("/my-work?view=queue")

    expected_roles = (
        "Demandante",
        "Gestor do Negócio",
        "Analista CSTI",
        "Executor / Fábrica",
        "Validador Técnico",
        "Homologador",
        "Fiscal",
        "Governança / CPQSI",
        "Administrador",
    )
    for role in expected_roles:
        assert f'value="{role}"' in response.text
    assert 'value="Analista CSTI" checked' in response.text
    assert 'name="next_url" value="/my-work?view=queue"' in response.text


def test_role_simulator_is_hidden_outside_demo_mode(monkeypatch) -> None:
    settings = SimpleNamespace(demo_mode=False, presentation_mode=False)
    monkeypatch.setattr(main, "ConfigManager", lambda: SimpleNamespace(load=lambda: settings))

    response = TestClient(app).get("/my-work")

    assert response.status_code == 403
    assert "Visualizar como" not in response.text
    assert 'action="/demo/role"' not in response.text
