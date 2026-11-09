"""Projeção local de eventos Redmine e estado de leitura por destinatário."""

from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Notification:
    id: int | None
    event_key: str
    recipient_key: str
    recipient_name: str
    kind: str
    title: str
    message: str
    issue_id: int
    project_id: int
    project: str
    occurred_at: str
    severity: str
    url: str
    suggested_action: str
    source: str
    read_at: str | None = None
    active: bool = True


class NotificationStore:
    """Persiste a projeção idempotente; Redmine continua fonte dos eventos."""

    def __init__(self, path: Path) -> None:
        self.path = path
        path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as db:
            db.execute(
                """CREATE TABLE IF NOT EXISTS notifications (
                    id INTEGER PRIMARY KEY,
                    event_key TEXT NOT NULL,
                    recipient_key TEXT NOT NULL,
                    recipient_name TEXT NOT NULL,
                    kind TEXT NOT NULL,
                    title TEXT NOT NULL,
                    message TEXT NOT NULL,
                    issue_id INTEGER NOT NULL,
                    project_id INTEGER NOT NULL,
                    project TEXT NOT NULL,
                    occurred_at TEXT NOT NULL,
                    severity TEXT NOT NULL,
                    url TEXT NOT NULL,
                    suggested_action TEXT NOT NULL,
                    source TEXT NOT NULL,
                    read_at TEXT,
                    active INTEGER NOT NULL DEFAULT 1,
                    UNIQUE(event_key, recipient_key)
                )"""
            )
            columns = {row[1] for row in db.execute("PRAGMA table_info(notifications)")}
            if "active" not in columns:
                db.execute("BEGIN IMMEDIATE")
                columns = {row[1] for row in db.execute("PRAGMA table_info(notifications)")}
                if "active" not in columns:
                    db.execute(
                        "ALTER TABLE notifications ADD COLUMN active INTEGER NOT NULL DEFAULT 1"
                    )
            db.execute(
                "CREATE INDEX IF NOT EXISTS notification_recipient "
                "ON notifications(recipient_key, read_at, occurred_at)"
            )

    def add(self, notifications: list[Notification]) -> int:
        if not notifications:
            return 0
        with self._connect() as db:
            issue_ids = sorted({item.issue_id for item in notifications})
            placeholders = ",".join("?" for _ in issue_ids)
            namespace = "demo:%" if notifications[0].recipient_key.startswith("demo:") else "user:%"
            before = db.execute("SELECT COUNT(*) FROM notifications").fetchone()[0]
            db.execute(
                f"UPDATE notifications SET active = 0 WHERE issue_id IN ({placeholders}) "
                "AND recipient_key LIKE ? AND event_key NOT LIKE 'inactivity:%'",
                [*issue_ids, namespace],
            )
            db.executemany(
                """INSERT OR IGNORE INTO notifications
                (event_key, recipient_key, recipient_name, kind, title, message, issue_id,
                 project_id, project, occurred_at, severity, url,
                 suggested_action, source, read_at, active)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, NULL, ?)
                ON CONFLICT(event_key, recipient_key) DO UPDATE SET active = excluded.active""",
                [
                    (
                        item.event_key,
                        item.recipient_key,
                        item.recipient_name,
                        item.kind,
                        item.title,
                        item.message,
                        item.issue_id,
                        item.project_id,
                        item.project,
                        item.occurred_at,
                        item.severity,
                        item.url,
                        item.suggested_action,
                        item.source,
                        int(item.active),
                    )
                    for item in notifications
                ],
            )
            after = db.execute("SELECT COUNT(*) FROM notifications").fetchone()[0]
            return after - before

    def deactivate_issue(self, issue_id: int, *, demo: bool) -> None:
        namespace = "demo:%" if demo else "user:%"
        with self._connect() as db:
            db.execute(
                "UPDATE notifications SET active = 0 WHERE issue_id = ? "
                "AND recipient_key LIKE ? AND event_key NOT LIKE 'inactivity:%'",
                (issue_id, namespace),
            )

    def list_for(
        self,
        recipient_key: str,
        *,
        unread_only: bool = False,
        kind: str | None = None,
        project_id: int | None = None,
        project_ids: frozenset[int] | None = None,
        severity: str | None = None,
        since: str | None = None,
        limit: int = 200,
    ) -> tuple[Notification, ...]:
        conditions = ["recipient_key = ?"]
        values: list[object] = [recipient_key]
        if project_ids is not None:
            if not project_ids:
                return ()
            conditions.append("project_id IN (" + ",".join("?" for _ in project_ids) + ")")
            values.extend(sorted(project_ids))
        for active, condition, value in (
            (unread_only, "read_at IS NULL AND active = 1", None),
            (bool(kind), "kind = ?", kind),
            (project_id is not None, "project_id = ?", project_id),
            (bool(severity), "severity = ?", severity),
            (bool(since), "julianday(occurred_at) >= julianday(?)", since),
        ):
            if active:
                conditions.append(condition)
                if value is not None:
                    values.append(value)
        query = (
            "SELECT * FROM notifications WHERE "
            + " AND ".join(conditions)
            + " ORDER BY julianday(occurred_at) DESC, id DESC LIMIT ?"
        )
        values.append(limit)
        with self._connect() as db:
            return tuple(self._from_row(row) for row in db.execute(query, values))

    def unread_count(self, recipient_key: str, project_ids: frozenset[int] | None = None) -> int:
        if project_ids is not None and not project_ids:
            return 0
        scope = ""
        values: list[object] = [recipient_key]
        if project_ids is not None:
            scope = " AND project_id IN (" + ",".join("?" for _ in project_ids) + ")"
            values.extend(sorted(project_ids))
        with self._connect() as db:
            row = db.execute(
                "SELECT COUNT(*) FROM notifications WHERE recipient_key = ? "
                "AND read_at IS NULL AND active = 1" + scope,
                values,
            ).fetchone()
            return int(row[0])

    def mark_read(self, notification_id: int, recipient_key: str, when: str) -> bool:
        with self._connect() as db:
            cursor = db.execute(
                "UPDATE notifications SET read_at = COALESCE(read_at, ?) "
                "WHERE id = ? AND recipient_key = ?",
                (when, notification_id, recipient_key),
            )
            return cursor.rowcount > 0

    def mark_all_read(
        self,
        recipient_key: str,
        when: str,
        project_ids: frozenset[int] | None = None,
    ) -> int:
        if project_ids is not None and not project_ids:
            return 0
        scope = ""
        values: list[object] = [when, recipient_key]
        if project_ids is not None:
            scope = " AND project_id IN (" + ",".join("?" for _ in project_ids) + ")"
            values.extend(sorted(project_ids))
        with self._connect() as db:
            cursor = db.execute(
                "UPDATE notifications SET read_at = ? "
                "WHERE recipient_key = ? AND read_at IS NULL AND active = 1" + scope,
                values,
            )
            return cursor.rowcount

    def get(self, notification_id: int, recipient_key: str) -> Notification | None:
        with self._connect() as db:
            row = db.execute(
                "SELECT * FROM notifications WHERE id = ? AND recipient_key = ?",
                (notification_id, recipient_key),
            ).fetchone()
            return self._from_row(row) if row is not None else None

    @contextmanager
    def _connect(self):
        db = sqlite3.connect(self.path, timeout=5)
        db.row_factory = sqlite3.Row
        try:
            yield db
            db.commit()
        finally:
            db.close()

    @staticmethod
    def _from_row(row: sqlite3.Row) -> Notification:
        return Notification(**dict(row))
