"""Diagnóstico declarativo da cobertura PDS frente aos statuses do Redmine."""

from dataclasses import dataclass
from pathlib import Path

from app.infrastructure.parsers import parse_yaml_file
from app.modules.redmine.application.models import IssueStatus


@dataclass(frozen=True)
class PdsWorkflowDiagnostic:
    macro_configured: int
    macro_total: int
    auxiliary_configured: int
    auxiliary_total: int
    gates_implemented: int
    gates_total: int
    mapped_statuses: int
    unmapped_states: tuple[str, ...]


class PdsDiagnosticService:
    """Não altera o Redmine; apenas confronta YAML e catálogo atual."""

    _AUXILIARY = {
        "Em Complementação",
        "Em Correção",
        "Bloqueada",
        "Suspensa",
        "Rejeitada",
        "Cancelada",
        "Duplicada",
    }

    def evaluate(self, statuses: list[IssueStatus]) -> PdsWorkflowDiagnostic:
        document = parse_yaml_file(Path("configs/sema/pds_workflow.yaml"))
        states = document.get("spec", {}).get("states", {}) if isinstance(document, dict) else {}
        names = {status.name for status in statuses}
        mapped = {
            state
            for state, aliases in states.items()
            if isinstance(aliases, list) and any(alias in names for alias in aliases)
        }
        macro_states = set(states) - self._AUXILIARY
        gate_document = parse_yaml_file(Path("configs/sema/pds_gates.yaml"))
        gates = (
            gate_document.get("spec", {}).get("gates", {})
            if isinstance(gate_document, dict)
            else {}
        )
        return PdsWorkflowDiagnostic(
            macro_configured=len(mapped & macro_states),
            macro_total=len(macro_states),
            auxiliary_configured=len(mapped & self._AUXILIARY),
            auxiliary_total=len(self._AUXILIARY),
            gates_implemented=len(gates) if isinstance(gates, dict) else 0,
            gates_total=8,
            mapped_statuses=len(mapped),
            unmapped_states=tuple(sorted(set(states) - mapped)),
        )
