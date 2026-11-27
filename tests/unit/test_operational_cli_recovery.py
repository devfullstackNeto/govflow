import json
import signal
import sqlite3
from types import SimpleNamespace

import pytest
from typer.testing import CliRunner

from app.cli import app
from app.infrastructure.configuration import ConfigManager
from app.infrastructure.local_recovery import local_database_ready, verify_local_backup
from app.modules.monitoring.store import MonitorStore
from app.modules.monitoring.worker import Monitor
from app.web.services.operation_ledger import OperationLedger


def test_recovery_cli_preserves_claims_and_rejects_overwrite(tmp_path, monkeypatch):
    settings = ConfigManager().load()
    MonitorStore(settings.notification_store_path)
    operations = OperationLedger(settings.operation_store_path)
    assert operations.claim_issue(88)
    operations.reserve("synthetic")
    backup, restored = tmp_path / "backup", tmp_path / "restored"
    runner = CliRunner()
    assert runner.invoke(app, ["backup-local", str(backup)]).exit_code != 0
    result = runner.invoke(app, ["backup-local", str(backup), "--writers-stopped"])
    assert result.exit_code == 0, result.output
    assert runner.invoke(app, ["restore-local", str(backup), str(restored)]).exit_code == 0
    recovered = OperationLedger(restored / "operations.sqlite3")
    assert not recovered.claim_issue(88)
    assert recovered.reserve("synthetic") == (False, None)
    assert runner.invoke(app, ["restore-local", str(backup), str(restored)]).exit_code != 0
    assert local_database_ready(restored / "operations.sqlite3", "operations")
    assert not local_database_ready(restored / "operations.sqlite3", "missing")
    assert not local_database_ready(tmp_path / "missing.sqlite3", "operations")
    manifest = backup / "manifest.json"
    value = json.loads(manifest.read_text(encoding="utf8"))
    value["files"]["../outside"] = "bad"
    manifest.write_text(json.dumps(value), encoding="utf8")
    invalid = runner.invoke(app, ["restore-local", str(backup), str(tmp_path / "denied")])
    assert invalid.exit_code != 0
    with pytest.raises(ValueError, match="Manifesto"):
        verify_local_backup(backup)
    assert not (tmp_path / "denied").exists()


@pytest.mark.parametrize("once", [False, True])
def test_worker_cli_stops_on_persistence_failure_and_restores_signals(monkeypatch, once):
    calls = []

    def tick(_stopping):
        calls.append(1)
        raise sqlite3.OperationalError("sensitive-storage-path")

    monkeypatch.setattr(Monitor, "configured", lambda _settings: SimpleNamespace(tick=tick))
    previous = {item: signal.getsignal(item) for item in (signal.SIGINT, signal.SIGTERM)}
    args = ["monitor", "--poll-seconds", "1"] + (["--once"] if once else [])
    result = CliRunner().invoke(app, args)
    assert result.exit_code == 1
    assert len(calls) == (1 if once else 3)
    assert "sensitive-storage-path" not in result.output
    assert {item: signal.getsignal(item) for item in previous} == previous


def test_worker_cli_exits_after_controlled_stop(monkeypatch):
    def tick(stopping):
        stopping.set()

    monkeypatch.setattr(Monitor, "configured", lambda _settings: SimpleNamespace(tick=tick))
    assert CliRunner().invoke(app, ["monitor"]).exit_code == 0


def test_worker_cli_refuses_invalid_configuration(monkeypatch):
    def invalid(_settings):
        raise ValueError("sensitive-key")

    monkeypatch.setattr(Monitor, "configured", invalid)
    result = CliRunner().invoke(app, ["monitor", "--once"])
    assert result.exit_code == 1
    assert "sensitive-key" not in result.output
