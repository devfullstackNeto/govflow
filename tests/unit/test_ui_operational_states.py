import subprocess
from types import SimpleNamespace

import pytest
from fastapi import Request
from fastapi.testclient import TestClient

from app.modules.redmine.admin.detector import AdminDoctor, ContainerDetector
from app.web import main
from app.web.services.management_dashboard_service import DashboardFilters


@pytest.mark.parametrize("failure", [
    subprocess.CalledProcessError(1, ["docker"], stderr="secret"),
    subprocess.TimeoutExpired(["docker"], 10),
    ValueError("secret"),
])
def test_admin_diagnostic_sanitizes_missing_infrastructure(monkeypatch, failure):
    def unavailable(_self):
        raise failure

    monkeypatch.setattr(ContainerDetector, "detect", unavailable)
    result = AdminDoctor().run()
    assert not result.running
    assert "secret" not in result.detail


def test_request_services_and_configuration_are_reused_only_within_request(monkeypatch):
    calls = []
    settings = object()
    monkeypatch.setattr(main, "_services", lambda: calls.append(1) or ("reader", None, None))
    request = Request({"type": "http", "headers": []})
    request.state.settings = settings
    assert main._request_settings(request) is settings
    assert main._request_services(request) == main._request_services(request)
    assert len(calls) == 1
    next_request = Request({"type": "http", "headers": []})
    main._request_services(next_request)
    assert len(calls) == 2


def test_project_team_tab_does_not_recalculate_portfolio(monkeypatch, demo_portal):
    detail = SimpleNamespace(
        project=SimpleNamespace(id=42, name="Projeto", description="", identifier="p42"),
        warnings=(), memberships=(), versions=(), categories=(), subprojects=(), issues=(),
    )
    monkeypatch.setattr(main, "_read_services", lambda _: (object(), None, None))
    monkeypatch.setattr(main.ProjectCenterService, "detail", lambda *_: detail)

    def forbidden(*_args):
        pytest.fail("A aba de equipe não consome indicadores.")

    monkeypatch.setattr(main, "_management", forbidden)
    response = TestClient(main.app).get("/projects/p42?tab=team")
    assert response.status_code == 200 and "Projeto" in response.text


def test_management_uses_current_request_configuration(monkeypatch, demo_portal):
    seen = []
    request = Request({"type": "http", "headers": []})
    request.state.settings = SimpleNamespace(demo_mode=True)
    monkeypatch.setattr(
        main.ManagementDashboardService, "build",
        lambda *_args, **kwargs: seen.append(kwargs["settings"]) or "ok",
    )
    assert main._management(request, None, DashboardFilters()) == "ok"
    assert seen == [request.state.settings]
