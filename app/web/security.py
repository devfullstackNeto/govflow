"""Proteções de origem para operações web que usam identidade por cookie."""

from __future__ import annotations

from urllib.parse import urlsplit

from fastapi import Request

UNSAFE_METHODS = frozenset({"POST", "PUT", "PATCH", "DELETE"})


def _origin(value: str) -> tuple[str, str, int | None] | None:
    try:
        parsed = urlsplit(value)
        if parsed.scheme not in {"http", "https"} or not parsed.hostname:
            return None
        port = parsed.port or (443 if parsed.scheme == "https" else 80)
        return parsed.scheme, parsed.hostname.casefold(), port
    except ValueError:
        return None


def csrf_source_allowed(request: Request, settings: object) -> bool:
    """Exige origem idêntica para browsers e falha fechada em sessões sem origem."""

    if request.method not in UNSAFE_METHODS:
        return True
    fetch_site = request.headers.get("sec-fetch-site", "").casefold()
    if fetch_site in {"cross-site", "same-site"}:
        return False
    expected = _origin(str(request.url))
    source = request.headers.get("origin") or request.headers.get("referer")
    if source:
        return _origin(source) == expected
    session_cookie = str(getattr(settings, "identity_session_cookie", "govflow_identity_session"))
    has_session = session_cookie in request.cookies or "govflow_demo_role" in request.cookies
    trusted_identity = (
        getattr(settings, "identity_provider", "disabled") == "trusted_headers"
        and bool(getattr(settings, "identity_trusted_proxy", False))
        and bool(
            request.headers.get(getattr(settings, "identity_header_login", "X-Forwarded-User"))
        )
    )
    return not (has_session or trusted_identity or fetch_site)
