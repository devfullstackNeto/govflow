"""Local tests use explicit portal profiles, temporary state and fake transports."""

import os
from functools import lru_cache

import httpx
import pytest

from app.infrastructure.configuration.settings import Settings, get_settings
from app.web import main
from app.web.services.demand_draft_service import DemandDraftService
from app.web.services.notification_service import NotificationService
from app.web.services.operation_ledger import OperationLedger


@pytest.fixture(autouse=True)
def isolate_local_tests(request, monkeypatch, tmp_path):
    if request.node.get_closest_marker("redmine_integration"):
        yield
        return

    for name in tuple(os.environ):
        if name.startswith("GOVFLOW_") and name != "GOVFLOW_DEMO_MODE":
            monkeypatch.delenv(name)
    monkeypatch.setitem(Settings.model_config, "env_file", None)
    monkeypatch.setenv("GOVFLOW_CONFIG_FILE", str(tmp_path / "config.yaml"))
    monkeypatch.setenv(
        "GOVFLOW_NOTIFICATION_STORE_PATH", str(tmp_path / "notifications.sqlite3")
    )
    monkeypatch.setattr(main, "DemandDraftService", lambda: DemandDraftService(
        tmp_path / "drafts.json"
    ))
    monkeypatch.setattr(main, "OperationLedger", lambda: OperationLedger(
        tmp_path / "operations.sqlite3"
    ))

    @lru_cache(maxsize=8)
    def notifications(path):
        if not path.is_absolute():
            path = tmp_path / "notifications.sqlite3"
        return NotificationService(path)

    def reject_network(*_args, **_kwargs):
        pytest.fail("Local tests must use a fake transport instead of a network connection")

    monkeypatch.setattr(main, "_notification_service", notifications)
    monkeypatch.setattr(NotificationService, "_last_scan", {})
    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", reject_network)
    monkeypatch.setattr(httpx.AsyncHTTPTransport, "handle_async_request", reject_network)
    monkeypatch.setattr("smtplib.SMTP.connect", reject_network)
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


@pytest.fixture
def demo_portal(monkeypatch):
    monkeypatch.setenv("GOVFLOW_DEMO_MODE", "true")
