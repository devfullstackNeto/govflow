"""Transforma status e journals do Redmine em acompanhamento institucional."""

from dataclasses import dataclass

MAIN_FLOW = (
    "Nova",
    "Em Triagem",
    "Em Análise",
    "Priorizada",
    "Planejada",
    "Em Execução",
    "Em Validação Técnica",
    "Em Homologação",
    "Implantada",
    "Encerrada",
)
EXCEPTIONAL_STATUSES = {"Em Correção", "Rejeitada", "Cancelada"}


@dataclass(frozen=True)
class WorkflowStep:
    name: str
    state: str


@dataclass(frozen=True)
class WorkflowEvent:
    old_status: str
    new_status: str
    created_at: str
    user: str


@dataclass(frozen=True)
class WorkflowProgress:
    current_status: str
    steps: list[WorkflowStep]
    events: list[WorkflowEvent]
    recognized: bool


class WorkflowProgressService:
    """Serviço puro, sem FastAPI ou acesso direto ao Redmine."""

    def build(self, issue: object, statuses: list[object]) -> WorkflowProgress:
        current_status = self._name(self._value(issue, "status"))
        current_index = MAIN_FLOW.index(current_status) if current_status in MAIN_FLOW else None
        steps = [
            WorkflowStep(
                name,
                "completed"
                if current_index is not None and index < current_index
                else "current"
                if index == current_index
                else "future",
            )
            for index, name in enumerate(MAIN_FLOW)
        ]
        names_by_id = {
            str(self._value(status, "id")): self._value(status, "name") for status in statuses
        }
        return WorkflowProgress(
            current_status=current_status,
            steps=steps,
            events=self._events(self._value(issue, "journals") or [], names_by_id),
            recognized=current_status in MAIN_FLOW or current_status in EXCEPTIONAL_STATUSES,
        )

    def _events(
        self,
        journals: list[object],
        names_by_id: dict[str, object | None],
    ) -> list[WorkflowEvent]:
        events: list[WorkflowEvent] = []
        for journal in journals:
            for detail in self._value(journal, "details") or []:
                is_status_change = (
                    self._value(detail, "property") == "attr"
                    and self._value(detail, "name") == "status_id"
                )
                if not is_status_change:
                    continue
                old_status = self._status_name(self._value(detail, "old_value"), names_by_id)
                new_status = self._status_name(self._value(detail, "new_value"), names_by_id)
                events.append(
                    WorkflowEvent(
                        old_status=old_status,
                        new_status=new_status,
                        created_at=str(self._value(journal, "created_on") or "Indisponível"),
                        user=self._name(self._value(journal, "user")),
                    )
                )
        return events

    @staticmethod
    def _status_name(value: object | None, names_by_id: dict[str, object | None]) -> str:
        return str(names_by_id.get(str(value)) or "Status não informado")

    @staticmethod
    def _value(item: object, name: str) -> object | None:
        return item.get(name) if isinstance(item, dict) else getattr(item, name, None)

    def _name(self, item: object | None) -> str:
        return str(self._value(item, "name") or "Não informado")
