from datetime import date

from app.modules.identity import CurrentUser, DemoRole, ProjectRoleAssignment
from app.modules.redmine.application.models import Issue
from app.web.services.notification_projection import NotificationProjection
from app.web.services.notification_service import NotificationService

STATUS_NAMES = [
    "Nova",
    "Em Triagem",
    "Em Análise",
    "Em Complementação",
    "Priorizada",
    "Planejada",
    "Em Execução",
    "Em Validação Técnica",
    "Em Correção",
    "Em Homologação",
    "Bloqueada",
    "Suspensa",
    "Pronta para Implantação",
    "Implantada",
    "Em Recebimento",
    "Encerrada",
]
STATUS_ID = {name: index + 1 for index, name in enumerate(STATUS_NAMES)}
STATUSES = [{"id": value, "name": name} for name, value in STATUS_ID.items()]
PEOPLE = {
    1: ("Demandante", "Demandante"),
    2: ("Analista", "Analista Técnico"),
    3: ("Executor", "Executor e Fábrica"),
    4: ("Validador", "Validador Técnico"),
    5: ("Homologador", "Homologador"),
    6: ("Governança", "Governança / CPQSI"),
}
MEMBERS = [
    {"user": {"id": identifier, "name": name}, "roles": [{"name": role}]}
    for identifier, (name, role) in PEOPLE.items()
]


def issue(old, new, assigned, *, due_date=None, journal_id=91):
    return {
        "id": 17099,
        "subject": "Homologação descartável",
        "project": {"id": 5, "name": "PDS"},
        "status": {"id": STATUS_ID[new], "name": new},
        "assigned_to": {"id": assigned, "name": PEOPLE[assigned][0]},
        "author": {"id": 1, "name": "Demandante"},
        "created_on": "2026-10-14T10:00:00Z",
        "updated_on": "2026-10-14T11:00:00Z",
        "due_date": due_date,
        "journals": [
            {
                "id": journal_id,
                "created_on": "2026-10-14T11:00:00Z",
                "user": {"id": 1} if old == "Em Complementação" else {"id": 2},
                "notes": "Resposta do demandante" if old == "Em Complementação" else "",
                "details": [
                    {
                        "name": "status_id",
                        "old_value": STATUS_ID[old],
                        "new_value": STATUS_ID[new],
                    }
                ],
            }
        ],
    }


def event(issue_data, kind):
    items = NotificationProjection().from_issue(
        Issue.model_validate(issue_data), STATUSES, MEMBERS, demo=False, today=date(2026, 10, 14)
    )
    return tuple(item for item in items if item.kind == kind)


def test_seven_workflow_homologation_cases():
    cases = [
        ("Em Análise", "Em Complementação", 2, "complement_requested", {"user:1"}),
        ("Em Complementação", "Em Triagem", 2, "complement_answered", {"user:2"}),
        ("Em Execução", "Em Validação Técnica", 4, "validation_pending", {"user:4"}),
        ("Em Validação Técnica", "Em Homologação", 5, "homologation_pending", {"user:5"}),
        ("Em Execução", "Bloqueada", 3, "blocked", {"user:3", "user:6"}),
        ("Bloqueada", "Em Execução", 3, "resumed", {"user:3"}),
    ]
    for old, new, assigned, kind, recipients in cases:
        assert {item.recipient_key for item in event(issue(old, new, assigned), kind)} == recipients
    overdue = event(issue("Em Execução", "Em Execução", 3, due_date="2026-10-13"), "overdue")
    assert {item.recipient_key for item in overdue} == {"user:3"}


def test_role_queue_does_not_notify_unassigned_users():
    assert not event(issue("Em Execução", "Em Validação Técnica", 3), "validation_pending")


