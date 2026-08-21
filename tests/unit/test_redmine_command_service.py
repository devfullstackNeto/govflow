import httpx
import pytest

from app.modules.identity import CurrentUser, DemoRole
from app.modules.redmine.application.command_service import RedmineCommandService
from app.modules.redmine.application.models import Issue
from app.modules.redmine.providers.issue_writer import IssueWriter


def _issue() -> Issue:
    return Issue(id=18, subject="Confirmada", project={"name": "PDS"}, status={"name": "Nova"})


class Reader:
    def issue(self, issue_id: int) -> Issue:
        assert issue_id == 18
        return _issue()


def test_update_is_confirmed_by_read_after_write() -> None:
    transport = httpx.MockTransport(lambda request: httpx.Response(204, request=request))
    writer = IssueWriter(
        "https://redmine.example",
        "key",
        httpx.Client(base_url="https://redmine.example", transport=transport),
    )
    result = RedmineCommandService(writer, Reader()).update(
        18, CurrentUser("Ana", DemoRole.ANALISTA), "prioritize", {"priority_id": 3}
    )
    assert result.subject == "Confirmada"


def test_forbidden_role_cannot_transition() -> None:
    transport = httpx.MockTransport(lambda request: httpx.Response(204, request=request))
    writer = IssueWriter(
        "https://redmine.example",
        None,
        httpx.Client(base_url="https://redmine.example", transport=transport),
    )
    with pytest.raises(PermissionError):
        RedmineCommandService(writer, Reader()).update(
            18, CurrentUser("Ana", DemoRole.DEMANDANTE), "technical_validation", {"status_id": 4}
        )
