from types import SimpleNamespace

import httpx
import pytest
from fastapi.testclient import TestClient

from app.infrastructure.configuration.settings import Settings
from app.modules.redmine.application.models import Issue, IssuePage
from app.web import main
from app.web.services.notification_service import NotificationService


class ScopedReader:
    def __init__(self):
        self.project_reads = []
        self.issue_reads = []
        self.queries = []

    def users(self):
        return [
            SimpleNamespace(id=1, login="analista"),
            SimpleNamespace(id=2, login="governanca"),
        ]

    def user(self, user_id):
        login, role = ("analista", "Analista Técnico") if user_id == 1 else (
            "governanca", "Governança / CPQSI"
        )
        return SimpleNamespace(
            id=user_id,
            status=1,
            login=login,
            memberships=[
                SimpleNamespace(project={"id": user_id}, roles=[SimpleNamespace(name=role)])
            ],
        )

    def projects(self):
        return [
            SimpleNamespace(
                id=1, identifier="escopo-a", name="PROJETO-A", description="",
                parent={"id": 2, "name": "PROJETO-B"},
            ),
            SimpleNamespace(id=2, identifier="escopo-b", name="PROJETO-B", description=""),
        ]

    def demand_options(self):
        return self.projects(), [], self.statuses()

    def project_details(self, project_id):
        self.project_reads.append(project_id)
        return SimpleNamespace(enabled_modules=[])

    def project_memberships(self, project_id):
        return [SimpleNamespace(user=SimpleNamespace(id=project_id, name=f"EQUIPE-{project_id}"))]

    def project_versions(self, project_id):
        return [
            SimpleNamespace(id=1, name="RELEASE-A", project={"id": 1}),
            SimpleNamespace(id=2, name="RELEASE-B", project={"id": 2}),
        ]

    def project_categories(self, project_id):
        return []

    def trackers(self):
        return [SimpleNamespace(id=2, name="Demanda")]

    def statuses(self):
        return [SimpleNamespace(id=1, name="Nova")]

    def issue(self, issue_id):
        self.issue_reads.append(issue_id)
        return Issue(
            id=issue_id, subject=f"ASSUNTO-{issue_id}", description=f"CONTEUDO-{issue_id}",
            project={"id": issue_id - 1000, "name": f"Projeto {issue_id - 1000}"},
            tracker={"id": 2, "name": "Demanda"}, status={"id": 1, "name": "Nova"},
        )

    def issues_page(self, *, project_id, limit, offset, **_filters):
        self.queries.append(project_id)
        issues = [self.issue(1000 + project_id)] if offset == 0 else []
        return IssuePage(issues=issues, total_count=1, limit=limit, offset=offset)


@pytest.fixture
def portal(monkeypatch):
    settings = Settings(
        demo_mode=False, engineering_provider="disabled", identity_provider="trusted_headers",
        identity_trusted_proxy=True, identity_proxy_networks="127.0.0.1/32",
        identity_proxy_secret="synthetic-proxy-proof",
        identity_session_secret="synthetic-test-secret",
    )
    monkeypatch.setattr(main, "ConfigManager", lambda: SimpleNamespace(load=lambda: settings))
    reader = ScopedReader()
    monkeypatch.setattr(main, "_services", lambda: (reader, None, "http://redmine"))
    monkeypatch.setattr(NotificationService, "refresh_recent", lambda *_args: 0)
    return TestClient(main.app, client=("127.0.0.1", 5000)), reader


def _headers(login="analista"):
    return {"X-Forwarded-User": login, "X-GovFlow-Proxy-Proof": "synthetic-proxy-proof"}


