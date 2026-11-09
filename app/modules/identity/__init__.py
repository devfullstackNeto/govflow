"""Identidade e autorização desacopladas do provedor institucional futuro."""

from app.modules.identity.authorization import (
    AuthorizationService,
    CurrentUser,
    DemoRole,
    ProjectRoleAssignment,
)
from app.modules.identity.service import IdentityResolution, IdentityService

__all__ = [
    "AuthorizationService",
    "CurrentUser",
    "DemoRole",
    "IdentityResolution",
    "IdentityService",
    "ProjectRoleAssignment",
]
