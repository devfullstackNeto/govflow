from uuid import UUID

import httpx
import pytest
from fastapi.testclient import TestClient

from app.infrastructure.configuration import ConfigManager
from app.modules.redmine.application.models import Attachment
from app.modules.redmine.domain import RedmineIssueCreationError
from app.modules.redmine.providers.issue_writer import IssueWriter
from app.web import main
from app.web.services.notification_store import Notification
from tests.functional.test_real_identity_queues import RealIdentityReader

PUBLIC = "https://portal.example.test"
PROXY = ("192.0.2.40", 41000)
PROOF = "synthetic-proxy-proof-" + "x" * 32
HEADERS = {"X-Forwarded-User": "piloto.analista", "X-GovFlow-Proxy-Proof": PROOF}


@pytest.fixture
def institutional_portal(monkeypatch):
    options = {
        "ENVIRONMENT": "production",
        "PUBLIC_ORIGIN": PUBLIC,
        "IDENTITY_PROVIDER": "trusted_headers",
        "IDENTITY_TRUSTED_PROXY": "true",
        "IDENTITY_PROXY_NETWORKS": "192.0.2.40/32",
        "IDENTITY_PROXY_SECRET": PROOF,
        "IDENTITY_SESSION_SECRET": "synthetic-session-secret-" + "s" * 32,
        "IDENTITY_SESSION_TTL": "30",
        "REDMINE_URL": "https://redmine.example.test",
        "REDMINE_API_KEY": "synthetic-technical-key",
        "DEMO_MODE": "false",
    }
    for name, value in options.items():
        monkeypatch.setenv(f"GOVFLOW_{name}", value)
    reader = RealIdentityReader()
    monkeypatch.setattr(main, "_services", lambda: (reader, None, "https://redmine.example.test"))
    return reader


@pytest.mark.parametrize(
    ("peer", "headers"),
    [
        (("192.0.2.41", 41000), {**HEADERS, "X-Forwarded-For": PROXY[0]}),
        (PROXY, {"X-Forwarded-User": "piloto.analista"}),
        (PROXY, {**HEADERS, "X-GovFlow-Proxy-Proof": "forged"}),
        (PROXY, [*HEADERS.items(), ("x-forwarded-user", "other")]),
    ],
)
def test_spoofed_claims_are_denied_before_redmine(institutional_portal, peer, headers, monkeypatch):
    def forbidden():
        pytest.fail("Redmine must not be called for untrusted identity")

    monkeypatch.setattr(main, "_services", forbidden)
    with TestClient(main.app, base_url=PUBLIC, client=peer) as client:
        response = client.get("/my-work", headers=headers)
    assert response.status_code == 403
    assert "set-cookie" not in response.headers


def test_host_origin_and_cookie_secure_after_tls_termination(institutional_portal):
    internal = TestClient(main.app, base_url=PUBLIC.replace("https://", "http://"), client=PROXY)
    assert "Secure" in internal.get("/my-work", headers=HEADERS).headers["Set-Cookie"]
    with TestClient(main.app, base_url=PUBLIC, client=PROXY) as client:
        initial = client.get("/my-work", headers=HEADERS)
        assert initial.status_code == 200
        for attribute in ("Secure", "HttpOnly", "SameSite=lax"):
            assert attribute in initial.headers["Set-Cookie"]
        assert initial.headers["Cache-Control"] == "no-store"
        assert initial.headers["Strict-Transport-Security"]
        wrong_host = client.get("/my-work", headers={**HEADERS, "Host": "wrong.example"})
        assert wrong_host.status_code == 400
        assert client.get("/environment", headers=HEADERS).status_code == 403
        assert client.get("/admin/infrastructure", headers=HEADERS).status_code == 403
        denied = client.post(
            "/notifications/read-all", headers={**HEADERS, "Origin": "https://other.example"},
            follow_redirects=False,
        )
        assert denied.status_code == 403
        accepted = client.post(
            "/notifications/read-all", headers={**HEADERS, "Origin": PUBLIC},
            follow_redirects=False,
        )
        assert accepted.status_code == 303


@pytest.mark.parametrize(
    "change", ["tamper", "expired", "proxy_revoked", "membership_revoked", "actor_swap"]
)
def test_session_and_revocation_deny_current_request(institutional_portal, monkeypatch, change):
    now = [100]
    monkeypatch.setattr("app.modules.identity.service.time.time", lambda: now[0])
    with TestClient(main.app, base_url=PUBLIC, client=PROXY) as client:
        valid = client.get("/my-work", headers=HEADERS)
        assert valid.status_code == 200
        token = valid.cookies["govflow_identity_session"]
        headers = dict(HEADERS)
        if change == "tamper":
            headers["Cookie"] = f"govflow_identity_session={token}x"
        elif change == "expired":
            now[0] += 30
            headers["Cookie"] = f"govflow_identity_session={token}"
        elif change == "proxy_revoked":
            del headers["X-Forwarded-User"]
        elif change == "actor_swap":
            headers["X-Forwarded-User"] = "another-actor"
        else:
            original = institutional_portal.user(1378)
            original.memberships = []
            monkeypatch.setattr(institutional_portal, "user", lambda _: original)
        denied = client.get("/my-work", headers=headers)
        assert denied.status_code == 403
        assert "Max-Age=0" in denied.headers["Set-Cookie"]
        assert "Demanda da fila pessoal" not in denied.text