def test_author_journal_note_in_complementation_notifies_analyst():
    data = issue("Em Análise", "Em Complementação", 2)
    data["journals"].append(
        {
            "id": 92,
            "created_on": "2026-10-14T12:00:00Z",
            "user": {"id": 1},
            "notes": "Documentos complementares enviados",
            "details": [],
        }
    )
    assert {item.recipient_key for item in event(data, "complement_answered")} == {"user:2"}


def test_journal_idempotence_read_state_and_old_action_retirement(tmp_path):
    service = NotificationService(tmp_path / "notifications.sqlite3")
    first = issue("Em Execução", "Em Validação Técnica", 4)
    items = NotificationProjection().from_issue(
        Issue.model_validate(first), STATUSES, MEMBERS, demo=False
    )
    service.store.add(list(items))
    service.store.add(list(items))
    user = CurrentUser(
        name="Validador",
        role=DemoRole.VALIDADOR,
        demo=False,
        redmine_user_id=4,
        project_roles=(ProjectRoleAssignment(5, frozenset({DemoRole.VALIDADOR})),),
    )
    assert service.unread_count(user) == 2  # ação e gate distintos
    assert service.mark_all_read(user) == 2
    assert service.unread_count(user) == 0
    service.store.add(list(items))
    assert service.unread_count(user) == 0
    first["status"] = {"id": STATUS_ID["Em Homologação"], "name": "Em Homologação"}
    first["assigned_to"] = {"id": 5, "name": "Homologador"}
    first["journals"].append(
        issue("Em Validação Técnica", "Em Homologação", 5, journal_id=92)["journals"][0]
    )
    service.store.add(
        list(
            NotificationProjection().from_issue(
                Issue.model_validate(first), STATUSES, MEMBERS, demo=False
            )
        )
    )
    assert any(not item.active for item in service.list_for(user))
    assert service.unread_count(user) == 0


def test_demo_profile_isolation(tmp_path):
    service = NotificationService(tmp_path / "notifications.sqlite3")
    service.store.add(
        list(
            NotificationProjection().from_issue(
                Issue.model_validate(issue("Em Análise", "Em Complementação", 2)),
                STATUSES,
                MEMBERS,
                demo=True,
            )
        )
    )
    demandante = CurrentUser(name="Demo", role=DemoRole.DEMANDANTE)
    analista = CurrentUser(name="Demo", role=DemoRole.ANALISTA)
    assert service.unread_count(demandante) == 1
    assert service.unread_count(analista) == 0
    assert service.mark_all_read(demandante) == 1
    assert service.unread_count(demandante) == 0


def test_demo_assignment_only_reaches_assignees_mapped_profile():
    data = issue("Em Triagem", "Em Triagem", 2)
    data["journals"] = [
        {
            "id": 93,
            "created_on": "2026-10-14T12:00:00Z",
            "details": [
                {
                    "name": "assigned_to_id",
                    "old_value": 1,
                    "new_value": 2,
                }
            ],
        }
    ]
    items = NotificationProjection().from_issue(
        Issue.model_validate(data), STATUSES, MEMBERS, demo=True
    )
    assert {item.recipient_key for item in items if item.kind == "assigned"} == {
        "demo:Analista CSTI"
    }


def test_real_membership_scopes_read_and_counter(tmp_path):
    service = NotificationService(tmp_path / "notifications.sqlite3")
    service.store.add(
        list(
            NotificationProjection().from_issue(
                Issue.model_validate(issue("Em Execução", "Em Validação Técnica", 4)),
                STATUSES,
                MEMBERS,
                demo=False,
            )
        )
    )
    other_project_user = CurrentUser(
        name="Validador",
        role=DemoRole.VALIDADOR,
        demo=False,
        redmine_user_id=4,
        project_roles=(ProjectRoleAssignment(6, frozenset({DemoRole.VALIDADOR})),),
    )
    identifier = service.store.list_for("user:4")[0].id
    assert service.list_for(other_project_user) == ()
    assert service.unread_count(other_project_user) == 0
    assert not service.mark_read(other_project_user, identifier)
