"""Proteções de origem para operações web que usam identidade por cookie."""

from __future__ import annotations

from urllib.parse import urlsplit

from fastapi import Request

from app.infrastructure.configuration.identity_policy import origin

UNSAFE_METHODS = frozenset({"POST", "PUT", "PATCH", "DELETE"})


def request_host_allowed(request: Request, settings: object) -> bool:
    public_origin = getattr(settings, "public_origin", None)
    if not public_origin:
        return True
    hosts = request.headers.getlist("host")
    if len(hosts) != 1 or any(char in hosts[0] for char in "/\\?#@,"):
        return False
    expected = origin(public_origin)
    return expected is not None and origin(f"{expected[0]}://{hosts[0]}") == expected


def csrf_source_allowed(request: Request, settings: object) -> bool:
    """Exige origem idêntica para browsers e falha fechada em sessões sem origem."""

    if request.method not in UNSAFE_METHODS:
        return True
    fetch_site = request.headers.get("sec-fetch-site", "").casefold()
    if fetch_site in {"cross-site", "same-site"}:
        return False
    expected = origin(getattr(settings, "public_origin", None) or str(request.url))
    origins = request.headers.getlist("origin")
    referers = request.headers.getlist("referer")
    if len(origins) > 1 or len(referers) > 1:
        return False
    source = (origins or referers or [None])[0]
    if source:
        observed = origin(source)
        if observed is None or observed != expected:
            return False
        return not origins or source == f"{observed[0]}://{urlsplit(source).netloc}"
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
