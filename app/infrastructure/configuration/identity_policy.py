"""Validation of the deployment trust boundary without including configuration values."""

import re
from ipaddress import ip_network
from urllib.parse import urlsplit


class InstitutionalConfigError(ValueError):
    """A configuration problem with a message safe for operators and logs."""


def proxy_networks(value: str):
    networks = tuple(ip_network(item.strip()) for item in value.split(",") if item.strip())
    if not networks or any(network.prefixlen == 0 for network in networks):
        raise InstitutionalConfigError("Declare os endereços restritos dos proxies confiáveis.")
    return networks


def origin(value: str) -> tuple[str, str, int] | None:
    try:
        parsed = urlsplit(value)
        if (
            parsed.scheme not in {"http", "https"}
            or not parsed.hostname
            or parsed.username is not None
            or parsed.port == 0
            or any(char.isspace() for char in value)
        ):
            return None
        return parsed.scheme, parsed.hostname.casefold(), parsed.port or (
            443 if parsed.scheme == "https" else 80
        )
    except ValueError:
        return None


def institutional(settings: object) -> bool:
    return getattr(settings, "environment", "local") in {"homologation", "production"}


def validate_identity_configuration(settings) -> None:
    protected = institutional(settings) or settings.identity_provider == "trusted_headers"
    if (protected or settings.public_origin) and (settings.demo_mode or settings.presentation_mode):
        raise InstitutionalConfigError("Desative os modos de demonstração e apresentação.")
    if not institutional(settings):
        return
    if settings.identity_provider != "trusted_headers" or not settings.identity_trusted_proxy:
        raise InstitutionalConfigError("Configure o provider institucional e o proxy confiável.")
    try:
        proxy_networks(settings.identity_proxy_networks)
    except ValueError:
        raise InstitutionalConfigError("Configure uma lista restrita de CIDRs de proxy.") from None
    endpoint = settings.public_origin or ""
    parsed = origin(endpoint)
    if (
        parsed is None or parsed[0] != "https"
        or endpoint.rstrip("/") != f"https://{urlsplit(endpoint).netloc}"
    ):
        raise InstitutionalConfigError("Configure a origem pública HTTPS sem caminho ou consulta.")
    upstream = origin(settings.redmine_url or "")
    if upstream is None or upstream[0] != "https" or not (settings.redmine_api_key or "").strip():
        raise InstitutionalConfigError("Configure o Redmine HTTPS e a credencial de integração.")
    proxy_secret = settings.identity_proxy_secret or ""
    session_secret = settings.identity_session_secret or ""
    if (
        not re.fullmatch(r"[!-~]{32,512}", proxy_secret)
        or len(session_secret.strip().encode()) < 32
        or proxy_secret == session_secret
    ):
        raise InstitutionalConfigError("Configure segredos distintos de proxy e sessão.")
    if (
        not re.fullmatch(r"[A-Za-z0-9_-]+", settings.identity_session_cookie)
        or settings.identity_session_cookie == "govflow_demo_role"
        or not 1 <= settings.identity_session_ttl <= 86400
        or not re.fullmatch(r"[A-Za-z0-9-]+", settings.identity_header_login)
        or settings.identity_header_login.casefold() in {
            "authorization", "cookie", "host", "origin", "x-govflow-proxy-proof",
            "x-forwarded-for", "x-forwarded-host", "x-forwarded-proto", "forwarded",
        }
    ):
        raise InstitutionalConfigError("Configuração de sessão ou header institucional inválida.")
