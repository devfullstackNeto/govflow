from types import SimpleNamespace

from starlette.requests import Request

from app.modules.identity import DemoRole
from app.modules.identity.service import IdentityService, IdentitySessionCodec


def _request(headers: list[tuple[bytes, bytes]] | None = None, cookie: str | None = None):
    values = list(headers or [])
    if any(key == b"x-forwarded-user" for key, _ in values):
        values.append((b"x-govflow-proxy-proof", b"synthetic-proxy-proof"))
    if cookie:
        values.append((b"cookie", f"govflow_identity_session={cookie}".encode()))
    return Request({
        "type": "http", "method": "GET", "path": "/", "headers": values,
        "client": ("127.0.0.1", 5000),
    })


def _settings(**values):
    defaults = {
        "identity_provider": "trusted_headers",
        "identity_trusted_proxy": True,
        "identity_proxy_networks": "127.0.0.1/32",
        "identity_proxy_secret": "synthetic-proxy-proof",
        "identity_header_login": "X-Forwarded-User",
        "identity_session_secret": "test-session-secret",
        "identity_session_cookie": "govflow_identity_session",
        "identity_session_ttl": 3600,
    }
    defaults.update(values)
    return SimpleNamespace(**defaults)


class Reader:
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
                    project={"id": 1197, "name": "Projeto PDS"},
                    roles=[SimpleNamespace(name="Analista Técnico")],
                )
            ],
        )


def test_trusted_identity_is_linked_to_redmine_memberships_and_session() -> None:
    service = IdentityService(_settings())

    resolution = service.resolve(
        _request([(b"x-forwarded-user", b"piloto.analista")]),
        Reader(),
    )

    assert resolution.user.authenticated is True
    assert resolution.user.demo is False
    assert resolution.user.redmine_user_id == 1378
    assert resolution.user.login == "piloto.analista"
    assert resolution.user.roles_for(1197) == frozenset({DemoRole.ANALISTA})
    assert resolution.session_token

    reused = service.resolve(
        _request([(b"x-forwarded-user", b"piloto.analista")], cookie=resolution.session_token),
        Reader(),
    )
    assert reused.user.redmine_user_id == 1378
    assert reused.session_token is None
    logged_out = service.resolve(_request(cookie=resolution.session_token), Reader())
    assert logged_out.user.authenticated is False


def test_real_mode_denies_by_default_without_trusted_provider_or_link() -> None:
    disabled = IdentityService(_settings(identity_provider="disabled"))
    missing_user = IdentityService(_settings())

    assert disabled.resolve(_request(), Reader()).user.authenticated is False
    assert (
        missing_user.resolve(
            _request([(b"x-forwarded-user", b"unknown")]),
            Reader(),
        ).user.authenticated
        is False
    )


def test_session_codec_rejects_tampering() -> None:
    codec = IdentitySessionCodec("secret", 3600)
    token = codec.encode(SimpleNamespace(login="piloto.analista"))

    assert codec.decode(token + "x") is None
    assert codec.decode("não-ascii.signature") is None
    assert codec.decode("%%%%.signature") is None


def test_session_expires_at_its_deadline(monkeypatch) -> None:
    monkeypatch.setattr("app.modules.identity.service.time.time", lambda: 100)
    codec = IdentitySessionCodec("secret", 30)
    token = codec.encode(SimpleNamespace(login="piloto.analista"))
    monkeypatch.setattr("app.modules.identity.service.time.time", lambda: 130)

    assert codec.decode(token) is None
