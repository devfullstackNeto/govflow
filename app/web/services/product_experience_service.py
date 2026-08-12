"""Visões proativas derivadas exclusivamente dos dados disponíveis no GovFlow."""

from dataclasses import dataclass

from app.modules.governance.domain import GovernanceSnapshot


@dataclass(frozen=True)
class ExperienceItem:
    kind: str
    title: str
    subtitle: str
    url: str
    owner: str = ""
    state: str = ""


class ProductExperienceService:
    def search_index(
        self, spec: dict[str, object], snapshots: list[GovernanceSnapshot]
    ) -> list[ExperienceItem]:
        project = spec.get("project", {})
        items = [
            ExperienceItem(
                "Projeto",
                str(project.get("name", "Projeto SEMA")),
                str(project.get("description", "")),
                "/projects/sema",
            )
        ]
        for snapshot in snapshots:
            items.append(
                ExperienceItem(
                    "Demanda",
                    f"{snapshot.demand_key} · {snapshot.subject}",
                    snapshot.stage,
                    f"/governance/traceability/{snapshot.demand_key}",
                    snapshot.current_owner,
                    snapshot.stage,
                )
            )
        for task in spec.get("tasks", []):
            items.append(
                ExperienceItem(
                    "Tarefa",
                    f"{task['key']} · {task['subject']}",
                    task["status"],
                    "/projects/sema?tab=sprint",
                    task.get("assignee", ""),
                    task["status"],
                )
            )
        for artifact in spec.get("engineering", {}).get("artifacts", []):
            items.append(
                ExperienceItem(
                    "Requisito",
                    f"{artifact['id']} · {artifact['text']}",
                    artifact["kind"],
                    "/projects/sema?tab=engineering",
                )
            )
        for user in spec.get("users", []):
            name = f"{user['firstname']} {user['lastname']}"
            items.append(ExperienceItem("Pessoa", name, user["role"], "/projects/sema?tab=team"))
        items.append(
            ExperienceItem(
                "Sistema",
                "SGLA · Sistema de Gestão de Licenciamento Ambiental",
                "SEMA",
                "/projects/sema",
            )
        )
        return items

    def search(
        self, query: str, spec: dict[str, object], snapshots: list[GovernanceSnapshot]
    ) -> list[ExperienceItem]:
        needle = query.casefold().strip()
        if not needle:
            return self.search_index(spec, snapshots)[:8]
        matches = [
            item
            for item in self.search_index(spec, snapshots)
            if needle in f"{item.kind} {item.title} {item.subtitle} {item.owner}".casefold()
        ]
        matches.sort(
            key=lambda item: (
                0
                if needle in item.title.casefold()
                else 1
                if needle in item.subtitle.casefold()
                else 2,
                item.kind,
                item.title,
            )
        )
        return matches[:50]

    def my_work(self, snapshots: list[GovernanceSnapshot], owner: str) -> dict[str, object]:
        owned = [item for item in snapshots if owner.casefold() in item.current_owner.casefold()]
        return {
            "owner": owner,
            "assigned": owned,
            "decisions": [
                item
                for item in snapshots
                if any("decisão" in gate.state.value.lower() for gate in item.gates)
            ],
            "checklists": [
                item
                for item in owned
                if any("Checklist" in pending.kind for pending in item.pending)
            ],
            "blocked": [
                item
                for item in snapshots
                if any(gate.state.value == "Bloqueado" for gate in item.gates)
            ],
            "validations": [item for item in snapshots if "Validação" in item.stage],
            "homologations": [item for item in snapshots if "Homologação" in item.stage],
        }

    def activities(self, snapshots: list[GovernanceSnapshot]) -> list[ExperienceItem]:
        rows: list[ExperienceItem] = []
        for snapshot in snapshots:
            rows.append(
                ExperienceItem(
                    "Status",
                    snapshot.subject,
                    snapshot.stage,
                    f"/governance/traceability/{snapshot.demand_key}",
                    snapshot.current_owner,
                    snapshot.stage,
                )
            )
            for event in snapshot.timeline[-2:]:
                rows.append(
                    ExperienceItem(
                        "Atividade",
                        event,
                        snapshot.demand_key,
                        f"/governance/traceability/{snapshot.demand_key}",
                    )
                )
        return rows

    def notifications(self, snapshots: list[GovernanceSnapshot]) -> list[ExperienceItem]:
        rows = []
        for snapshot in snapshots:
            for pending in snapshot.pending:
                rows.append(
                    ExperienceItem(
                        pending.kind,
                        pending.description,
                        pending.suggested_action,
                        f"/governance/traceability/{snapshot.demand_key}",
                        pending.expected_owner,
                        pending.severity,
                    )
                )
        return rows
