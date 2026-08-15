"""Telemetria mínima do processo, sem persistir cópias de issues ou segredos."""

from dataclasses import dataclass
from datetime import UTC, datetime


@dataclass(frozen=True)
class RedmineOperationSnapshot:
    last_write: str | None
    last_read: str | None
    last_error: str | None


class RedmineOperationalDiagnostics:
    """Mantém somente metadados sanitizados da última interação deste processo."""

    def __init__(self) -> None:
        self._last_write: str | None = None
        self._last_read: str | None = None
        self._last_error: str | None = None

    def record_write(self, issue_id: int, user: str, action: str) -> None:
        self._last_write = self._event(f"issue={issue_id} user={user} action={action}")

    def record_read(self, issue_id: int) -> None:
        self._last_read = self._event(f"issue={issue_id}")

    def record_error(self, error: Exception) -> None:
        self._last_error = self._event(f"type={type(error).__name__}")

    def snapshot(self) -> RedmineOperationSnapshot:
        return RedmineOperationSnapshot(self._last_write, self._last_read, self._last_error)

    @staticmethod
    def _event(detail: str) -> str:
        timestamp = datetime.now(UTC).isoformat(timespec="seconds")
        return f"{timestamp} {detail}"


operational_diagnostics = RedmineOperationalDiagnostics()