def test_projects_catalog_and_cockpit_isolate_distinct_roles(portal):
    client, reader = portal
    catalog = client.get("/projects", headers=_headers())
    assert catalog.status_code == 200
    assert "PROJETO-A" in catalog.text
    assert "PROJETO-B" not in catalog.text
    forbidden = client.get("/projects/escopo-b?tab=demands", headers=_headers())
    missing = client.get("/projects/nao-existe", headers=_headers())
    assert forbidden.status_code == missing.status_code == 404
    assert "PROJETO-B" not in forbidden.text
    assert not reader.project_reads
    assert not reader.queries

    own = client.get("/projects/escopo-a?tab=demands", headers=_headers())
    assert own.status_code == 200
    assert "ASSUNTO-1001" in own.text
    assert "PROJETO-B" not in own.text  # Includes the hidden parent of project A.
    assert "ASSUNTO-1002" not in own.text
    assert set(reader.queries) == {1}

    reader.queries.clear()
    # A different principal must start with a different browser session.
    client.cookies.clear()
    other = client.get("/projects/escopo-b?tab=demands", headers=_headers("governanca"))
    assert other.status_code == 200
    assert "ASSUNTO-1002" in other.text
    assert "ASSUNTO-1001" not in other.text
    assert set(reader.queries) == {2}


def test_shared_version_and_cross_project_relation_are_not_rendered(portal, monkeypatch):
    client, reader = portal
    releases = client.get("/projects/escopo-a?tab=releases", headers=_headers())
    assert releases.status_code == 200
    assert "RELEASE-A" in releases.text
    assert "RELEASE-B" not in releases.text

    original = reader.issue

    def with_relation(issue_id):
        issue = original(issue_id)
        if issue_id == 1001:
            issue.relations = [{"issue_id": 1001, "issue_to_id": 1002, "relation_type": "relates"}]
        return issue

    monkeypatch.setattr(reader, "issue", with_relation)
    detail = client.get("/demands/1001", headers=_headers())
    assert detail.status_code == 200
    assert "CONTEUDO-1001" in detail.text
    assert "/demands/1002" not in detail.text


@pytest.mark.parametrize("path", ["/", "/portfolio", "/demands", "/demands?view=kanban"])
def test_aggregates_use_only_membership_queries(portal, path):
    client, reader = portal
    response = client.get(path, headers=_headers("governanca"))
    assert response.status_code == 200
    assert "PROJETO-A" not in response.text
    assert "ASSUNTO-1001" not in response.text
    assert set(reader.queries) == {2}


@pytest.mark.parametrize(
    "path",
    [
        "/demands/1002",
        "/demands/1002/traceability",
        "/demands/1002/documents/analise/pdf",
        "/engineering/demands/1002",
        "/api/demands/1002/kanban-transition?target=Triagem&from_status=OUTRO",
    ],
)
def test_direct_issue_urls_deny_before_associated_data(portal, path):
    client, reader = portal
    response = client.get(path, headers=_headers())
    assert response.status_code == 403
    assert "ASSUNTO-1002" not in response.text
    assert "CONTEUDO-1002" not in response.text
    assert reader.issue_reads == [1002]
    assert not reader.project_reads
    assert not reader.queries


def test_detail_uses_one_authorized_read_and_fails_closed_on_timeout(portal, monkeypatch):
    client, reader = portal
    original = reader.issue

    def fail_second_read(issue_id):
        if reader.issue_reads:
            raise httpx.ReadTimeout("protected upstream diagnostic")
        return original(issue_id)

    monkeypatch.setattr(reader, "issue", fail_second_read)
    denied = client.get("/demands/1002", headers=_headers())
    assert denied.status_code == 403
    assert "CONTEUDO-1002" not in denied.text
    assert reader.issue_reads == [1002]

    unavailable = client.get("/demands/1001", headers=_headers())
    assert unavailable.status_code == 503
    assert "protected upstream diagnostic" not in unavailable.text
    assert "CONTEUDO-1001" not in unavailable.text
    reader.issue_reads.clear()
    allowed = client.get("/demands/1001", headers=_headers())
    assert allowed.status_code == 200
    assert "CONTEUDO-1001" in allowed.text
    assert reader.issue_reads == [1001]


def test_unexpected_cross_project_page_discards_rows_and_total(portal, monkeypatch):
    client, reader = portal

    def invalid_page(**kwargs):
        return IssuePage(
            issues=[reader.issue(1002)], total_count=98765,
            limit=kwargs["limit"], offset=kwargs["offset"],
        )

    monkeypatch.setattr(reader, "issues_page", invalid_page)
    response = client.get("/projects/escopo-a", headers=_headers())
    assert response.status_code == 503
    assert "98765" not in response.text
    assert "ASSUNTO-1002" not in response.text
