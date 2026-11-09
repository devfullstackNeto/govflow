from types import SimpleNamespace

from fastapi.testclient import TestClient

from app.modules.redmine.application.models import Issue
from app.web import main


class RealIdentityReader:
    def __init__(self) -> None:
        self.issue_queries = []
        self.current = Issue(
            id=17009,
            subject="Demanda da fila pessoal",
            project={"id": 1197, "name": "Projeto PDS"},
            tracker={"id": 2, "name": "Demanda"},
            status={"id": 4, "name": "Em Triagem"},
            priority={"id": 2, "name": "Normal"},
            assigned_to={"id": 1378, "name": "Piloto Analista Técnico"},
            author={"id": 1376, "name": "Piloto Demandante"},
            updated_on="2026-09-15T10:00:00Z",
            custom_fields=[],
            journals=[],
            attachments=[],
        )

    def users(self):
        return [SimpleNamespace(id=1378, login="piloto.analista")]

    def user(self, user_id: int):
        assert user_id == 1378
        return SimpleNamespace(
            id=1378,
            status=1,
            login="piloto.analista",
            firstname="Piloto",
            lastname="Analista Técnico",
            mail="analista@example.test",
            memberships=[
                SimpleNamespace(
                    project={"id": 1197},
                    roles=[SimpleNamespace(name="Analista Técnico")],
                )
            ],
        )

    def demand_options(self):
        return (
            [SimpleNamespace(id=1197, name="Projeto PDS")],
            [SimpleNamespace(id=2, name="Normal")],
            [SimpleNamespace(id=4, name="Em Triagem")],
        )

    def trackers(self):
        return [SimpleNamespace(id=2, name="Demanda")]

    def issue(self, _issue_id: int):
        return self.current

    def issues_page(self, **kwargs):
        self.issue_queries.append(kwargs)
        visible = kwargs.get("assigned_to_id") == 1378
        return SimpleNamespace(
            issues=[self.current] if visible else [],
            total_count=1 if visible else 0,
        )


def _configure(monkeypatch):
    reader = RealIdentityReader()
    settings = SimpleNamespace(
        demo_mode=False,
        presentation_mode=False,
        identity_provider="trusted_headers",
        identity_trusted_proxy=True,
        identity_proxy_networks="127.0.0.1/32",
        identity_proxy_secret="synthetic-proxy-proof",
        identity_header_login="X-Forwarded-User",
        identity_session_secret="test-session-secret",
        identity_session_cookie="govflow_identity_session",
        identity_session_ttl=3600,
    )
    monkeypatch.setattr(main, "_services", lambda: (reader, None, "http://redmine"))
    monkeypatch.setattr(
        main,
        "ConfigManager",
        lambda: SimpleNamespace(load=lambda: settings),
    )
    return reader


def test_real_identity_ignores_demo_cookie_and_drives_personal_queues(monkeypatch) -> None:
    reader = _configure(monkeypatch)
    client = TestClient(main.app, client=("127.0.0.1", 5000))
    client.cookies.set("govflow_demo_role", "Administrador")
    headers = {
        "X-Forwarded-User": "piloto.analista", "X-GovFlow-Proxy-Proof": "synthetic-proxy-proof",
    }

    work = client.get("/my-work", headers=headers)
    demands = client.get("/my-demands", headers=headers)

    assert work.status_code == 200
    assert demands.status_code == 200
    assert "Piloto Analista Técnico" in work.text
    assert "Administrador" not in work.text
    assert "Demanda da fila pessoal" in work.text
    assert "Demanda da fila pessoal" in demands.text
    assert "Visão pessoal" in demands.text
    assert any(query.get("assigned_to_id") == 1378 for query in reader.issue_queries)
    assert "Visualizar como" not in work.text


def test_real_identity_denies_detail_outside_project_membership(monkeypatch) -> None:
    reader = _configure(monkeypatch)
    reader.current.project = {"id": 9999, "name": "Outro projeto"}

    response = TestClient(main.app, client=("127.0.0.1", 5000)).get(
        "/demands/17009",
        headers={
            "X-Forwarded-User": "piloto.analista", "X-GovFlow-Proxy-Proof": "synthetic-proxy-proof",
        },
    )

    assert response.status_code == 403
