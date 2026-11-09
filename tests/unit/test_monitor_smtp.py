import smtplib

import pytest

from app.infrastructure.configuration.settings import Settings
from app.modules.monitoring.mail import InstitutionalSmtp


@pytest.mark.parametrize("mode", ["starttls", "tls"])
@pytest.mark.parametrize("outcome", ["accepted", "retry", "dead", "uncertain"])
def test_secure_smtp_and_outcome_classification(monkeypatch, mode, outcome):
    events = []

    class Server:
        def __init__(self, host, port, **options):
            events.append(("connect", host, port, options))

        def ehlo(self):
            pass

        def starttls(self, *, context):
            assert context.check_hostname
            events.append("starttls")

        def login(self, *_args):
            events.append("login")

        def close(self):
            pass

        def send_message(self, message):
            events.append(message)
            assert message["To"] == "synthetic@example.test"
            assert [part.get_content_type() for part in message.iter_parts()] == [
                "text/plain",
                "text/html",
            ]
            assert (
                "https://govflow.example.test/demands/88"
                in message.get_body(preferencelist=("plain",)).get_content()
            )
            if outcome == "retry":
                raise smtplib.SMTPDataError(451, b"unlogged upstream detail")
            if outcome == "dead":
                raise smtplib.SMTPDataError(550, b"unlogged upstream detail")
            if outcome == "uncertain":
                raise TimeoutError("unlogged upstream detail")
            return {}

    monkeypatch.setattr(smtplib, "SMTP", Server)
    monkeypatch.setattr(smtplib, "SMTP_SSL", Server)
    smtp = InstitutionalSmtp(
        Settings(
            monitor_mail_enabled=True,
            monitor_mail_domains="example.test",
            monitor_smtp_mode=mode,
            smtp_host="smtp.example.test",
            smtp_from="sender@example.test",
            smtp_user="synthetic",
            smtp_password="synthetic",
            public_origin="https://govflow.example.test",
        )
    )
    result = smtp.send({"issue": 88, "key": "idempotent:event"}, "synthetic@example.test")
    assert result.status == outcome
    assert ("starttls" in events) is (mode == "starttls")
    assert "login" in events
    assert "upstream detail" not in (result.reason or "")


def test_recipient_outside_directory_domain_is_not_sent():
    transport = InstitutionalSmtp(
        Settings(
            monitor_mail_enabled=True,
            monitor_mail_domains="example.test",
            smtp_host="smtp",
            smtp_from="sender@example.test",
            public_origin="https://govflow.example.test",
        )
    )
    result = transport.send({"issue": 88, "key": "event"}, "unknown@other.test")
    assert result.status == "blocked"
