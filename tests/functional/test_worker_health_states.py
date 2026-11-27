import sqlite3
from datetime import UTC, datetime
from types import SimpleNamespace

from fastapi.testclient import TestClient

from app.infrastructure.configuration import Settings
from app.modules.monitoring.policy import Policy
from app.modules.monitoring.store import MonitorStore
from app.web import main


def test_worker_health_is_readonly_and_distinguishes_operational_states(tmp_path, monkeypatch):
    path = tmp_path / "notifications.sqlite3"
    settings = Settings(notification_store_path=path, monitor_project_ids="42")
    monkeypatch.setattr(main, "ConfigManager", lambda: SimpleNamespace(load=lambda: settings))
    client = TestClient(main.app)
    response = client.get("/health/worker")
    assert response.status_code == 503 and response.json()["worker"] == "not_initialized"
    assert not path.exists()
    store = MonitorStore(path)
    assert client.get("/health/worker").json()["worker"] == "disabled"
    now = int(datetime.now(UTC).timestamp())
    store.save_policy(Policy(enabled=True), 0, 5, now)
    assert client.get("/health/worker").json()["worker"] == "stale"
    store.heartbeat(now)
    response = client.get("/health/worker")
    assert response.status_code == 200 and response.json() == {"worker": "up"}
    with store._central._connect() as db:
        db.execute(
            "INSERT INTO monitor_outbox(key,status,due,updated) VALUES "
            "('synthetic','queued',?,?)",
            (now - settings.monitor_backlog_seconds - 1, now),
        )
    response = client.get("/health/worker")
    assert response.status_code == 503 and response.json()["worker"] == "backlog"
    settings.monitor_project_ids = ""
    assert client.get("/health/worker").json()["worker"] == "not_configured"
    settings.monitor_project_ids = "42"
    with sqlite3.connect(path) as db:
        db.execute("DROP TABLE monitor_policy")
    response = client.get("/health/worker")
    assert response.status_code == 503 and response.json()["worker"] == "unavailable"
    assert str(path) not in response.text


def test_liveness_survives_invalid_configuration(monkeypatch):
    def invalid():
        raise ValueError("synthetic-secret")

    monkeypatch.setattr(main, "ConfigManager", lambda: SimpleNamespace(load=invalid))
    client = TestClient(main.app)
    assert client.get("/health/live").json() == {"application": "up"}
    response = client.get("/health/ready")
    assert response.status_code == 503 and "synthetic-secret" not in response.text
