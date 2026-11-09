from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from app.web import main
from app.web.services.demand_draft_service import DemandDraftService


@pytest.mark.usefixtures("demo_portal")
def test_wizard_uses_full_width_contextual_help_and_oriented_fields() -> None:
    response = TestClient(main.app).get("/demands/new")

    assert response.status_code == 200
    assert 'id="wizard-help-dialog"' in response.text
    assert 'data-wizard-help-open' in response.text
    assert 'id="page-help-drawer"' not in response.text
    assert "Jornada V6" not in response.text
    assert 'id="wizard-example-dialog"' in response.text
    assert 'id="wizard-leave-dialog"' in response.text
    assert "Data desejada para atendimento" in response.text
    assert "não constitui prazo ou SLA" in response.text
    assert "Organização" in response.text
    assert "Contexto" in response.text
    assert 'minlength="40"' in response.text
    assert 'data-start' in response.text


def test_wizard_script_protects_data_and_navigation() -> None:
    script = (
        Path(main.BASE_DIR) / "static" / "js" / "demand_wizard.js"
    ).read_text(encoding="utf-8")

    assert "sessionStorage.setItem(AUTOSAVE_KEY" in script
    assert 'localStorage.setItem(DRAFT_KEY' in script
    assert 'fetch("/api/demand-drafts"' in script
    assert 'window.addEventListener("beforeunload"' in script
    assert "if (currentStep >= lastStep" in script
    assert "if (currentStep <= 0)" in script
    assert 'item.classList.toggle("pending"' in script
    assert 'item.setAttribute("aria-current", "step")' in script
    assert "wizard-leave-dialog" in script
    assert "textContent" in script
    assert 'form.dataset.projectCompatible === "false"' in script
    assert 'dirty = false;\n    sessionStorage.removeItem(AUTOSAVE_KEY)' not in script


def test_draft_api_saves_without_accessing_redmine(monkeypatch, tmp_path) -> None:
    service = DemandDraftService(tmp_path / "drafts.json")
    monkeypatch.setattr(main, "DemandDraftService", lambda: service)
    monkeypatch.setattr(
        main,
        "ConfigManager",
        lambda: SimpleNamespace(load=lambda: SimpleNamespace(demo_mode=True)),
    )

    response = TestClient(main.app).post(
        "/api/demand-drafts",
        json={
            "values": {"title": "Demanda ainda não registrada"},
            "currentStep": 2,
        },
    )

    assert response.status_code == 200
    assert response.json()["ok"] is True
    assert len(service.list_for("Usuário de demonstração")) == 1
