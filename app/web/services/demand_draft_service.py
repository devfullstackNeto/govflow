from __future__ import annotations

import json
import os
import sqlite3
import uuid
from contextlib import closing, contextmanager
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path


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
        with self._mutation():
            records = self._read(strict=True)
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
        with self._mutation():
            records = self._read(strict=True)
            record = records.get(draft_id)
            if not record or record.get("owner") != owner:
                return False
            del records[draft_id]
            self._write(records)
        return True

    @contextmanager
    def _mutation(self):
        self._path.parent.mkdir(parents=True, exist_ok=True)
        lock_path = self._path.with_suffix(".lock.sqlite3")
        with closing(sqlite3.connect(lock_path, timeout=5)) as lock, lock:
            lock.execute("BEGIN IMMEDIATE")
            yield

    def _read(self, *, strict: bool = False) -> dict[str, dict[str, object]]:
        try:
            value = json.loads(self._path.read_text(encoding="utf-8"))
            if not isinstance(value, dict):
                raise ValueError("Rascunhos em formato inválido.")
        except FileNotFoundError:
            return {}
        except (OSError, ValueError):
            if strict:
                raise
            return {}
        return value

    def _write(self, records: dict[str, dict[str, object]]) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self._path.with_suffix(".tmp")
        with temporary.open("w", encoding="utf-8") as output:
            json.dump(records, output, ensure_ascii=False, indent=2)
            output.flush()
            os.fsync(output.fileno())
        os.replace(temporary, self._path)
