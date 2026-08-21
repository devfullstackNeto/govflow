"""Identidade e autorização desacopladas do provedor institucional futuro."""

from app.modules.identity.authorization import AuthorizationService, CurrentUser, DemoRole

__all__ = ["AuthorizationService", "CurrentUser", "DemoRole"]
