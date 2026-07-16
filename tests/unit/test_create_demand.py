import httpx

from app.modules.redmine.application.demand_service import CreateDemandUseCase, DemandInput
from app.modules.redmine.providers.issue_writer import IssueWriter


def test_create_demand_posts_only_issue_endpoint() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.method == "POST"
        assert request.url.path == "/issues.json"
        return httpx.Response(201, json={"issue": {"id": 42, "subject": "Nova demanda"}})

    writer = IssueWriter(
        "https://redmine.example",
        "key",
        httpx.Client(transport=httpx.MockTransport(handler), base_url="https://redmine.example"),
    )
    result = CreateDemandUseCase(writer, tracker_id=1).execute(
        DemandInput(
            project_id=1,
            requester_area="TI",
            title="Nova demanda",
            description="Descrição válida",
            requester="Ana",
        )
    )
    assert result.id == 42
