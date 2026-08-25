"""Consolida o Redmine SEMA legado no Redmine institucional atual.

O utilitario deliberadamente usa os clientes PostgreSQL dos containers. Isso evita
adicionar drivers de banco ao runtime do GovFlow e mantem a operacao restrita ao
ambiente administrativo explicitamente informado.
"""

from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SQL_DIR = ROOT / "scripts" / "sql"
LOT_MARKER = re.compile(r"^-- GOVFLOW_LOT: ([a-z0-9_]+)$", re.MULTILINE)


class ConsolidationError(RuntimeError):
    """Erro seguro da consolidacao, sem expor credenciais."""


@dataclass(frozen=True)
class Settings:
    target_container: str
    source_container: str
    source_database: str
    source_clone_database: str
    source_host: str
    source_user: str
    source_password: str
    backup_dir: Path


def _run(
    command: list[str],
    *,
    input_text: str | None = None,
    capture: bool = True,
) -> str:
    result = subprocess.run(
        command,
        input=input_text,
        text=True,
        encoding="utf-8",
        capture_output=capture,
        check=False,
    )
    if result.returncode != 0:
        detail = (result.stderr or result.stdout or "falha sem detalhe").strip()
        raise ConsolidationError(_sanitize(detail))
    return (result.stdout or "").strip()


def _sanitize(message: str) -> str:
    password = os.getenv("GOVFLOW_MIGRATION_SOURCE_DB_PASSWORD", "")
    if password:
        message = message.replace(password, "[REDACTED]")
    return message


def _psql(
    container: str,
    database: str,
    sql: str,
    *,
    variables: dict[str, str] | None = None,
) -> str:
    command = [
        "docker",
        "exec",
        "-i",
        container,
        "psql",
        "-X",
        "-v",
        "ON_ERROR_STOP=1",
        "-U",
        "redmine",
        "-d",
        database,
        "-At",
    ]
    for name, value in (variables or {}).items():
        command.extend(["-v", f"{name}={value}"])
    return _run(command, input_text=sql)


def _load_sql(name: str) -> str:
    return (SQL_DIR / name).read_text(encoding="utf-8")


def _variables(settings: Settings) -> dict[str, str]:
    return {
        "source_host": settings.source_host,
        "source_database": settings.source_database,
        "source_user": settings.source_user,
        "source_password": settings.source_password,
    }


def ensure_network(settings: Settings) -> bool:
    networks = _run(
        [
            "docker",
            "inspect",
            settings.target_container,
            "--format",
            "{{range $k,$v := .NetworkSettings.Networks}}{{println $k}}{{end}}",
        ]
    ).splitlines()
    if "govflow-sema-staging-net" in networks:
        return False
    _run(
        [
            "docker",
            "network",
            "connect",
            "govflow-sema-staging-net",
            settings.target_container,
        ]
    )
    return True


def disconnect_network(settings: Settings, connected_by_us: bool) -> None:
    if connected_by_us:
        _run(
            [
                "docker",
                "network",
                "disconnect",
                "govflow-sema-staging-net",
                settings.target_container,
            ]
        )


def run_plan(settings: Settings) -> dict[str, str]:
    output = _psql(
        settings.target_container,
        "redmine",
        _load_sql("redmine_consolidation_plan.sql"),
        variables=_variables(settings),
    )
    values: dict[str, str] = {}
    for line in output.splitlines():
        if "=" in line:
            key, value = line.split("=", 1)
            values[key.strip()] = value.strip()
    required = {
        "TARGET_PROJECTS": "3",
        "TARGET_ISSUES": "42",
        "TARGET_JOURNALS": "93",
        "SOURCE_PROJECTS": "175",
        "SOURCE_ISSUES": "15131",
        "SOURCE_JOURNALS": "56133",
        "MISSING_TARGET_COLUMNS": "0",
        "PROJECT_IDENTIFIER_COLLISIONS": "0",
        "REAL_LOGIN_COLLISIONS": "0",
        "EMAIL_COLLISIONS": "0",
    }
    failures = [
        f"{key}: esperado {expected}, obtido {values.get(key, 'ausente')}"
        for key, expected in required.items()
        if values.get(key) != expected
    ]
    print(output)
    if failures:
        raise ConsolidationError("Plano reprovado: " + "; ".join(failures))
    return values


