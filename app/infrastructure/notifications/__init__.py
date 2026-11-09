"""Adapters de notificação externa do GovFlow."""

from app.infrastructure.notifications.smtp_adapter import EmailDeliveryResult, SmtpAdapter

__all__ = ["EmailDeliveryResult", "SmtpAdapter"]
