from fastapi.testclient import TestClient

from app.infrastructure.configuration.settings import Settings
from app.modules.identity import CurrentUser, DemoRole
from app.web import main
from app.web.services.notification_service import NotificationService
from app.web.services.notification_store import Notification


def _setup(monkeypatch, tmp_path):
    path = tmp_path / "notifications.sqlite3"
    settings = Settings(demo_mode=True, notification_store_path=path)
    monkeypatch.setattr(
        main, "ConfigManager", lambda: type("Config", (), {"load": lambda self: settings})()
    )
    monkeypatch.setattr(main, "_services", lambda: (None, None, None))
    monkeypatch.setattr(
        main, "_current_user", lambda request: CurrentUser("Demo", DemoRole.ANALISTA)
    )
    service = NotificationService(path)
    main._notification_service.cache_clear()
    service.store.add(
        [
            Notification(
                id=None,
                event_key="journal:1",
                recipient_key="demo:Analista CSTI",
                recipient_name="Analista CSTI",
                kind="analysis_pending",
                title="Análise pendente",
                message="Demanda #17100",
                issue_id=17100,
                project_id=1,
                project="PDS",
                occurred_at="2026-10-14T11:00:00Z",
                severity="normal",
                url="/demands/17100",
                suggested_action="Analisar demanda",
                source="Redmine journal #1",
            ),
            Notification(
                id=None,
                event_key="journal:2",
                recipient_key="demo:Analista CSTI",
                recipient_name="Analista CSTI",
                kind="blocked",
                title="Demanda bloqueada",
                message="Demanda #17101",
                issue_id=17101,
                project_id=2,
                project="PDS 2",
                occurred_at="2026-10-13T11:00:00Z",
                severity="high",
                url="/demands/17101",
                suggested_action="Retomar demanda",
                source="Redmine journal #2",
            ),
        ]
    )
    return TestClient(main.app), service


def test_central_filters_counter_read_and_direct_link(monkeypatch, tmp_path):
    client, service = _setup(monkeypatch, tmp_path)
    page = client.get("/notifications")
    assert page.status_code == 200
    assert "2 não lida(s)" in page.text
    assert "/notifications/" in page.text
    filtered = client.get(
        "/notifications",
        params={"view": "all", "kind": "blocked", "project_id": 2, "severity": "high", "period": 7},
    )
    results = filtered.text.split('<section class="notification-results"', 1)[1]
    assert "Demanda #17101" in results
    assert "Demanda #17100" not in results
    items = service.store.list_for("demo:Analista CSTI")
    first = next(item for item in items if item.issue_id == 17100)
    second = next(item for item in items if item.issue_id == 17101)
    opened = client.get(f"/notifications/{first.id}/open", follow_redirects=False)
    assert opened.status_code == 303
    assert opened.headers["location"] == "/demands/17100"
    assert service.unread_count(CurrentUser("Demo", DemoRole.ANALISTA)) == 1
    assert (
        client.post(f"/notifications/{second.id}/read", follow_redirects=False).status_code == 303
    )
    assert service.unread_count(CurrentUser("Demo", DemoRole.ANALISTA)) == 0
    assert "notification-badge" not in client.get("/notifications").text


def test_read_and_open_enforce_recipient_scope(monkeypatch, tmp_path):
    client, service = _setup(monkeypatch, tmp_path)
    identifier = service.store.list_for("demo:Analista CSTI")[0].id
    monkeypatch.setattr(
        main, "_current_user", lambda request: CurrentUser("Demo", DemoRole.DEMANDANTE)
    )
    assert client.post(f"/notifications/{identifier}/read").status_code == 404
    assert client.get(f"/notifications/{identifier}/open").status_code == 404
    assert client.post("/notifications/read-all", follow_redirects=False).status_code == 303
    assert service.unread_count(CurrentUser("Demo", DemoRole.ANALISTA)) == 2
