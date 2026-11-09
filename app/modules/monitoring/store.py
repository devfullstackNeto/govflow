"""SQLite transactions shared with the existing Central de Notificações."""

import sqlite3
from contextlib import closing
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4
from zoneinfo import ZoneInfo

from app.modules.monitoring.policy import Policy
from app.web.services.notification_store import NotificationStore

SCHEMA = """
CREATE TABLE IF NOT EXISTS monitor_policy (
    revision INTEGER PRIMARY KEY, config TEXT NOT NULL, changed INTEGER NOT NULL,
    actor INTEGER, previous TEXT
);
CREATE TABLE IF NOT EXISTS monitor_cycle (
    singleton INTEGER PRIMARY KEY CHECK(singleton=1), token TEXT NOT NULL,
    started INTEGER NOT NULL, expires INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS monitor_runs (
    id TEXT PRIMARY KEY, started INTEGER NOT NULL, finished INTEGER,
    evaluated INTEGER DEFAULT 0, alerts INTEGER DEFAULT 0, errors INTEGER DEFAULT 0,
    status TEXT NOT NULL DEFAULT 'running'
);
CREATE TABLE IF NOT EXISTS monitor_run_project (
    run TEXT NOT NULL, project INTEGER NOT NULL, PRIMARY KEY(run, project)
);
CREATE TABLE IF NOT EXISTS monitor_cursor (
    project INTEGER PRIMARY KEY, position INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS monitor_issue (
    issue INTEGER PRIMARY KEY, project INTEGER NOT NULL, state TEXT NOT NULL,
    owner INTEGER NOT NULL, episode TEXT NOT NULL, last_action TEXT NOT NULL,
    age INTEGER NOT NULL, last_alert INTEGER, next_alert TEXT, level INTEGER NOT NULL,
    disposition TEXT NOT NULL, observed INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS monitor_event (
    key TEXT PRIMARY KEY, episode TEXT NOT NULL, issue INTEGER NOT NULL,
    project INTEGER NOT NULL, recipient INTEGER NOT NULL, stage INTEGER NOT NULL,
    revision INTEGER NOT NULL, kind TEXT NOT NULL, created INTEGER NOT NULL,
    internal INTEGER NOT NULL, email INTEGER NOT NULL, resolution TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS monitor_recipient_window ON monitor_event(recipient, created);
CREATE INDEX IF NOT EXISTS monitor_issue_episode ON monitor_event(issue, episode);
CREATE TABLE IF NOT EXISTS monitor_outbox (
    key TEXT PRIMARY KEY REFERENCES monitor_event(key), status TEXT NOT NULL,
    attempts INTEGER NOT NULL DEFAULT 0, due INTEGER NOT NULL, updated INTEGER NOT NULL,
    token TEXT, expires INTEGER, error TEXT
);
CREATE INDEX IF NOT EXISTS monitor_outbox_due ON monitor_outbox(status, due);
CREATE TABLE IF NOT EXISTS monitor_heartbeat (
    singleton INTEGER PRIMARY KEY CHECK(singleton=1), seen INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS monitor_attempt (
    key TEXT NOT NULL, number INTEGER NOT NULL, started INTEGER NOT NULL,
    result TEXT, finished INTEGER, PRIMARY KEY(key, number)
);
"""


@dataclass(frozen=True)
class Version:
    revision: int
    policy: Policy
    changed: int


@dataclass(frozen=True)
class Observation:
    issue: int
    project: int
    state: str
    owner: int
    episode: str
    last_action: str
    age: int
    next_alert: str | None
    disposition: str


@dataclass(frozen=True)
class Recipient:
    identifier: int
    kind: str
    email_status: str


