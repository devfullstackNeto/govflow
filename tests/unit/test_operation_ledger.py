from app.web.services.operation_ledger import OperationLedger


def test_reservation_blocks_retries_and_recovers_confirmed_issue(tmp_path) -> None:
    path = tmp_path / "operations.sqlite3"
    first = OperationLedger(path)
    second = OperationLedger(path)

    assert first.reserve("owner:request") == (True, None)
    assert second.reserve("owner:request") == (False, None)
    first.complete("owner:request", 17011)
    assert second.reserve("owner:request") == (False, 17011)


def test_known_precreation_failure_can_release_reservation(tmp_path) -> None:
    ledger = OperationLedger(tmp_path / "operations.sqlite3")
    assert ledger.reserve("owner:request") == (True, None)
    ledger.release("owner:request")
    assert ledger.reserve("owner:request") == (True, None)
