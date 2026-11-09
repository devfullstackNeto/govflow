"""Provider de identidade desacoplado, sessão assinada e vínculo com o Redmine."""

from __future__ import annotations

import base64
import binascii
import hashlib
import hmac
import json
import re
import time
from dataclasses import dataclass
from ipaddress import ip_address
from pathlib import Path

import httpx
from fastapi import Request

from app.infrastructure.configuration.identity_policy import proxy_networks
from app.infrastructure.parsers import parse_yaml_file
from app.modules.identity.authorization import CurrentUser, DemoRole, ProjectRoleAssignment


@dataclass(frozen=True)
class IdentityClaim:
    login: str


@dataclass(frozen=True)
class IdentityResolution:
    user: CurrentUser
    session_token: str | None = None
    reason: str | None = None
    clear_session: bool = False


class IdentitySessionCodec:
    """Codifica somente o login em cookie HttpOnly autenticado por HMAC."""

    def __init__(self, secret: str, ttl_seconds: int) -> None:
        self._secret = secret.encode("utf-8")
        self._ttl_seconds = ttl_seconds

    def encode(self, claim: IdentityClaim) -> str:
        payload = json.dumps(
            {"login": claim.login, "exp": int(time.time()) + self._ttl_seconds},
            separators=(",", ":"),
        ).encode("utf-8")
        body = base64.urlsafe_b64encode(payload).rstrip(b"=")
        signature = hmac.new(self._secret, body, hashlib.sha256).hexdigest().encode("ascii")
        return f"{body.decode('ascii')}.{signature.decode('ascii')}"

    def decode(self, token: str | None) -> IdentityClaim | None:
        if not token or len(token) > 4096 or "." not in token:
            return None
        try:
            body, supplied_signature = token.split(".", 1)
            expected = hmac.new(self._secret, body.encode("ascii"), hashlib.sha256).hexdigest()
            if not hmac.compare_digest(expected, supplied_signature):
                return None
            padded = body + "=" * (-len(body) % 4)
            payload = json.loads(base64.urlsafe_b64decode(padded).decode("utf-8"))
            login = str(payload["login"]).strip()
            expires = int(payload["exp"])
        except (binascii.Error, KeyError, TypeError, UnicodeError, ValueError):
            return None
        if not login or expires <= int(time.time()):
            return None
        return IdentityClaim(login)


class TrustedHeaderIdentityProvider:
    """Aceita a identidade já autenticada exclusivamente por proxy explicitamente confiável."""

    def __init__(self, settings: object) -> None:
        self._settings = settings

    def authenticate(self, request: Request) -> IdentityClaim | None:
        if getattr(self._settings, "identity_provider", "disabled") != "trusted_headers":
            return None
        if not getattr(self._settings, "identity_trusted_proxy", False):
            return None
        try:
            peer = ip_address(request.client.host) if request.client else None
            networks = proxy_networks(getattr(self._settings, "identity_proxy_networks", ""))
        except ValueError:
            return None
        if peer is None or not any(peer in network for network in networks):
            return None
        expected = getattr(self._settings, "identity_proxy_secret", None) or ""
        proof = request.headers.getlist("X-GovFlow-Proxy-Proof")
        if (
            not expected or len(proof) != 1 or len(proof[0]) > 512
            or not hmac.compare_digest(expected.encode(), proof[0].encode())
        ):
            return None
        header = getattr(self._settings, "identity_header_login", "X-Forwarded-User")
        values = request.headers.getlist(header)
        if len(values) != 1 or not re.fullmatch(r"[^\s,\x00-\x1f\x7f]{1,128}", values[0]):
            return None
        return IdentityClaim(values[0])


