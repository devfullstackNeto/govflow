"""Consolida o estado dos checklists institucionais retornados pelo Redmine."""

from dataclasses import dataclass

COMPLETE_VALUES = {"Conforme", "Não aplicável"}
CHECKLISTS = (
    ("VT", "Checklist de Validação Técnica"),
    ("H", "Checklist de Homologação"),
)


@dataclass(frozen=True)
class ChecklistProgress:
    title: str
    complete: bool
    completed_items: int
    total_items: int


class ChecklistProgressService:
    """Não altera a issue: apenas revela se a revisão humana está completa."""

    def build(
        self,
        available_fields: list[object],
        issue_fields: list[object],
    ) -> list[ChecklistProgress]:
        values = {
            self._value(field, "name"): self._value(field, "value")
            for field in issue_fields
        }
        result: list[ChecklistProgress] = []
        for prefix, title in CHECKLISTS:
            names = [
                str(self._value(field, "name"))
                for field in available_fields
                if str(self._value(field, "name") or "").startswith(prefix)
                and str(self._value(field, "name") or "")[len(prefix) : len(prefix) + 2].isdigit()
            ]
            completed = sum(str(values.get(name) or "") in COMPLETE_VALUES for name in names)
            result.append(
                ChecklistProgress(
                    title=title,
                    complete=bool(names) and completed == len(names),
                    completed_items=completed,
                    total_items=len(names),
                )
            )
        return result

    @staticmethod
    def _value(item: object, name: str) -> object | None:
        return item.get(name) if isinstance(item, dict) else getattr(item, name, None)
