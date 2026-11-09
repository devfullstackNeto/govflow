"""Institutional SMTP transport. Acceptance is distinct from mailbox delivery."""

import re
import smtplib
import ssl
from dataclasses import dataclass
from email.headerregistry import Address
from email.message import EmailMessage
from html import escape
from urllib.parse import urlsplit

from app.infrastructure.configuration.identity_policy import origin


def approved_address(value: str | None, domains: str) -> str | None:
    if not value or not re.fullmatch(r"[^\s@<>\r\n,;]+@[^\s@<>\r\n,;]+", value):
        return None
    try:
        address = Address(addr_spec=value)
        domain = address.domain.encode("idna").decode("ascii").casefold()
    except (ValueError, UnicodeError):
        return None
    allowed = {part.strip().casefold() for part in domains.split(",") if part.strip()}
    return value if domain in allowed else None


@dataclass(frozen=True)
class MailResult:
    status: str
    reason: str | None = None


class InstitutionalSmtp:
    def __init__(self, settings):
        self.settings = settings

    @property
    def configured(self) -> bool:
        s = self.settings
        public = origin(s.public_origin or "")
        return bool(
            s.monitor_mail_enabled
            and s.smtp_enabled
            and s.smtp_host
            and s.smtp_from
            and public
            and public[0] == "https"
            and 1 <= s.smtp_port <= 65535
            and 0 < s.smtp_timeout <= 30
            and bool(s.smtp_user) == bool(s.smtp_password)
            and s.monitor_mail_domains.strip()
        )

    def send(self, job, recipient: str) -> MailResult:
        if not self.configured:
            return MailResult("blocked", "smtp_unconfigured")
        s = self.settings
        recipient = approved_address(recipient, s.monitor_mail_domains)
        if not recipient:
            return MailResult("blocked", "recipient_unapproved")
        message = EmailMessage()
        base = s.public_origin.rstrip("/")
        link = f"{base}/demands/{job['issue']}" if job["issue"] is not None else base
        message["Subject"] = "GovFlow: aviso de acompanhamento"
        message["From"] = s.smtp_from
        message["To"] = recipient
        message["Message-ID"] = (
            f"<{job['key'].replace(':', '.')}@{urlsplit(s.public_origin).hostname}>"
        )
        message.set_content(f"Há uma demanda que exige acompanhamento.\n\n{link}\n")
        message.add_alternative(
            f'<p>Há uma demanda que exige acompanhamento.</p><p><a href="{escape(link)}">'
            "Consultar no GovFlow</a></p>",
            subtype="html",
        )
        context = ssl.create_default_context()
        client = None
        sending = False
        try:
            if s.monitor_smtp_mode == "tls":
                client = smtplib.SMTP_SSL(
                    s.smtp_host, s.smtp_port, timeout=s.smtp_timeout, context=context
                )
            else:
                client = smtplib.SMTP(s.smtp_host, s.smtp_port, timeout=s.smtp_timeout)
                client.ehlo()
                client.starttls(context=context)
            client.ehlo()
            if s.smtp_user:
                client.login(s.smtp_user, s.smtp_password)
            sending = True
            rejected = client.send_message(message)
            if rejected:
                code = next(iter(rejected.values()))[0]
                return self._rejection(code)
            return MailResult("accepted")
        except smtplib.SMTPRecipientsRefused as error:
            return self._rejection(next(iter(error.recipients.values()), (550, b""))[0])
        except smtplib.SMTPResponseException as error:
            return self._rejection(error.smtp_code)
        except ssl.SSLCertVerificationError:
            return MailResult("dead", "smtp_certificate_invalid")
        except (OSError, smtplib.SMTPException):
            if sending:
                return MailResult("uncertain", "smtp_outcome_unknown")
            return MailResult("retry", "smtp_connection_failed")
        finally:
            if client is not None:
                try:
                    client.close()
                except OSError:
                    pass

    @staticmethod
    def _rejection(code: int) -> MailResult:
        if 400 <= code < 500:
            return MailResult("retry", "smtp_temporary_rejection")
        return MailResult("dead", "smtp_permanent_rejection")
