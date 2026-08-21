from app.modules.redmine.application.models import IssueStatus
from app.modules.redmine.application.pds_diagnostic_service import PdsDiagnosticService


def test_pds_diagnostic_reports_mapped_and_pending_states() -> None:
    result = PdsDiagnosticService().evaluate(
        [IssueStatus(id=1, name="Nova"), IssueStatus(id=2, name="Em Correção")]
    )

    assert result.macro_configured == 1
    assert result.auxiliary_configured == 1
    assert result.gates_implemented == 8
    assert "Bloqueada" in result.unmapped_states
