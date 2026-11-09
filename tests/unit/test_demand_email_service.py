import smtplib

from app.infrastructure.configuration.settings import Settings
from app.infrastructure.notifications.smtp_adapter import SmtpAdapter
from app.web.services.demand_email_service import DemandEmailService, NewDemandTriageEmail


def event(status: str = "Nova") -> NewDemandTriageEmail:
    return NewDemandTriageEmail(
        issue_id=17004,
        title="Demanda <crítica>",
        project="Projeto & Piloto",
        requester="Solicitante",
        status=status,
        demand_url="http://127.0.0.1:8000/demands/17004?a=1&b=2",
    )


def configured_settings() -> Settings:
    return Settings(
        smtp_enabled=True,
        smtp_host="smtp.example.test",
        smtp_port=587,
        smtp_user="user",
        smtp_password="password",
        smtp_from="govflow@example.test",
        smtp_tls=True,
        smtp_timeout=3,
        demo_email_recipient="gracioli.neto@ifmt.edu.br",
    )


def test_template_contains_required_fields_and_escapes_values() -> None:
    html = DemandEmailService.render_html(event())

    assert "GovFlow" in html
    assert "#17004" in html
    assert "Demanda &lt;crítica&gt;" in html
    assert "Projeto &amp; Piloto" in html
    assert "Realizar triagem" in html
    assert "a=1&amp;b=2" in html


def test_unconfigured_smtp_does_not_attempt_transport(monkeypatch) -> None:
    monkeypatch.setattr(
        smtplib,
        "SMTP",
        lambda *_args, **_kwargs: (_ for _ in ()).throw(AssertionError("não deve conectar")),
    )

    result = SmtpAdapter(Settings()).send_html(
        subject="Teste",
        html_body="<p>Teste</p>",
        issue_id=1,
    )

    assert result.attempted is False
    assert result.delivered is False


def test_configured_smtp_uses_tls_login_and_recipient(monkeypatch) -> None:
    calls: list[object] = []

    class Client:
        def __init__(self, host, port, timeout):
            calls.append(("connect", host, port, timeout))

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def ehlo(self):
            calls.append("ehlo")

        def starttls(self, *, context):
            calls.append(("tls", context is not None))

        def login(self, user, password):
            calls.append(("login", user, password))

        def send_message(self, message):
            calls.append(("send", message["To"], message["Subject"]))

    monkeypatch.setattr(smtplib, "SMTP", Client)

    result = DemandEmailService(configured_settings()).notify_new_for_triage(event())

    assert result.delivered is True
    assert ("connect", "smtp.example.test", 587, 3.0) in calls
    assert ("tls", True) in calls
    expected_send = (
        "send",
        "gracioli.neto@ifmt.edu.br",
        "[GovFlow] Nova demanda aguardando triagem — #17004",
    )
    assert expected_send in calls


def test_notification_failure_is_sanitized_and_does_not_raise() -> None:
    class FailingAdapter:
        configured = True

        def send_html(self, **_kwargs):
            raise RuntimeError("secret transport detail")

    service = DemandEmailService(configured_settings(), adapter=FailingAdapter())
    result = service.notify_new_for_triage(event())

    assert result.attempted is True
    assert result.delivered is False
    assert "secret" not in result.reason


def test_only_new_status_triggers_email() -> None:
    class Adapter:
        configured = True

        def send_html(self, **_kwargs):
            raise AssertionError("status fora do evento não deve enviar")

    result = DemandEmailService(configured_settings(), adapter=Adapter()).notify_new_for_triage(
        event("Em Triagem")
    )

    assert result.attempted is False
