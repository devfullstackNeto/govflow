"""Reserva durável para impedir recriação após reenvio incerto do navegador."""

from __future__ import annotations

import sqlite3
from contextlib import closing
from pathlib import Path

SUBMISSIONS = "CREATE TABLE IF NOT EXISTS operations (key TEXT PRIMARY KEY, issue_id INTEGER)"
COMMANDS = (
    "CREATE TABLE IF NOT EXISTS issue_commands "
    "(issue_id INTEGER PRIMARY KEY, started TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)"
)


class OperationLedger:
    def __init__(self, path: Path = Path(".govflow/operations.sqlite3")) -> None:
        self.path = path

    def initialize(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(self.path, timeout=5)) as database, database:
            database.execute(SUBMISSIONS)
            database.execute(COMMANDS)

    def reserve(self, key: str) -> tuple[bool, int | None]:
        """Retorna se a reserva é nova e o ID já confirmado, quando existir."""

        self.path.parent.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(self.path, timeout=10)) as database, database:
            database.execute(SUBMISSIONS)
            cursor = database.execute(
                "INSERT OR IGNORE INTO operations (key, issue_id) VALUES (?, NULL)", (key,)
            )
            if cursor.rowcount:
                return True, None
            row = database.execute(
                "SELECT issue_id FROM operations WHERE key = ?", (key,)
            ).fetchone()
            return False, row[0] if row else None

    def complete(self, key: str, issue_id: int) -> None:
        with closing(sqlite3.connect(self.path, timeout=10)) as database, database:
            database.execute(
                "UPDATE operations SET issue_id = ? WHERE key = ? AND issue_id IS NULL",
                (issue_id, key),
            )

    def release(self, key: str) -> None:
        """Libera apenas erros conhecidos antes da criação da issue."""

        with closing(sqlite3.connect(self.path, timeout=10)) as database, database:
            database.execute(
                "DELETE FROM operations WHERE key = ? AND issue_id IS NULL", (key,)
            )

    def claim_issue(self, issue_id: int) -> bool:
        """Reserve a mutation across processes sharing this local database."""
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(self.path, timeout=2)) as database, database:
            database.execute(COMMANDS)
            return bool(database.execute(
                "INSERT OR IGNORE INTO issue_commands(issue_id) VALUES (?)", (issue_id,),
            ).rowcount)

    def release_issue(self, issue_id: int) -> None:
        with closing(sqlite3.connect(self.path, timeout=2)) as database, database:
            database.execute("DELETE FROM issue_commands WHERE issue_id=?", (issue_id,))
