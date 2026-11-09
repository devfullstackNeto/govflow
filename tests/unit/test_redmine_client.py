import httpx
import pytest

from app.modules.redmine.application.models import (
    CustomField,
    Issue,
    IssuePriority,
    IssueStatus,
    Project,
    Role,
    Tracker,
    User,
)
from app.modules.redmine.client import RedmineClient


def test_redmine_client_reads_only_supported_collections() -> None:
    responses = {
        "/users.json": {"users": [{"id": 1, "login": "admin"}]},
        "/projects.json": {"projects": [{"id": 2, "name": "GovFlow", "identifier": "govflow"}]},
        "/trackers.json": {"trackers": [{"id": 3, "name": "Task"}]},
        "/roles.json": {"roles": [{"id": 4, "name": "Manager"}]},
        "/issue_statuses.json": {"issue_statuses": [{"id": 5, "name": "New"}]},
        "/custom_fields.json": {
            "custom_fields": [{"id": 6, "name": "Risk", "field_format": "string"}]
        },
        "/enumerations/issue_priorities.json": {"issue_priorities": [{"id": 7, "name": "High"}]},
    }

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.method == "GET"
        return httpx.Response(
            200,
            json=responses[request.url.path],
            headers={"X-Redmine-API-Version": "5.1"},
        )

    client = RedmineClient(
        "https://redmine.example",
        client=httpx.Client(
            transport=httpx.MockTransport(handler),
            base_url="https://redmine.example",
        ),
    )

    assert client.get_users(User)[0].login == "admin"
    assert client.get_projects(Project)[0].identifier == "govflow"
    assert client.get_trackers(Tracker)[0].name == "Task"
    assert client.get_roles(Role)[0].name == "Manager"
    assert client.get_issue_statuses(IssueStatus)[0].name == "New"
    assert client.get_custom_fields(CustomField)[0].field_format == "string"
    assert client.get_issue_priorities(IssuePriority)[0].name == "High"
    assert client.api_version == "5.1"


@pytest.mark.parametrize("observed_id", [11, 99])
def test_actor_is_verified_before_issuing_any_issue_reads(observed_id):
    requests = []

    def handler(request):
        assert request.method == "GET"
        assert request.headers["X-Redmine-Switch-User"] == "test-actor"
        requests.append(request.url.path)
        if request.url.path == "/users/current.json":
            return httpx.Response(200, json={"user": {"id": observed_id}})
        if request.url.path == "/issues.json":
            assert request.url.params["subproject_id"] == "!*"
            return httpx.Response(200, json={"issues": [], "total_count": 0})
        return httpx.Response(
            200, json={"issue": {"id": 4, "subject": "fixture", "project": {}, "status": {}}}
        )

    with httpx.Client(
        base_url="https://redmine.example", transport=httpx.MockTransport(handler)
    ) as transport:
        technical = RedmineClient("https://redmine.example", client=transport)
        client = technical.for_issue_actor("test-actor", 11)
        if observed_id != 11:
            with pytest.raises(httpx.RequestError, match="confirmar o usuário"):
                client.get_issue(4, Issue)
            assert requests == ["/users/current.json"]
        else:
            assert client.get_issue(4, Issue).id == 4
            assert client.get_issues_page(Issue, limit=1, offset=0, project_id=1)[1] == 0
            assert requests == ["/users/current.json", "/issues/4.json", "/issues.json"]
        assert "X-Redmine-Switch-User" not in transport.headers
