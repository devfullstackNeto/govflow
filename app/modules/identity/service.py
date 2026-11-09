"""Provider de identidade desacoplado, sessão assinada e vínculo com o Redmine."""

from __future__ import annotations

import base64
import binascii
import hashlib
import hmac
import json
import logging
import time
from dataclasses import dataclass
from pathlib import Path

import httpx
from fastapi import Request

from app.infrastructure.parsers import parse_yaml_file
from app.modules.identity.authorization import CurrentUser, DemoRole, ProjectRoleAssignment

LOGGER = logging.getLogger("govflow.identity")


@dataclass(frozen=True)
class IdentityClaim:
    login: str


@dataclass(frozen=True)
class IdentityResolution:
    user: CurrentUser
    session_token: str | None = None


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
        if not token or "." not in token:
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
        header = getattr(self._settings, "identity_header_login", "X-Forwarded-User")
        login = request.headers.get(header, "").strip()
        return IdentityClaim(login) if login else None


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
        if not secret or not provider_enabled or reader is None:
            return IdentityResolution(self.anonymous())

        ttl = int(getattr(self._settings, "identity_session_ttl", 8 * 60 * 60))
        codec = IdentitySessionCodec(secret, ttl)
        cookie_name = getattr(
            self._settings,
            "identity_session_cookie",
            "govflow_identity_session",
        )
        proxy_claim = TrustedHeaderIdentityProvider(self._settings).authenticate(request)
        if proxy_claim is None:
            return IdentityResolution(self.anonymous())
        claim = codec.decode(request.cookies.get(cookie_name))
        new_session = None
        if claim is None or claim.login.casefold() != proxy_claim.login.casefold():
            claim = proxy_claim
            new_session = codec.encode(claim)

        try:
            catalog_user = next(
                user
                for user in reader.users()
                if str(getattr(user, "login", "")).casefold() == claim.login.casefold()
            )
            details = reader.user(int(catalog_user.id))
        except (
            AttributeError,
            httpx.HTTPError,
            KeyError,
            StopIteration,
            TypeError,
            ValueError,
        ) as error:
            LOGGER.warning("Identidade não vinculada ao Redmine: %s", type(error).__name__)
            return IdentityResolution(self.anonymous())
        if getattr(details, "status", None) not in (None, 1):
            LOGGER.warning("Identidade não vinculada ao Redmine: usuário inativo.")
            return IdentityResolution(self.anonymous())

        assignments = []
        for membership in getattr(details, "memberships", None) or []:
            project = getattr(membership, "project", None) or {}
            project_id = project.get("id") if isinstance(project, dict) else None
            roles = frozenset(
                mapped
                for role in getattr(membership, "roles", None) or []
                if (mapped := self._role_mapping.get(str(getattr(role, "name", "")).casefold()))
            )
            if project_id and roles:
                assignments.append(ProjectRoleAssignment(int(project_id), roles))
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
                redmine_user_id=int(details.id),
                login=str(details.login),
                email=getattr(details, "mail", None),
                project_roles=tuple(assignments),
            ),
            new_session,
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
