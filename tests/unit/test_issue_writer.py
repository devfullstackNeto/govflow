import json
import logging

import httpx
import pytest

from app.modules.redmine.domain import RedmineIssueCreationError, RedmineIssueUpdateError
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


def test_issue_writer_attributes_real_user_without_exposing_credentials() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.headers["X-Redmine-Switch-User"] == "piloto.analista"
        assert request.headers["X-Redmine-API-Key"] == "technical-key"
        if request.url.path == "/users/current.json":
            return httpx.Response(200, json={"user": {"id": 27}})
        return httpx.Response(201, json={"issue": {"id": 42}})

    client = httpx.Client(
        transport=httpx.MockTransport(handler),
        base_url="https://redmine.example",
    )
    writer = IssueWriter(
        "https://redmine.example",
        "technical-key",
        client=client,
        acting_login="piloto.analista", acting_user_id=27,
    )

    assert writer.create({"project_id": 1197, "subject": "Demanda"}).id == 42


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


@pytest.mark.parametrize(
    ("redmine_error", "category", "message"),
    [
        ("Tracker is not included in the list", "tracker", "tracker Demanda"),
        ("Assigned to is invalid", "assignee", "responsável selecionado"),
        ("Priority is invalid", "priority", "prioridade selecionada"),
        ("Project is invalid", "project", "projeto selecionado"),
    ],
)
def test_issue_writer_exposes_specific_sanitized_validation_cause(
    redmine_error: str,
    category: str,
    message: str,
) -> None:
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(422, json={"errors": [redmine_error]})

    with pytest.raises(RedmineIssueCreationError) as captured:
        _writer(handler).create({"project_id": 1})

    assert captured.value.category == category
    assert message in captured.value.user_message
    assert redmine_error not in captured.value.user_message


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


def test_issue_writer_updates_issue_and_adds_issue_relation() -> None:
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(204)

    writer = _writer(handler)
    writer.update(42, {"priority_id": 3, "assigned_to_id": 9, "status_id": 5})
    writer.create_relation(42, 18)

    assert [request.method for request in requests] == ["PUT", "POST"]
    assert requests[0].url.path == "/issues/42.json"
    assert json.loads(requests[0].content) == {
        "issue": {"priority_id": 3, "assigned_to_id": 9, "status_id": 5}
    }
    assert requests[1].url.path == "/issue_relations.json"


def test_issue_writer_uploads_and_associates_official_document() -> None:
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        if request.url.path == "/uploads.json":
            return httpx.Response(201, json={"upload": {"token": "upload-token"}})
        return httpx.Response(204)

    result = _writer(handler).upload_and_attach(
        42,
        b"%PDF-test",
        "DEMANDA-42_Ficha-Registro_v1.pdf",
        notes="Ficha de Registro v1 gerada e anexada.",
        description="GovFlow Evidence | origin=Registro",
    )

    assert result.filename == "DEMANDA-42_Ficha-Registro_v1.pdf"
    assert [request.method for request in requests] == ["POST", "PUT"]
    assert requests[0].url.path == "/uploads.json"
    assert requests[0].url.params["filename"] == result.filename
    associated = json.loads(requests[1].content)["issue"]
    assert associated["uploads"][0] == {
        "token": "upload-token",
        "filename": result.filename,
        "content_type": "application/pdf",
        "description": "GovFlow Evidence | origin=Registro",
    }
    assert "gerada e anexada" in associated["notes"]


@pytest.mark.parametrize("status_code", [400, 401, 403, 404, 409, 422, 500])
def test_issue_writer_sanitizes_update_errors(status_code: int) -> None:
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(status_code, json={"errors": ["private details"]})

    with pytest.raises(RedmineIssueUpdateError) as captured:
        _writer(handler).update(42, {"priority_id": 3})

    assert captured.value.status_code == status_code
    assert captured.value.uncertain == (status_code >= 500)
    assert "private details" not in captured.value.user_message
