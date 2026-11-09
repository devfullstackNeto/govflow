from __future__ import annotations

import json
import os
import uuid
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path
from threading import Lock


@dataclass(frozen=True)
class DemandDraft:
    id: str
    owner: str
    title: str
    current_step: int
    values: dict[str, str]
    created_at: str
    updated_at: str


class DemandDraftService:
    """Persistência local de rascunhos; nunca acessa ou cria dados no Redmine."""

    _lock = Lock()

    def __init__(self, path: Path = Path(".govflow/demand-drafts.json")) -> None:
        self._path = path

    def save(
        self,
        *,
        owner: str,
        values: dict[str, object],
        current_step: int,
        draft_id: str | None = None,
    ) -> DemandDraft:
        safe_values = {
            str(key): str(value)
            for key, value in values.items()
            if isinstance(value, (str, int, float, bool)) and key != "evidence_files"
        }
        now = datetime.now(UTC).isoformat()
        identifier = draft_id or uuid.uuid4().hex
        with self._lock:
            records = self._read()
            existing = records.get(identifier)
            if existing and existing.get("owner") != owner:
                raise PermissionError("O rascunho pertence a outro usuário.")
            draft = DemandDraft(
                id=identifier,
                owner=owner,
                title=safe_values.get("title") or "Rascunho sem título",
                current_step=max(0, int(current_step)),
                values=safe_values,
                created_at=str(existing.get("created_at")) if existing else now,
                updated_at=now,
            )
            records[identifier] = asdict(draft)
            self._write(records)
        return draft

    def list_for(self, owner: str) -> tuple[DemandDraft, ...]:
        records = [
            DemandDraft(**record)
            for record in self._read().values()
            if record.get("owner") == owner
        ]
        return tuple(sorted(records, key=lambda item: item.updated_at, reverse=True))

    def get(self, draft_id: str, owner: str) -> DemandDraft | None:
        record = self._read().get(draft_id)
        if not record or record.get("owner") != owner:
            return None
        return DemandDraft(**record)

    def delete(self, draft_id: str, owner: str) -> bool:
        with self._lock:
            records = self._read()
            record = records.get(draft_id)
            if not record or record.get("owner") != owner:
                return False
            del records[draft_id]
            self._write(records)
        return True

    def _read(self) -> dict[str, dict[str, object]]:
        if not self._path.exists():
            return {}
        try:
            value = json.loads(self._path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return {}
        return value if isinstance(value, dict) else {}

    def _write(self, records: dict[str, dict[str, object]]) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self._path.with_suffix(".tmp")
        temporary.write_text(
            json.dumps(records, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        os.replace(temporary, self._path)
