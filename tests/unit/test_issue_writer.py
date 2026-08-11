import logging

import httpx
import pytest

from app.modules.redmine.domain import RedmineIssueCreationError
from app.modules.redmine.providers.issue_writer import IssueWriter


def _writer(handler) -> IssueWriter:
    client = httpx.Client(
        transport=httpx.MockTransport(handler),
        base_url="https://redmine.example",
    )
    return IssueWriter("https://redmine.example", "api-key-should-not-be-logged", client)


def test_issue_writer_creates_issue_from_http_201() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.method == "POST"
        assert request.url.path == "/issues.json"
        return httpx.Response(201, json={"issue": {"id": 42, "subject": "Nova demanda"}})

    issue = _writer(handler).create({"project_id": 1, "subject": "Nova demanda"})

    assert issue.id == 42


@pytest.mark.parametrize(
    ("status_code", "category", "message"),
    [
        (400, "validation", "rejeitou os dados"),
        (401, "authentication", "autenticar"),
        (403, "authorization", "permissão"),
        (404, "not_found", "endpoint"),
        (409, "conflict", "conflito"),
        (422, "validation", "rejeitou os dados"),
        (500, "server", "indisponível"),
    ],
)
def test_issue_writer_translates_redmine_http_errors(
    status_code: int,
    category: str,
    message: str,
) -> None:
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(status_code, json={"errors": ["invalid value"]})

    with pytest.raises(RedmineIssueCreationError) as captured:
        _writer(handler).create({"project_id": 1, "subject": "Dados sensíveis"})

    assert captured.value.status_code == status_code
    assert captured.value.category == category
    assert message in captured.value.user_message
    assert "invalid value" not in captured.value.user_message


def test_issue_writer_identifies_rejected_custom_field() -> None:
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(422, json={"errors": ["Custom field Benefício is invalid"]})

    with pytest.raises(RedmineIssueCreationError) as captured:
        _writer(handler).create({"project_id": 1, "custom_fields": [{"id": 9}]})

    assert captured.value.category == "custom_field"
    assert "campo personalizado" in captured.value.user_message.lower()


def test_issue_writer_rejects_success_response_without_issue_id() -> None:
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(201, json={"issue": {"subject": "Sem identificador"}})

    with pytest.raises(RedmineIssueCreationError) as captured:
        _writer(handler).create({"project_id": 1})

    assert captured.value.category == "invalid_response"
    assert captured.value.status_code == 201


def test_issue_writer_handles_unavailable_redmine_without_sensitive_logging(caplog) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("host unavailable", request=request)

    with caplog.at_level(logging.WARNING, logger="govflow.redmine.issue_writer"):
        with pytest.raises(RedmineIssueCreationError) as captured:
            _writer(handler).create({"project_id": 1, "subject": "Dados sensíveis"})

    assert captured.value.category == "unavailable"
    assert captured.value.status_code is None
    assert "api-key-should-not-be-logged" not in caplog.text
    assert "Dados sensíveis" not in caplog.text
