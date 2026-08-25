from types import SimpleNamespace

import httpx

from app.modules.identity import CurrentUser, DemoRole
from app.web.services.my_work_service import MyWorkService


def issue(identifier: int, status: str, assigned: str | None = None):
    return SimpleNamespace(
        id=identifier,
        subject=f"Demanda {identifier}",
        status={"name": status},
        assigned_to={"name": assigned} if assigned else None,
    )


class Reader:
    def __init__(self) -> None:
        self.kwargs = {}

    def demand_options(self):
        statuses = [
            SimpleNamespace(id=1, name="Nova"),
            SimpleNamespace(id=2, name="Em Triagem"),
            SimpleNamespace(id=3, name="Em Análise"),
            SimpleNamespace(id=4, name="Bloqueada"),
        ]
        return [], [], statuses

    def trackers(self):
        return [SimpleNamespace(id=2, name="Demanda")]

    def issues_page(self, **kwargs):
        self.kwargs = kwargs
        return SimpleNamespace(
            issues=[issue(1, "Nova"), issue(2, "Em Triagem", "Ana"), issue(3, "Bloqueada")]
        )


def test_analyst_queue_includes_unassigned_new_demand() -> None:
    reader = Reader()

    work = MyWorkService().build(
        reader,
        CurrentUser("Analista", DemoRole.ANALISTA),
    )

    assert [item.issue_id for item in work.assigned] == [1, 2]
    assert work.assigned[0].current_owner == "Não atribuído"
    assert work.assigned[0].next_action == "Realizar triagem"
    assert [item.issue_id for item in work.blocked] == [3]
    assert reader.kwargs["status_id"] == "1|2|3|4"
    assert reader.kwargs["tracker_id"] == "2"


def test_my_work_returns_sanitized_unavailable_state() -> None:
    class FailingReader(Reader):
        def demand_options(self):
            request = httpx.Request("GET", "http://redmine/issues.json")
            raise httpx.ConnectError("secret", request=request)

    work = MyWorkService().build(
        FailingReader(),
        CurrentUser("Analista", DemoRole.ANALISTA),
    )

    assert work.error == "Não foi possível consultar sua fila no Redmine."
    assert work.assigned == ()
