from dataclasses import dataclass, field
from enum import StrEnum


class GateState(StrEnum):
    RELEASED = "Liberado"
    PENDING = "Pendente"
    BLOCKED = "Bloqueado"
    HUMAN_DECISION = "Requer decisão humana"


@dataclass(frozen=True)
class PendingItem:
    kind: str
    severity: str
    description: str
    expected_owner: str
    suggested_action: str


@dataclass(frozen=True)
class GovernanceGate:
    name: str
    state: GateState
    pending: tuple[PendingItem, ...]
    owner: str
    required_action: str


@dataclass(frozen=True)
class TraceabilityRow:
    origin: str
    relation: str
    destination: str
    state: str


@dataclass(frozen=True)
class TraceabilityCoverage:
    total: int
    linked: int

    @property
    def percentage(self) -> int:
        return round(self.linked * 100 / self.total) if self.total else 0


@dataclass(frozen=True)
class GovernanceSnapshot:
    demand_key: str
    subject: str
    stage: str
    current_owner: str
    current_role: str
    next_owner: str
    next_role: str
    next_action: str
    pending: tuple[PendingItem, ...]
    gates: tuple[GovernanceGate, ...]
    traceability: tuple[TraceabilityRow, ...]
    coverage: TraceabilityCoverage
    open_tasks: int
    completed_tasks: int
    engineering_artifacts: int
    evidences: int
    observed_times: dict[str, str] = field(default_factory=dict)
    timeline: tuple[str, ...] = field(default_factory=tuple)


@dataclass(frozen=True)
class Inconsistency:
    kind: str
    demand_key: str
    severity: str
    description: str
    recommended_action: str
