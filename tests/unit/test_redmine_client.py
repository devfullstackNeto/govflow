import httpx

from app.modules.redmine.application.models import (
    CustomField,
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