def _backup_target(settings: Settings, label: str) -> Path:
    settings.backup_dir.mkdir(parents=True, exist_ok=True)
    remote = f"/tmp/{label}.dump"
    local = settings.backup_dir / f"{label}.dump"
    _run(
        [
            "docker",
            "exec",
            settings.target_container,
            "pg_dump",
            "-Fc",
            "-U",
            "redmine",
            "-d",
            "redmine",
            "-f",
            remote,
        ]
    )
    _run(["docker", "cp", f"{settings.target_container}:{remote}", str(local)])
    _run(["docker", "exec", settings.target_container, "rm", "-f", remote])
    return local


def _prepare_source_clone(settings: Settings) -> None:
    _run(
        [
            "docker",
            "exec",
            settings.source_container,
            "dropdb",
            "--if-exists",
            "-U",
            "redmine",
            settings.source_clone_database,
        ]
    )
    _run(
        [
            "docker",
            "exec",
            settings.source_container,
            "createdb",
            "-U",
            "redmine",
            "-T",
            settings.source_database,
            settings.source_clone_database,
        ]
    )
    _psql(
        settings.source_container,
        settings.source_clone_database,
        _load_sql("redmine_consolidation_source.sql"),
    )


def _split_lots(sql: str) -> list[tuple[str, str]]:
    matches = list(LOT_MARKER.finditer(sql))
    if not matches:
        raise ConsolidationError("Arquivo apply sem marcadores GOVFLOW_LOT")
    lots: list[tuple[str, str]] = []
    for index, match in enumerate(matches):
        start = match.end()
        end = matches[index + 1].start() if index + 1 < len(matches) else len(sql)
        lots.append((match.group(1), sql[start:end].strip()))
    return lots


def _run_apply(settings: Settings) -> None:
    apply_sql = _load_sql("redmine_consolidation_apply.sql")
    variables = _variables(settings) | {"source_database": settings.source_clone_database}
    for name, sql in _split_lots(apply_sql):
        print(f"ETAPA={name}")
        _psql(settings.target_container, "redmine", sql, variables=variables)
        if name not in {"setup", "cleanup"}:
            checkpoint = _backup_target(settings, f"checkpoint_{name}")
            print(f"CHECKPOINT={checkpoint}")


def apply(settings: Settings, confirmation: str) -> None:
    if confirmation != "CONSOLIDAR-SEMA":
        raise ConsolidationError(
            "--apply exige --confirm CONSOLIDAR-SEMA para evitar escrita acidental"
        )
    run_plan(settings)
    preapply = _backup_target(settings, "target_preapply_consolidation")
    print(f"PREAPPLY_BACKUP={preapply}")
    _prepare_source_clone(settings)
    _run_apply(settings)


def _settings(args: argparse.Namespace) -> Settings:
    password = os.getenv("GOVFLOW_MIGRATION_SOURCE_DB_PASSWORD", "")
    if not password:
        raise ConsolidationError(
            "Defina GOVFLOW_MIGRATION_SOURCE_DB_PASSWORD no ambiente administrativo"
        )
    return Settings(
        target_container=args.target_container,
        source_container=args.source_container,
        source_database=args.source_database,
        source_clone_database=args.source_clone_database,
        source_host=args.source_host,
        source_user=args.source_user,
        source_password=password,
        backup_dir=Path(args.backup_dir).resolve(),
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--plan", action="store_true", help="somente diagnostica")
    mode.add_argument("--apply", action="store_true", help="aplica a consolidacao")
    parser.add_argument("--confirm", default="")
    parser.add_argument("--target-container", default="redmine_postgres")
    parser.add_argument("--source-container", default="govflow-sema-staging-pg")
    parser.add_argument("--source-database", default="redmine")
    parser.add_argument("--source-clone-database", default="sema_convergence")
    parser.add_argument("--source-host", default="govflow-sema-staging-pg")
    parser.add_argument("--source-user", default="redmine")
    parser.add_argument("--backup-dir", default=".local-backups/consolidation")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        settings = _settings(args)
        connected = ensure_network(settings)
        try:
            if args.plan:
                run_plan(settings)
            else:
                apply(settings, args.confirm)
        finally:
            disconnect_network(settings, connected)
    except ConsolidationError as exc:
        print(f"ERRO={exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