class MonitorStore:
    def __init__(self, path: Path) -> None:
        self._central = NotificationStore(path)
        with self._central._connect() as db:
            db.executescript(SCHEMA)

    def heartbeat(self, now: int) -> None:
        with self._central._connect() as db:
            db.execute(
                "INSERT INTO monitor_heartbeat VALUES (1, ?) ON CONFLICT(singleton) "
                "DO UPDATE SET seen=MAX(seen, excluded.seen)", (now,),
            )

    @staticmethod
    def operational_status(path: Path, now: int, stale_after: int, overdue_after: int) -> str:
        if not path.is_file():
            return "not_initialized"
        try:
            with closing(sqlite3.connect(
                path.resolve().as_uri() + "?mode=ro", uri=True, timeout=0.25,
            )) as db:
                initialized = db.execute(
                    "SELECT 1 FROM sqlite_master WHERE type='table' AND name='monitor_heartbeat'"
                ).fetchone()
                if not initialized:
                    return "not_initialized"
                policy = db.execute(
                    "SELECT config FROM monitor_policy ORDER BY revision DESC LIMIT 1"
                ).fetchone()
                if not policy or not Policy.model_validate_json(policy[0]).enabled:
                    return "disabled"
                heartbeat = db.execute("SELECT seen FROM monitor_heartbeat").fetchone()
                if not heartbeat or not now - stale_after <= heartbeat[0] <= now + 5:
                    return "stale"
                pending = db.execute(
                    "SELECT 1 FROM monitor_outbox WHERE status='queued' AND due<? LIMIT 1",
                    (now - overdue_after,),
                ).fetchone()
                return "backlog" if pending else "up"
        except (sqlite3.Error, ValueError, OSError):
            return "unavailable"

    def policy(self) -> Version:
        with self._central._connect() as db:
            row = db.execute(
                "SELECT * FROM monitor_policy ORDER BY revision DESC LIMIT 1"
            ).fetchone()
        if row is None:
            return Version(0, Policy(), 0)
        return Version(row["revision"], Policy.model_validate_json(row["config"]), row["changed"])

    def save_policy(self, value: Policy, expected: int, actor: int, now: int) -> int:
        with self._central._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute(
                "SELECT * FROM monitor_policy ORDER BY revision DESC LIMIT 1"
            ).fetchone()
            revision = row["revision"] if row else 0
            if revision != expected:
                raise ValueError("A política mudou. Recarregue a página.")
            previous = row["config"] if row else Policy().model_dump_json()
            if row and Policy.model_validate_json(previous) == value:
                return revision
            db.execute(
                "INSERT INTO monitor_policy VALUES (?, ?, ?, ?, ?)",
                (revision + 1, value.model_dump_json(), now, actor, previous),
            )
            db.execute("UPDATE notifications SET active=0 WHERE event_key LIKE 'inactivity:%'")
            db.execute(
                "UPDATE monitor_outbox SET status='cancelled', error='policy_changed', updated=? "
                "WHERE status IN ('queued','leased')",
                (now,),
            )
            db.execute("UPDATE monitor_issue SET disposition='revalidar'")
        return revision + 1

    def start(self, now: int, interval: int, projects: tuple[int, ...]) -> str | None:
        token = uuid4().hex
        with self._central._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT * FROM monitor_cycle WHERE singleton=1").fetchone()
            if row and (row["expires"] > now or row["started"] + interval > now):
                return None
            db.execute(
                "UPDATE monitor_runs SET status='interrupted', finished=? WHERE status='running'",
                (now,),
            )
            db.execute(
                "INSERT OR REPLACE INTO monitor_cycle VALUES (1, ?, ?, ?)", (token, now, now + 300)
            )
            db.execute("INSERT INTO monitor_runs(id, started) VALUES (?, ?)", (token, now))
            db.executemany(
                "INSERT INTO monitor_run_project VALUES (?, ?)",
                [(token, project) for project in projects],
            )
        return token

    def finish(self, token: str, now: int, evaluated: int, alerts: int, errors: int) -> None:
        with self._central._connect() as db:
            db.execute(
                "UPDATE monitor_runs SET finished=?, evaluated=?, alerts=?, errors=?, status=? "
                "WHERE id=? AND status='running'",
                (now, evaluated, alerts, errors, "partial" if errors else "complete", token),
            )
            db.execute("UPDATE monitor_cycle SET expires=0 WHERE token=?", (token,))

    def cursor(self, project: int) -> int:
        with self._central._connect() as db:
            row = db.execute("SELECT position FROM monitor_cursor WHERE project=?", (project,))
            return next((item[0] for item in row), 0)

    def set_cursor(self, project: int, position: int) -> None:
        with self._central._connect() as db:
            db.execute("INSERT OR REPLACE INTO monitor_cursor VALUES (?, ?)", (project, position))

    def snapshot(self, issue: int):
        with self._central._connect() as db:
            return db.execute("SELECT * FROM monitor_issue WHERE issue=?", (issue,)).fetchone()

    @staticmethod
    def management_snapshot(path: Path, issue_ids):
        """Return observations for caller-authorized issues in one read snapshot."""
        if not issue_ids:
            return (), ()
        observations = []
        events = []
        with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as db:
            db.row_factory = sqlite3.Row
            db.execute("BEGIN")
            for offset in range(0, len(issue_ids), 500):
                batch = issue_ids[offset:offset + 500]
                marks = ",".join("?" for _ in batch)
                observations.extend(db.execute(
                    f"SELECT * FROM monitor_issue WHERE issue IN ({marks})", batch
                ))
                events.extend(db.execute(
                    "SELECT e.issue, e.project, e.episode, e.kind, o.status, COUNT(*) AS quantity "
                    "FROM monitor_event e JOIN monitor_issue i ON e.issue=i.issue "
                    "AND e.project=i.project AND e.episode=i.episode "
                    "LEFT JOIN monitor_outbox o ON o.key=e.key "
                    f"WHERE e.issue IN ({marks}) "
                    "GROUP BY e.issue, e.project, e.episode, e.kind, o.status", batch,
                ))
        return observations, events

    def observe(
        self,
        item: Observation,
        version: Version,
        now: int,
        expected_level: int,
        recipients: list[Recipient],
        token: str,
    ) -> int:
        with self._central._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            current = db.execute("SELECT MAX(revision) FROM monitor_policy").fetchone()[0] or 0
            lease = db.execute("SELECT token, expires FROM monitor_cycle").fetchone()
            if (
                current != version.revision
                or not lease
                or (lease["token"] != token or lease["expires"] <= now)
            ):
                return 0
            previous = db.execute(
                "SELECT * FROM monitor_issue WHERE issue=?", (item.issue,)
            ).fetchone()
            same = previous is not None and previous["episode"] == item.episode
            level = previous["level"] if same else 0
            last = previous["last_alert"] if same else None
            if not same:
                db.execute(
                    "UPDATE notifications SET active=0 WHERE issue_id=? "
                    "AND event_key LIKE 'inactivity:%'",
                    (item.issue,),
                )
                db.execute(
                    "UPDATE monitor_outbox SET status='cancelled', error='episode_changed', "
                    "updated=? WHERE status IN ('queued','leased') AND key IN "
                    "(SELECT key FROM monitor_event WHERE issue=?)",
                    (now, item.issue),
                )
            count = 0
            if recipients and level == expected_level:
                for recipient in recipients:
                    count += self._publish(db, item, version, recipient, level + 1, now)
                if count:
                    level += 1
                    last = now
            next_alert = item.next_alert
            if count and level >= version.policy.max_alerts:
                next_alert = None
            elif count:
                repeat = version.policy.rule(item.project, item.state)[1]
                next_alert = version.policy.due_date(datetime.fromtimestamp(now, UTC), repeat)
                next_alert = next_alert.isoformat()
            db.execute(
                "INSERT OR REPLACE INTO monitor_issue VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    item.issue,
                    item.project,
                    item.state,
                    item.owner,
                    item.episode,
                    item.last_action,
                    item.age,
                    last,
                    next_alert,
                    level,
                    item.disposition,
                    now,
                ),
            )
        return count

    @staticmethod
    def _publish(db, item, version, recipient, level, now) -> int:
        policy = version.policy
        if not policy.internal and not policy.email:
            return 0
        key = f"inactivity:{item.episode}:{level}:{recipient.identifier}:{recipient.kind}"
        zone = ZoneInfo(policy.timezone)
        start = datetime.fromtimestamp(now, zone).replace(hour=0, minute=0, second=0, microsecond=0)
        daily = db.execute(
            "SELECT COUNT(*) FROM monitor_event WHERE recipient=? AND created>=?",
            (recipient.identifier, int(start.timestamp())),
        ).fetchone()[0]
        if daily >= policy.recipient_daily_limit:
            return 0
        inserted = db.execute(
            "INSERT OR IGNORE INTO monitor_event VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                key,
                item.episode,
                item.issue,
                item.project,
                recipient.identifier,
                level,
                version.revision,
                recipient.kind,
                now,
                policy.internal,
                policy.email,
                recipient.email_status,
            ),
        ).rowcount
        if not inserted:
            return 0
        if policy.internal:
            title = {
                "inactivity": "Demanda sem movimentação",
                "inactivity_reminder": "Lembrete de inatividade",
                "inactivity_escalation": "Escalonamento por inatividade",
            }[recipient.kind]
            db.execute(
                """INSERT OR IGNORE INTO notifications (
                    event_key, recipient_key, recipient_name, kind, title, message, issue_id,
                    project_id, project, occurred_at, severity, url, suggested_action, source
                ) VALUES (?, ?, '', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    key,
                    f"user:{recipient.identifier}",
                    recipient.kind,
                    title,
                    f"Demanda #{item.issue} sem ação relevante no intervalo da política.",
                    item.issue,
                    item.project,
                    f"Projeto #{item.project}",
                    datetime.fromtimestamp(now, UTC).isoformat(),
                    "high" if recipient.kind == "inactivity_escalation" else "normal",
                    f"/demands/{item.issue}",
                    "Consultar demanda",
                    f"Monitor · política {version.revision}",
                ),
            )
        if policy.email:
            status = "queued" if recipient.email_status == "resolved" else "blocked"
            db.execute(
                "INSERT INTO monitor_outbox(key,status,due,updated,error) VALUES (?, ?, ?, ?, ?)",
                (key, status, now, now, None if status == "queued" else recipient.email_status),
            )
        return 1

    def claim(self, now: int):
        with self._central._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            db.execute(
                "UPDATE monitor_attempt SET result='uncertain', finished=? WHERE result IS NULL "
                "AND key IN (SELECT key FROM monitor_outbox WHERE status='sending' AND expires<=?)",
                (now, now),
            )
            db.execute(
                "UPDATE monitor_outbox SET status='uncertain', error='worker_interrupted', "
                "updated=? WHERE status='sending' AND expires<=?",
                (now, now),
            )
            row = db.execute(
                "SELECT monitor_event.*, monitor_outbox.attempts FROM monitor_outbox "
                "JOIN monitor_event USING(key) WHERE "
                "(status='queued' AND due<=?) OR (status='leased' AND expires<=?) "
                "ORDER BY due, key LIMIT 1",
                (now, now),
            ).fetchone()
            if row is None:
                return None
            token = uuid4().hex
            db.execute(
                "UPDATE monitor_outbox SET status='leased', token=?, expires=?, updated=? "
                "WHERE key=?",
                (token, now + 120, now, row["key"]),
            )
            return dict(row) | {"token": token}

    def sending(self, job, now: int) -> bool:
        with self._central._connect() as db:
            changed = db.execute(
                "UPDATE monitor_outbox SET status='sending', attempts=attempts+1, expires=?, "
                "updated=? WHERE key=? AND token=? AND status='leased' AND expires>?",
                (now + 300, now, job["key"], job["token"], now),
            ).rowcount
            if changed:
                db.execute(
                    "INSERT INTO monitor_attempt VALUES (?, ?, ?, NULL, NULL)",
                    (job["key"], job["attempts"] + 1, now),
                )
        return bool(changed)

    def resolve(self, job, now: int, status: str, reason: str | None, delay: int = 0) -> None:
        with self._central._connect() as db:
            updated = db.execute(
                "UPDATE monitor_outbox SET status=?, error=?, due=?, updated=?, token=NULL, "
                "expires=NULL WHERE key=? AND token=? AND status IN ('leased','sending')",
                (status, reason, now + delay, now, job["key"], job["token"]),
            ).rowcount
            if updated:
                db.execute(
                    "UPDATE monitor_attempt SET result=?, finished=? "
                    "WHERE key=? AND result IS NULL",
                    (reason or status, now, job["key"]),
                )

    def retry_verification(self, job, now: int) -> None:
        attempts = job["attempts"] + 1
        status = "queued" if attempts < 4 else "dead"
        with self._central._connect() as db:
            changed = db.execute(
                "UPDATE monitor_outbox SET status=?, attempts=?, error='verification_unavailable', "
                "due=?, updated=?, token=NULL, expires=NULL "
                "WHERE key=? AND token=? AND status='leased'",
                (status, attempts, now + 60 * 2 ** (attempts - 1), now, job["key"], job["token"]),
            ).rowcount
            if changed:
                db.execute(
                    "INSERT INTO monitor_attempt VALUES (?, ?, ?, 'verification_unavailable', ?)",
                    (job["key"], attempts, now, now),
                )

    def dashboard(self, projects: frozenset[int], project: int | None, state: str | None):
        if project is not None:
            projects = projects.intersection({project})
        if not projects:
            return [], []
        where = "project IN (" + ",".join("?" for _ in projects) + ")"
        args = sorted(projects)
        if state:
            where += " AND state=?"
            args.append(state)
        with self._central._connect() as db:
            issues = db.execute(
                f"SELECT * FROM monitor_issue WHERE {where} ORDER BY age DESC LIMIT 100",
                args,
            ).fetchall()
            events = db.execute(
                "SELECT e.*, o.status, o.attempts, o.error FROM monitor_event e "
                "LEFT JOIN monitor_outbox o USING(key) WHERE e.project IN ("
                + ",".join("?" for _ in projects)
                + ") ORDER BY e.created DESC LIMIT 100",
                sorted(projects),
            ).fetchall()
        return issues, events

    def operational(self, projects: frozenset[int]):
        if not projects:
            return []
        placeholders = ",".join("?" for _ in projects)
        with self._central._connect() as db:
            return db.execute(
                "SELECT * FROM monitor_runs AS r WHERE EXISTS "
                "(SELECT 1 FROM monitor_run_project p WHERE p.run=r.id) AND NOT EXISTS "
                "(SELECT 1 FROM monitor_run_project p WHERE p.run=r.id "
                f"AND p.project NOT IN ({placeholders})) ORDER BY started DESC LIMIT 5",
                sorted(projects),
            ).fetchall()

    def prune(self, cutoff: int) -> None:
        with self._central._connect() as db:
            db.execute("DELETE FROM monitor_runs WHERE finished<?", (cutoff,))
            db.execute(
                "DELETE FROM monitor_run_project WHERE run NOT IN (SELECT id FROM monitor_runs)"
            )
            db.execute(
                "DELETE FROM monitor_attempt WHERE finished<? AND key IN "
                "(SELECT key FROM monitor_outbox "
                "WHERE status NOT IN ('queued','leased','sending','uncertain'))",
                (cutoff,),
            )
            db.execute(
                "DELETE FROM notifications WHERE event_key LIKE 'inactivity:%' AND active=0 "
                "AND julianday(occurred_at)<julianday(?, 'unixepoch')",
                (cutoff,),
            )
            db.execute(
                "DELETE FROM monitor_outbox WHERE updated<? "
                "AND status NOT IN ('queued','leased','sending','uncertain')",
                (cutoff,),
            )
            db.execute(
                "DELETE FROM monitor_event WHERE created<? AND key NOT IN "
                "(SELECT key FROM monitor_outbox)",
                (cutoff,),
            )
