"""Notificação de demonstração para uma nova demanda aguardando triagem."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from html import escape

from app.infrastructure.configuration.settings import Settings
from app.infrastructure.notifications import EmailDeliveryResult, SmtpAdapter

LOGGER = logging.getLogger(__name__)


@dataclass(frozen=True)
class NewDemandTriageEmail:
    issue_id: int
    title: str
    project: str
    requester: str
    status: str
    demand_url: str


class DemandEmailService:
    """Monta e envia o e-mail sem participar da decisão do workflow."""

    def __init__(self, settings: Settings, adapter: SmtpAdapter | None = None) -> None:
        self._adapter = adapter or SmtpAdapter(settings)

    @property
    def configured(self) -> bool:
        return self._adapter.configured

    def notify_new_for_triage(self, event: NewDemandTriageEmail) -> EmailDeliveryResult:
        if event.status != "Nova":
            return EmailDeliveryResult(False, False, "Evento fora do status Nova")
        try:
            return self._adapter.send_html(
                subject=f"[GovFlow] Nova demanda aguardando triagem — #{event.issue_id}",
                html_body=self.render_html(event),
                issue_id=event.issue_id,
            )
        except Exception as error:  # Proteção final: notificação nunca bloqueia o PDS.
            LOGGER.warning(
                "Falha sanitizada ao preparar e-mail para issue=%s tipo=%s.",
                event.issue_id,
                type(error).__name__,
            )
            return EmailDeliveryResult(True, False, "Falha interna de notificação")

    @staticmethod
    def render_html(event: NewDemandTriageEmail) -> str:
        values = {
            "id": event.issue_id,
            "title": escape(event.title),
            "project": escape(event.project),
            "requester": escape(event.requester),
            "status": escape(event.status),
            "url": escape(event.demand_url, quote=True),
        }
        return f"""<!doctype html>
<html lang="pt-BR">
<body style="margin:0;background:#f5f7f9;font-family:Arial,sans-serif;color:#172331">
<table role="presentation" width="100%" cellspacing="0" cellpadding="0"
 style="background:#f5f7f9;padding:24px"><tr><td align="center">
<table role="presentation" width="600" cellspacing="0" cellpadding="0"
 style="max-width:600px;width:100%;background:#fff;border:1px solid #dce3e9;
 border-radius:10px;overflow:hidden">
<tr><td style="padding:20px 24px;background:#102c43;color:#fff">
<strong style="font-size:20px">GovFlow</strong><br>
<span style="font-size:13px;color:#c8d6e1">Governança do ciclo de software</span>
</td></tr>
<tr><td style="padding:24px">
<p style="margin:0 0 8px;color:#125b8c;font-size:12px;font-weight:bold;
 text-transform:uppercase">Ação necessária</p>
<h1 style="margin:0 0 20px;font-size:22px">Nova demanda aguardando triagem</h1>
<table role="presentation" width="100%" cellspacing="0" cellpadding="7"
 style="font-size:14px;border-collapse:collapse">
<tr><td style="color:#607080;width:130px">Demanda</td><td><strong>#{values['id']}</strong></td></tr>
<tr><td style="color:#607080">Título</td><td>{values['title']}</td></tr>
<tr><td style="color:#607080">Projeto</td><td>{values['project']}</td></tr>
<tr><td style="color:#607080">Solicitante</td><td>{values['requester']}</td></tr>
<tr><td style="color:#607080">Status</td><td>{values['status']}</td></tr>
<tr><td style="color:#607080">Próxima ação</td><td><strong>Realizar triagem</strong></td></tr>
</table>
<p style="margin:24px 0 0"><a href="{values['url']}"
 style="display:inline-block;padding:11px 18px;border-radius:7px;background:#125b8c;
 color:#fff;text-decoration:none;font-weight:bold">Abrir demanda no GovFlow</a></p>
</td></tr></table></td></tr></table></body></html>"""
