from types import SimpleNamespace

from fastapi.testclient import TestClient

from app.web import main


def _client_for(role: str, monkeypatch) -> TestClient:
    settings = SimpleNamespace(demo_mode=True, presentation_mode=False)
    monkeypatch.setattr(main, "ConfigManager", lambda: SimpleNamespace(load=lambda: settings))
    client = TestClient(main.app)
    response = client.post(
        "/demo/role",
        data={"role": role, "next_url": "/governance/profiles"},
        follow_redirects=False,
    )
    assert response.status_code == 303
    return client


def test_profiles_page_exposes_derived_matrix_and_filters(monkeypatch) -> None:
    response = _client_for("Analista CSTI", monkeypatch).get(
        "/governance/profiles?role=Analista+CSTI&gate=G1"
    )

    assert response.status_code == 200
    assert "Perfis e Responsabilidades" in response.text
    assert "Minhas permissões" in response.text
    assert "Analista CSTI" in response.text
    assert "Solicitar complementação" in response.text
    assert "Não executa homologação funcional" in response.text
    assert "Esta página não concede permissões" in response.text
    assert 'value="Analista CSTI" selected' in response.text
    assert ">G1<" in response.text


def test_demo_role_switch_changes_my_permissions(monkeypatch) -> None:
    requester = _client_for("Demandante", monkeypatch).get("/governance/profiles")
    validator = _client_for("Validador Técnico", monkeypatch).get("/governance/profiles")

    requester_block = requester.text.split('id="my-permissions"', 1)[1].split("</section>", 1)[0]
    validator_block = validator.text.split('id="my-permissions"', 1)[1].split(
        "</section>", 1
    )[0]
    assert "Demandante" in requester_block
    assert "Responder complementação" in requester_block
    assert "Validador Técnico" in validator_block
    assert "Aprovar validação" in validator_block


def test_user_menu_links_to_my_permissions(monkeypatch) -> None:
    response = _client_for("Demandante", monkeypatch).get("/demands")

    assert 'href="/governance/profiles#my-permissions"' in response.text
    assert "Ver minhas permissões" in response.text


def test_profiles_reference_is_available_to_all_operational_demo_roles(monkeypatch) -> None:
    for role in (
        "Demandante",
        "Gestor do Negócio",
        "Analista CSTI",
        "Executor / Fábrica",
    ):
        client = _client_for(role, monkeypatch)
        response = client.get("/governance/profiles")
        demands = client.get("/demands")

        assert response.status_code == 200
        assert "Perfis e Responsabilidades" in response.text
        assert role in response.text.split('id="my-permissions"', 1)[1].split(
            "</section>", 1
        )[0]
        assert 'href="/governance/profiles"' in demands.text
        assert 'href="/governance/profiles#my-permissions"' in demands.text
