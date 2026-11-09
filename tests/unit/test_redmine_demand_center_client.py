import httpx

from app.modules.redmine.application.models import Issue
from app.modules.redmine.client import RedmineClient


def test_client_reads_one_filtered_page_and_issue_journals() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.method == "GET"
        if request.url.path == "/issues.json":
            assert request.url.params["project_id"] == "1"
            assert request.url.params["subproject_id"] == "!*"
            assert request.url.params["status_id"] == "open"
            assert request.url.params["tracker_id"] == "3"
            assert request.url.params["priority_id"] == "4"
            assert request.url.params["assigned_to_id"] == "5"
            assert "subject" not in request.url.params
            assert request.url.params["limit"] == "25"
            assert request.url.params["offset"] == "25"
            return httpx.Response(
                200,
                json={
                    "issues": [
                        {
                            "id": 9,
                            "subject": "Portal",
                            "project": {"id": 1, "name": "PDS"},
                            "status": {"id": 1, "name": "Nova"},
                        }
                    ],
                    "total_count": 26,
                    "limit": 25,
                    "offset": 25,
                },
            )
        assert request.url.path == "/issues/9.json"
        assert request.url.params["include"] == "journals,relations,attachments"
        return httpx.Response(
            200,
            json={
                "issue": {
                    "id": 9,
                    "subject": "Portal",
                    "project": {"id": 1, "name": "PDS"},
                    "status": {"id": 1, "name": "Nova"},
                    "journals": [],
                }
            },
        )

    client = RedmineClient(
        "https://redmine.example",
        client=httpx.Client(
            transport=httpx.MockTransport(handler), base_url="https://redmine.example"
        ),
    )
    issues, total, limit, offset = client.get_issues_page(
        Issue,
        limit=25,
        offset=25,
        project_id=1,
        status_id="open",
        tracker_id=3,
        priority_id=4,
        assigned_to_id=5,
    )
    detail = client.get_issue(9, Issue)

    assert issues[0].id == 9
    assert (total, limit, offset) == (26, 25, 25)
    assert detail.journals == []
