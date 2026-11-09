import pytest
from fastapi.testclient import TestClient

from app.web.main import app

client = TestClient(app)


@pytest.mark.usefixtures("demo_portal")
def test_contextual_help_is_reusable_on_primary_pages():
    for path in ("/", "/demands", "/projects/sema", "/governance", "/engineering"):
        response = client.get(path)
        assert "Ajuda desta página" in response.text
        assert 'id="page-help-drawer"' in response.text

    wizard = client.get("/demands/new")
    assert "Ajuda desta página" not in wizard.text
    assert "Ajuda desta etapa" in wizard.text


@pytest.mark.usefixtures("demo_portal")
def test_glossary_contains_required_institutional_terms():
    response = client.get("/glossary")
    assert response.status_code == 200
    for term in (
        "Demanda",
        "Gate",
        "Validação Técnica",
        "Requisito não funcional",
        "Enterprise Architect",
    ):
        assert term in response.text


@pytest.mark.usefixtures("demo_portal")
def test_unknown_route_uses_friendly_error_page():
    response = client.get("/pagina-inexistente")
    assert response.status_code == 404
    assert "Página não encontrada" in response.text
    assert '"detail"' not in response.text


@pytest.mark.usefixtures("demo_portal")
def test_wizard_explains_quality_without_arbitrary_score():
    response = client.get("/demands/new")
    assert "Qualidade do preenchimento" in response.text
    assert "não representam aprovação" in response.text
    assert "Problema" in response.text
    assert "Resultado esperado" in response.text
