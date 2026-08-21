from pathlib import Path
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
    assert "Origem" in response.text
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

    assert "tipo de registro Demanda está indisponível" in response.text


def test_wizard_exposes_accessible_navigation_and_review_structure(monkeypatch) -> None:
    monkeypatch.setattr(main, "_services", lambda: (Reader(), object(), "http://redmine"))
    response = TestClient(main.app).get("/demands/new")

    assert response.status_code == 200
    assert response.text.count("data-stepper-item") == 6
    assert 'aria-current="step"' in response.text
    assert 'id="wizard-step-status"' in response.text
    assert "Etapa 1 de 6" in response.text
    assert 'id="wizard-progress"' in response.text
    assert "data-previous" in response.text
    assert "data-next" in response.text
    assert 'type="submit" data-submit' in response.text
    assert 'id="wizard-summary"' in response.text
    assert response.text.count("data-count-output") == 4
    assert "Valor e impacto" in response.text
    assert "Contexto técnico" in response.text
    assert "Evidências" in response.text


def test_wizard_script_has_step_bounds_and_friendly_review_labels() -> None:
    script_path = Path(main.BASE_DIR) / "static" / "js" / "demand_wizard.js"
    script = script_path.read_text(encoding="utf-8")

    assert "if (currentStep >= lastStep" in script
    assert "if (currentStep <= 0)" in script
    assert 'item.classList.toggle("active", isCurrent)' in script
    assert 'item.classList.toggle("completed", index < currentStep)' in script
    assert 'item.setAttribute("aria-current", "step")' in script
    assert "Etapa ${stepNumber} de ${steps.length}" in script
    assert 'label: "Área Solicitante"' in script
    assert 'label: "Projeto", select: true' in script
    assert 'label: "Prioridade", select: true' in script
    assert "fieldValue(name)" in script
    assert "textContent" in script


def test_wizard_supports_dynamic_project_options_without_page_reload() -> None:
    script_path = Path(main.BASE_DIR) / "static" / "js" / "demand_wizard.js"
    template_path = Path(main.BASE_DIR) / "templates" / "demand_form.html"
    script = script_path.read_text(encoding="utf-8")
    template = template_path.read_text(encoding="utf-8")

    assert 'id="project-id"' in template
    assert "/api/projects/${encodeURIComponent(projectId)}/demand-options" in script
    assert "validIds.has(selectedValue)" in script
    assert 'project.addEventListener("change", loadProjectOptions)' in script
    assert "project-options-loading" in script