class IdentityService:
    """Resolve a sessão, correlaciona o login e deriva papéis dos memberships Redmine."""

    _PRECEDENCE = (
        DemoRole.ADMINISTRADOR,
        DemoRole.GOVERNANCA,
        DemoRole.GESTOR,
        DemoRole.ANALISTA,
        DemoRole.EXECUTOR,
        DemoRole.VALIDADOR,
        DemoRole.HOMOLOGADOR,
        DemoRole.FISCAL,
        DemoRole.DEMANDANTE,
    )

    def __init__(
        self,
        settings: object,
        mapping_path: Path = Path("configs/sema/identity_role_mapping.yaml"),
    ) -> None:
        self._settings = settings
        self._role_mapping = self._load_role_mapping(mapping_path)

    def resolve(self, request: Request, reader: object | None) -> IdentityResolution:
        secret = str(getattr(self._settings, "identity_session_secret", "") or "")
        provider_enabled = (
            getattr(self._settings, "identity_provider", "disabled") == "trusted_headers"
            and getattr(self._settings, "identity_trusted_proxy", False)
        )
        if not secret or not provider_enabled:
            return IdentityResolution(self.anonymous(), reason="provider_disabled")

        ttl = int(getattr(self._settings, "identity_session_ttl", 8 * 60 * 60))
        codec = IdentitySessionCodec(secret, ttl)
        cookie_name = getattr(
            self._settings,
            "identity_session_cookie",
            "govflow_identity_session",
        )
        proxy_claim = TrustedHeaderIdentityProvider(self._settings).authenticate(request)
        cookie = request.cookies.get(cookie_name)
        if proxy_claim is None:
            return IdentityResolution(
                self.anonymous(), reason="proxy_claim_denied", clear_session=cookie is not None
            )
        if cookie is not None:
            claim = codec.decode(cookie)
            if claim is None or claim.login.casefold() != proxy_claim.login.casefold():
                return IdentityResolution(
                    self.anonymous(), reason="session_rejected", clear_session=True
                )
        claim = proxy_claim
        if reader is None:
            return IdentityResolution(self.anonymous(), reason="identity_unavailable")

        try:
            matches = [
                user
                for user in reader.users()
                if str(getattr(user, "login", "")).casefold() == claim.login.casefold()
            ]
            if len(matches) != 1:
                return IdentityResolution(
                    self.anonymous(), reason="identity_unlinked", clear_session=cookie is not None
                )
            catalog_user = matches[0]
            details = reader.user(int(catalog_user.id))
            user_id = int(details.id)
            if user_id <= 0 or user_id != int(catalog_user.id) or (
                str(details.login).casefold() != claim.login.casefold()
            ):
                return IdentityResolution(
                    self.anonymous(), reason="identity_mismatch", clear_session=cookie is not None
                )
        except (
            AttributeError,
            httpx.HTTPError,
            KeyError,
            TypeError,
            ValueError,
        ):
            return IdentityResolution(self.anonymous(), reason="identity_unavailable")
        if getattr(details, "status", None) != 1:
            return IdentityResolution(
                self.anonymous(), reason="identity_inactive", clear_session=cookie is not None
            )

        roles_by_project: dict[int, set[DemoRole]] = {}
        for membership in getattr(details, "memberships", None) or []:
            project = getattr(membership, "project", None) or {}
            project_id = project.get("id") if isinstance(project, dict) else None
            roles = frozenset(
                mapped
                for role in getattr(membership, "roles", None) or []
                if (mapped := self._role_mapping.get(str(getattr(role, "name", "")).casefold()))
            )
            if type(project_id) is int and project_id > 0 and roles:
                roles_by_project.setdefault(project_id, set()).update(roles)
        assignments = tuple(
            ProjectRoleAssignment(identifier, frozenset(roles))
            for identifier, roles in roles_by_project.items()
        )
        if not assignments:
            return IdentityResolution(
                self.anonymous(), reason="membership_missing", clear_session=cookie is not None
            )
        all_roles = {role for assignment in assignments for role in assignment.roles}
        primary = next(
            (role for role in self._PRECEDENCE if role in all_roles),
            DemoRole.DEMANDANTE,
        )
        name = " ".join(
            part
            for part in (getattr(details, "firstname", None), getattr(details, "lastname", None))
            if part
        ).strip()
        return IdentityResolution(
            CurrentUser(
                name=name or str(getattr(details, "login", claim.login)),
                role=primary,
                demo=False,
                authenticated=True,
                redmine_user_id=user_id,
                login=str(details.login),
                email=getattr(details, "mail", None),
                project_roles=assignments,
            ),
            codec.encode(claim) if cookie is None else None,
        )

    @staticmethod
    def anonymous() -> CurrentUser:
        return CurrentUser(
            "Usuário não autenticado",
            DemoRole.DEMANDANTE,
            demo=False,
            authenticated=False,
        )

    @staticmethod
    def _load_role_mapping(path: Path) -> dict[str, DemoRole]:
        document = parse_yaml_file(path)
        values = document.get("spec", {}).get("redmine_roles", {}) if document else {}
        result = {}
        for source, target in values.items() if isinstance(values, dict) else ():
            try:
                result[str(source).casefold()] = DemoRole(str(target))
            except ValueError:
                continue
        return result
