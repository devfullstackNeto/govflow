"""Adapter SMTP síncrono e opcional para mensagens transacionais simples."""

from __future__ import annotations

import logging
import smtplib
import ssl
from dataclasses import dataclass
from email.message import EmailMessage

from app.infrastructure.configuration.settings import Settings

LOGGER = logging.getLogger(__name__)


@dataclass(frozen=True)
class EmailDeliveryResult:
    attempted: bool
    delivered: bool
    reason: str


class SmtpAdapter:
    """Entrega HTML por SMTP sem propagar falhas ao fluxo chamador."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    @property
    def configured(self) -> bool:
        return bool(
            self._settings.smtp_enabled
            and self._settings.smtp_host
            and self._settings.smtp_port
            and self._settings.smtp_user
            and self._settings.smtp_password
            and self._settings.smtp_from
            and self._settings.demo_email_recipient
        )

    def send_html(self, *, subject: str, html_body: str, issue_id: int) -> EmailDeliveryResult:
        if not self.configured:
            LOGGER.info("Envio SMTP não executado: configuração indisponível.")
            return EmailDeliveryResult(False, False, "SMTP não configurado")

        message = EmailMessage()
        message["Subject"] = subject
        message["From"] = self._settings.smtp_from
        message["To"] = self._settings.demo_email_recipient
        message.set_content("Abra esta mensagem em um cliente com suporte a HTML.")
        message.add_alternative(html_body, subtype="html")

        try:
            with smtplib.SMTP(
                self._settings.smtp_host,
                self._settings.smtp_port,
                timeout=self._settings.smtp_timeout,
            ) as client:
                client.ehlo()
                if self._settings.smtp_tls:
                    client.starttls(context=ssl.create_default_context())
                    client.ehlo()
                client.login(self._settings.smtp_user, self._settings.smtp_password)
                client.send_message(message)
        except (OSError, TimeoutError, smtplib.SMTPException, ssl.SSLError) as error:
            LOGGER.warning(
                "Falha sanitizada no envio SMTP para issue=%s tipo=%s.",
                issue_id,
                type(error).__name__,
            )
            return EmailDeliveryResult(True, False, "Falha no transporte SMTP")

        LOGGER.info("E-mail SMTP enviado com sucesso para issue=%s.", issue_id)
        return EmailDeliveryResult(True, True, "Enviado")
