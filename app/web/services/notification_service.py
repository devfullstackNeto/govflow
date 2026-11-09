"""Central de notificações baseada exclusivamente no Redmine confirmado."""

from __future__ import annotations

import logging
import threading
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path

import httpx
from starlette.exceptions import HTTPException

from app.modules.identity import CurrentUser
from app.modules.redmine.application.issue_classification_service import (
    IssueClassification,
    IssueClassificationService,
)
from app.web.services.notification_projection import NotificationProjection
from app.web.services.notification_store import Notification, NotificationStore

LOGGER = logging.getLogger(__name__)


class NotificationService:
    """Materializa eventos do Redmine e mantém apenas o controle de leitura local."""

    _scan_lock = threading.Lock()
    _last_scan: dict[tuple[str, str], float] = {}

    def __init__(self, path: Path) -> None:
        self.store = NotificationStore(path)
        self.projection = NotificationProjection()

    @staticmethod
    def recipient_key(user: CurrentUser) -> str | None:
        if not user.authenticated:
            return None
        if user.demo:
            return f"demo:{user.role.value}"
        return f"user:{user.redmine_user_id}" if user.redmine_user_id else None

    def sync_issue(self, reader: object, issue: object, *, demo: bool) -> int:
        if IssueClassificationService().classify(issue) is not IssueClassification.PDS:
            return 0
        project = getattr(issue, "project", None) or {}
        project_id = int(project.get("id") or 0)
        if not project_id:
            return 0
        statuses = reader.statuses()
        memberships = reader.project_memberships(project_id)
        items = self.projection.from_issue(issue, statuses, memberships, demo=demo)
        if not items:
            self.store.deactivate_issue(int(issue.id), demo=demo)
            return 0
        return self.store.add(list(items))

    def refresh_recent(self, reader: object | None, user: CurrentUser) -> int:
        key = self.recipient_key(user)
        if reader is None or key is None:
            return 0
        cache_key = (str(self.store.path.resolve()), key)
        now = time.monotonic()
        with self._scan_lock:
            if now - self._last_scan.get(cache_key, 0) < 90:
                return 0
            self._last_scan[cache_key] = now
        inserted = 0
        try:
            project_ids = (None,) if user.demo else tuple(sorted(user.project_ids))
            for project_id in project_ids:
                page = reader.issues_page(
                    limit=50 if user.demo else 15,
                    offset=0,
                    project_id=project_id,
                    status_id="*",
                    sort="updated_on:desc",
                )
                for summary in page.issues:
                    try:
                        issue = reader.issue(int(summary.id))
                        inserted += self.sync_issue(reader, issue, demo=user.demo)
                    except (
                        AttributeError,
                        KeyError,
                        TypeError,
                        ValueError,
                        OSError,
                        httpx.HTTPError,
                        HTTPException,
                    ) as error:
                        LOGGER.warning(
                            "Notificação ignorada para issue=%s: %s",
                            getattr(summary, "id", "?"),
                            type(error).__name__,
                        )
        except (AttributeError, KeyError, TypeError, ValueError, OSError, httpx.HTTPError) as error:
            LOGGER.warning("Consulta de notificações indisponível: %s", type(error).__name__)
        return inserted

    def list_for(
        self,
        user: CurrentUser,
        *,
        unread_only: bool = False,
        kind: str | None = None,
        project_id: int | None = None,
        severity: str | None = None,
        period_days: int | None = None,
        limit: int = 200,
    ) -> tuple[Notification, ...]:
        key = self.recipient_key(user)
        if key is None:
            return ()
        if not user.demo and project_id is not None and project_id not in user.project_ids:
            return ()
        since = (
            (datetime.now(UTC) - timedelta(days=period_days)).isoformat()
            if period_days is not None
            else None
        )
        rows = self.store.list_for(
            key,
            unread_only=unread_only,
            kind=kind,
            project_id=project_id,
            project_ids=None if user.demo else user.project_ids,
            severity=severity,
            since=since,
            limit=limit,
        )
        return rows

    def unread_count(self, user: CurrentUser) -> int:
        key = self.recipient_key(user)
        return self.store.unread_count(key, None if user.demo else user.project_ids) if key else 0

    def mark_read(self, user: CurrentUser, notification_id: int) -> bool:
        item = self.get_for(user, notification_id)
        key = self.recipient_key(user)
        if item is None or key is None:
            return False
        return self.store.mark_read(notification_id, key, datetime.now(UTC).isoformat())

    def get_for(self, user: CurrentUser, notification_id: int) -> Notification | None:
        key = self.recipient_key(user)
        if key is None:
            return None
        item = self.store.get(notification_id, key)
        if item is None or (not user.demo and item.project_id not in user.project_ids):
            return None
        return item

    def mark_all_read(self, user: CurrentUser) -> int:
        key = self.recipient_key(user)
        if key is None:
            return 0
        return self.store.mark_all_read(
            key,
            datetime.now(UTC).isoformat(),
            None if user.demo else user.project_ids,
        )
