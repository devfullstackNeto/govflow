from types import SimpleNamespace

import httpx

from app.modules.identity import CurrentUser, DemoRole, ProjectRoleAssignment
from app.web.services.my_work_service import MyWorkService


def issue(
    identifier: int,
    status: str,
    assigned: str | None = None,
    assigned_id: int | None = None,
    author_id: int = 1376,
):
    return SimpleNamespace(
        id=identifier,
        subject=f"Demanda {identifier}",
        status={"name": status},
        assigned_to={"id": assigned_id, "name": assigned} if assigned else None,
        author={"id": author_id},
        project={"id": 1197, "name": "Projeto PDS"},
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
    assert work.assigned[0].expected_owner == "Analista CSTI"
    assert work.assigned[0].next_action == "Realizar triagem"
    assert [item.issue_id for item in work.blocked] == [3]
    assert reader.kwargs["status_id"] == "1|2|3|4"
    assert reader.kwargs["tracker_id"] == "2"


def test_analyst_queue_includes_prioritized_items_with_detail_action_copy() -> None:
    reader = Reader()
    reader.demand_options = lambda: (
        [],
        [],
        [SimpleNamespace(id=10, name="Priorizada")],
    )
    reader.issues_page = lambda **kwargs: SimpleNamespace(
        issues=[issue(17, "Priorizada", "Triagem")]
    )

    work = MyWorkService().build(reader, CurrentUser("Analista", DemoRole.ANALISTA))

    assert work.assigned[0].next_action == "Autorizar planejamento"
    assert work.assigned[0].expected_owner == "Gestor do Negócio / Analista CSTI"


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


def test_real_queue_uses_assignee_and_only_exposes_available_actions() -> None:
    class RealReader(Reader):
        def __init__(self) -> None:
            super().__init__()
            self.calls = []

        def issues_page(self, **kwargs):
            self.calls.append(kwargs)
            if "assigned_to_id" in kwargs:
                return SimpleNamespace(
                    issues=[issue(8, "Em Triagem", "Analista", assigned_id=1378)]
                )
            return SimpleNamespace(issues=[])

    reader = RealReader()
    user = CurrentUser(
        "Analista",
        DemoRole.ANALISTA,
        demo=False,
        redmine_user_id=1378,
        login="analista",
        project_roles=(
            ProjectRoleAssignment(1197, frozenset({DemoRole.ANALISTA})),
        ),
    )

    work = MyWorkService().build(reader, user)

    assert [item.issue_id for item in work.assigned] == [8]
    assert reader.calls[0]["assigned_to_id"] == 1378
    assert reader.calls[1]["author_id"] == 1378


def test_real_requester_sees_own_complement_even_when_assigned_to_analyst() -> None:
    class ComplementReader(Reader):
        def demand_options(self):
            return [], [], [SimpleNamespace(id=9, name="Em Complementação")]

        def issues_page(self, **kwargs):
            if "author_id" in kwargs:
                return SimpleNamespace(
                    issues=[
                        issue(
                            9,
                            "Em Complementação",
                            "Analista",
                            assigned_id=1378,
                            author_id=1376,
                        )
                    ]
                )
            return SimpleNamespace(issues=[])

    requester = CurrentUser(
        "Demandante",
        DemoRole.DEMANDANTE,
        demo=False,
        redmine_user_id=1376,
        login="demandante",
        project_roles=(
            ProjectRoleAssignment(1197, frozenset({DemoRole.DEMANDANTE})),
        ),
    )

    work = MyWorkService().build(ComplementReader(), requester)

    assert [item.issue_id for item in work.assigned] == [9]
    assert work.assigned[0].macro_stage == "Triagem"
    assert work.assigned[0].operational_state == "Em Complementação"