@pytest.mark.parametrize("state", ["missing", "inactive", "unbound", "timeout"])
def test_unavailable_or_unlinked_actor_never_uses_demo(
    institutional_portal, monkeypatch, caplog, state,
):
    reader = institutional_portal
    if state == "missing":
        monkeypatch.setattr(reader, "users", lambda: [])
    elif state == "timeout":
        def timeout():
            raise httpx.ReadTimeout("synthetic-sensitive-value")

        monkeypatch.setattr(reader, "users", timeout)
    else:
        record = reader.user(1378)
        if state == "inactive":
            record.status = 3
        else:
            record.memberships = []
        monkeypatch.setattr(reader, "user", lambda _: record)
    with TestClient(main.app, base_url=PUBLIC, client=PROXY) as client:
        client.cookies.set("govflow_demo_role", "Administrador")
        response = client.get(
            "/my-work", headers={**HEADERS, "X-Correlation-ID": "synthetic-sensitive-value"}
        )
    assert response.status_code == (503 if state == "timeout" else 403)
    UUID(response.headers["X-Correlation-ID"])
    assert "synthetic-sensitive-value" not in caplog.text + response.text
    assert PROOF not in caplog.text
    assert "Administrador" not in response.text


@pytest.mark.parametrize(
    ("setting", "value"),
    [
        ("DEMO_MODE", "true"),
        ("PRESENTATION_MODE", "true"),
        ("IDENTITY_PROXY_NETWORKS", "0.0.0.0/0"),
        ("IDENTITY_PROXY_SECRET", ""),
        ("PUBLIC_ORIGIN", "http://portal.example.test"),
        ("IDENTITY_SESSION_TTL", "injected-secret"),
    ],
)
def test_invalid_institutional_configuration_fails_startup(
    institutional_portal, monkeypatch, setting, value,
):
    monkeypatch.setenv(f"GOVFLOW_{setting}", value)
    with pytest.raises(RuntimeError, match="Configuração GovFlow inválida") as failure:
        with TestClient(main.app, base_url=PUBLIC, client=PROXY):
            pass
    assert "injected-secret" not in str(failure.value)
    response = TestClient(main.app, base_url=PUBLIC, client=PROXY).get("/health/ready")
    assert response.status_code == 503
    assert "injected-secret" not in response.text


def test_verified_writer_refuses_technical_identity_before_post():
    methods = []

    def transport(request):
        methods.append(request.method)
        return httpx.Response(200, json={"user": {"id": 1}})

    with httpx.Client(base_url=PUBLIC, transport=httpx.MockTransport(transport)) as client:
        writer = IssueWriter(PUBLIC, "synthetic-key", client, "operador", 10)
        with pytest.raises(RedmineIssueCreationError):
            writer.create({"subject": "not written"})
    assert methods == ["GET"]


def test_proxy_secret_is_resolved_but_not_serialized(institutional_portal):
    settings = ConfigManager().load()
    assert settings.identity_proxy_secret == PROOF
    assert PROOF not in repr(settings)
    assert "identity_proxy_secret" not in settings.model_dump()


def test_cached_private_notifications_are_hidden_in_counts_and_direct_links(institutional_portal):
    service = main._notification_service(ConfigManager().load().notification_store_path)
    service.store.add([Notification(
        id=None, event_key="private-journal", recipient_key="user:1378",
        recipient_name="Synthetic", kind="blocked", title="Private synthetic marker",
        message="Private synthetic marker", issue_id=17009, project_id=1197,
        project="Projeto PDS", occurred_at="2026-11-09T14:00:00+00:00", severity="high",
        url="/demands/17009", suggested_action="Abrir", source="Redmine journal #999",
    )])
    identifier = service.store.list_for("user:1378")[0].id
    with TestClient(main.app, base_url=PUBLIC, client=PROXY) as client:
        page = client.get("/notifications", headers=HEADERS)
        assert page.status_code == 200
        assert "Private synthetic marker" not in page.text
        assert "0 não lida(s)" in page.text
        assert client.get(f"/notifications/{identifier}/open", headers=HEADERS).status_code == 404


@pytest.mark.parametrize("unsafe", ["javascript:alert(1)", "data:text/html,test", "//test/path"])
def test_unsafe_attachment_links_are_not_exposed(unsafe):
    assert Attachment(id=1, filename="fixture.pdf", content_url=unsafe).content_url is None


def test_redmine_hidden_issue_remains_hidden_on_direct_access(institutional_portal, monkeypatch):
    def hidden(_identifier):
        request = httpx.Request("GET", "https://redmine.example.test/issues/17009.json")
        response = httpx.Response(404, text="private-upstream-value", request=request)
        response.raise_for_status()

    monkeypatch.setattr(institutional_portal, "issue", hidden)
    with TestClient(main.app, base_url=PUBLIC, client=PROXY) as client:
        for route in ("/demands/17009", "/demands/17009/documents/analysis-report/pdf"):
            result = client.get(route, headers=HEADERS)
            assert result.status_code == 404
            assert "private-upstream-value" not in result.text
