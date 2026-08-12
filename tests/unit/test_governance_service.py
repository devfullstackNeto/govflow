from pathlib import Path

from app.infrastructure.parsers import parse_yaml_file
from app.modules.governance.domain import GateState
from app.modules.governance.service import GovernanceService


def _service() -> GovernanceService:
    spec = parse_yaml_file(Path("configs/sema/demo/golden_path.yaml"))["spec"]
    return GovernanceService(spec)


def test_released_gates_and_traceability_use_declared_relations() -> None:
    snapshot = _service().snapshot("DEM-SGLA-001")

    assert all(gate.state == GateState.RELEASED for gate in snapshot.gates)
    assert snapshot.coverage.total == 5
    assert snapshot.coverage.linked == 4
    assert snapshot.coverage.percentage == 80
    assert any(row.destination == "TASK-SGLA-002" for row in snapshot.traceability)
    assert snapshot.open_tasks == 0
    assert snapshot.completed_tasks == 8


def test_pending_and_blocked_gate_are_derived_from_profile() -> None:
    snapshot = _service().snapshot("DEM-SGLA-005")

    assert snapshot.gates[0].state == GateState.BLOCKED
    assert {item.kind for item in snapshot.pending} >= {"checklist", "rastreabilidade"}
    assert snapshot.current_owner == "Fernanda Costa"
    assert snapshot.next_owner == "Gabriela Santos"


def test_inconsistencies_and_indicators_are_not_fabricated() -> None:
    service = _service()
    inconsistencies = service.inconsistencies()
    indicators = service.indicators()

    assert any(item.kind == "Responsável ausente" for item in inconsistencies)
    assert any(item.kind == "Requisito sem tarefa" for item in inconsistencies)
    assert indicators["by_stage"]["Encerrada"] == 1
    assert indicators["checklists_complete"].linked == 1
    assert indicators["checklists_complete"].total == 5


def test_observed_times_are_labeled_as_observations() -> None:
    snapshot = _service().snapshot("DEM-SGLA-001")

    assert snapshot.observed_times["Triagem"] == "2h"
    assert "sla" not in {key.casefold() for key in snapshot.observed_times}
    assert any("Engenharia" in event for event in snapshot.timeline)
    assert any("Homologação" in event for event in snapshot.timeline)
