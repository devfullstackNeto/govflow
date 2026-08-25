import httpx

from app.modules.redmine.application.models import ProjectDetails, ProjectMembership
from app.modules.redmine.client import RedmineClient


def test_client_reads_project_details_and_memberships() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/projects/1.json":
            assert request.url.params["include"] == ("trackers,issue_custom_fields,enabled_modules")
            return httpx.Response(
                200,
                json={
                    "project": {
                        "id": 1,
                        "name": "PDS",
                        "identifier": "pds",
                        "trackers": [{"id": 3, "name": "Demanda"}],
                        "issue_custom_fields": [{"id": 20, "name": "Área"}],
                    }
                },
            )
        assert request.url.path == "/projects/1/memberships.json"
        return httpx.Response(
            200,
            json={"memberships": [{"id": 1, "user": {"id": 7, "name": "Ana"}}]},
        )

    client = RedmineClient(
        "https://redmine.example",
        client=httpx.Client(
            transport=httpx.MockTransport(handler), base_url="https://redmine.example"
        ),
    )

    details = client.get_project_details(1, ProjectDetails)
    memberships = client.get_project_memberships(1, ProjectMembership)

    assert details.trackers and details.trackers[0].id == 3
    assert details.issue_custom_fields and details.issue_custom_fields[0].id == 20
    assert memberships[0].user and memberships[0].user.id == 7
