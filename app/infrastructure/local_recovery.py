"""Consistent snapshots of local GovFlow state, with isolated restore."""

import json
import sqlite3
from contextlib import closing
from datetime import UTC, datetime
from hashlib import file_digest
from pathlib import Path
from shutil import copyfile
from time import monotonic

from app import __version__

DATABASES = ("notifications.sqlite3", "operations.sqlite3")
DRAFTS = "demand-drafts.json"


def _sha(path: Path) -> str:
    with path.open("rb") as source:
        return file_digest(source, "sha256").hexdigest()


def _readonly(path: Path):
    return sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True, timeout=2)


def local_database_ready(path: Path, table: str) -> bool:
    """Check that a local store can be read without writing or scanning rows."""
    try:
        with closing(sqlite3.connect(
            path.resolve().as_uri() + "?mode=ro", uri=True, timeout=0.25,
        )) as db:
            return db.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (table,),
            ).fetchone() is not None
    except (sqlite3.Error, OSError):
        return False


def _verify_state(path: Path) -> None:
    if path.name == DRAFTS:
        if not isinstance(json.loads(path.read_text(encoding="utf-8")), dict):
            raise ValueError("Rascunhos inválidos.")
        return
    with closing(_readonly(path)) as db:
        if (
            db.execute("PRAGMA integrity_check").fetchall() != [("ok",)]
            or db.execute("PRAGMA foreign_key_check").fetchone() is not None
        ):
            raise ValueError("Integridade SQLite inválida.")


def backup_local(settings, destination: Path) -> int:
    """Take per-database snapshots. Stop writers first for a common recovery point."""
    sources = {
        DATABASES[0]: settings.notification_store_path,
        DATABASES[1]: settings.operation_store_path,
        DRAFTS: settings.draft_store_path,
    }
    if any(not sources[name].is_file() for name in DATABASES):
        raise ValueError("Bancos GovFlow ainda não inicializados.")
    destination.mkdir(mode=0o700)
    files = {}
    for name, source in sources.items():
        if name == DRAFTS and not source.exists():
            continue
        output = destination / name
        if name in DATABASES:
            deadline = monotonic() + 60

            def progress(_status, _remaining, _total):
                if monotonic() >= deadline:
                    raise TimeoutError("Tempo de backup SQLite excedido.")

            with closing(_readonly(source)) as origin, closing(sqlite3.connect(output)) as target:
                origin.backup(target, pages=128, progress=progress, sleep=0.1)
        else:
            copyfile(source, output)
        _verify_state(output)
        files[name] = _sha(output)
    (destination / "manifest.json").write_text(
        json.dumps({
            "format": 1, "version": __version__,
            "created_at": datetime.now(UTC).isoformat(), "files": files,
        }, indent=2),
        encoding="utf-8",
    )
    return len(files)


def verify_local_backup(bundle: Path) -> dict[str, str]:
    manifest = json.loads((bundle / "manifest.json").read_text(encoding="utf-8"))
    files = manifest.get("files") if isinstance(manifest, dict) else None
    if (
        not isinstance(files, dict) or manifest.get("format") != 1
        or not set(DATABASES).issubset(files)
        or set(files) - {*DATABASES, DRAFTS}
    ):
        raise ValueError("Manifesto de backup inválido.")
    for name, expected in files.items():
        path = bundle / name
        if path.is_symlink() or _sha(path) != expected:
            raise ValueError("O backup diverge do manifesto.")
        _verify_state(path)
    return files


def restore_local(bundle: Path, destination: Path) -> int:
    files = verify_local_backup(bundle)
    destination.mkdir(mode=0o700)
    for name, expected in files.items():
        output = destination / name
        copyfile(bundle / name, output)
        if _sha(output) != expected:
            raise ValueError("O backup mudou durante a restauração.")
        _verify_state(output)
    return len(files)
