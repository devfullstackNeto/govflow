"""Origem auditável do estado transversal Suspensa."""

from __future__ import annotations

from dataclasses import dataclass

from app.modules.redmine.application.models import Issue, IssueStatus


@dataclass(frozen=True)
class SuspensionContext:
    origin_state: str
    origin_status: str
    reason: str
    created_at: str
    author: str
    responsible: str


class SuspensionService:
    """Lê o último ingresso em Suspensa, sem persistência paralela."""

    ORIGINS = {
        "Em Análise": "Em Análise / Refinamento",
        "Priorizada": "Priorizada / Backlog",
        "Planejada": "Planejada / Autorizada",
    }

    def current(self, issue: Issue, statuses: list[IssueStatus]) -> SuspensionContext | None:
        if self._name(self._value(issue, "status")) != "Suspensa":
            return None
        names_by_id = {str(status.id): status.name for status in statuses}
        for journal in reversed(self._value(issue, "journals") or []):
            for detail in self._value(journal, "details") or []:
                if (
                    self._value(detail, "property") != "attr"
                    or self._value(detail, "name") != "status_id"
                    or names_by_id.get(str(self._value(detail, "new_value"))) != "Suspensa"
                ):
                    continue
                origin_status = names_by_id.get(str(self._value(detail, "old_value")), "")
                origin_state = self.ORIGINS.get(origin_status)
                if not origin_state:
                    return None
                notes = str(self._value(journal, "notes") or "")
                return SuspensionContext(
                    origin_state=origin_state,
                    origin_status=origin_status,
                    reason=self._note_value(notes, "Motivo da suspensão") or "Não informado",
                    created_at=str(self._value(journal, "created_on") or "Não confirmado"),
                    author=self._name(self._value(journal, "user")),
                    responsible=self._note_value(notes, "Responsável atual")
                    or self._name(self._value(issue, "assigned_to")),
                )
        return None

    @staticmethod
    def _note_value(notes: str, label: str) -> str | None:
        prefix = f"{label}:"
        return next(
            (
                line.removeprefix(prefix).strip()
                for line in notes.splitlines()
                if line.startswith(prefix)
            ),
            None,
        )

    @staticmethod
    def _value(item: object | None, name: str) -> object | None:
        return item.get(name) if isinstance(item, dict) else getattr(item, name, None)

    @classmethod
    def _name(cls, item: object | None) -> str:
        return str(cls._value(item, "name") or "Não informado")
