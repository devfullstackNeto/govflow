from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "redmine_consolidation.py"
SPEC = importlib.util.spec_from_file_location("redmine_consolidation", SCRIPT)
assert SPEC and SPEC.loader
MODULE = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = MODULE
SPEC.loader.exec_module(MODULE)


def test_cli_requires_exact_confirmation_for_apply(tmp_path: Path) -> None:
    settings = MODULE.Settings(
        target_container="target",
        source_container="source",
        source_database="redmine",
        source_clone_database="sema_convergence",
        source_host="source",
        source_user="redmine",
        source_password="secret",
        backup_dir=tmp_path,
    )

    with pytest.raises(MODULE.ConsolidationError, match="CONSOLIDAR-SEMA"):
        MODULE.apply(settings, "sim")


def test_apply_sql_is_split_into_ordered_checkpoint_lots() -> None:
    sql = (SCRIPT.parent / "sql" / "redmine_consolidation_apply.sql").read_text(
        encoding="utf-8"
    )

    names = [name for name, _ in MODULE._split_lots(sql)]

    assert names == [
        "setup",
        "remap_rc1",
        "catalogs",
        "identities",
        "projects",
        "project_content",
        "issues",
        "history",
        "ancillary",
        "validate",
        "cleanup",
    ]


def test_error_sanitization_never_exposes_database_password(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("GOVFLOW_MIGRATION_SOURCE_DB_PASSWORD", "private-value")

    result = MODULE._sanitize("connection private-value rejected")

    assert result == "connection [REDACTED] rejected"


def test_source_transform_quarantines_sensitive_material() -> None:
    sql = (SCRIPT.parent / "sql" / "redmine_consolidation_source.sql").read_text(
        encoding="utf-8"
    )

    assert "custom_field_id = 49" in sql
    assert "TRUNCATE TABLE tokens" in sql
    assert "account_password = ''" in sql
    assert "SET login = ''" in sql
    assert "password = ''" in sql
    assert "extra_info = NULL" in sql


def test_plan_is_transactionally_rolled_back() -> None:
    sql = (SCRIPT.parent / "sql" / "redmine_consolidation_plan.sql").read_text(
        encoding="utf-8"
    )

    assert sql.lstrip().startswith("BEGIN;")
    assert sql.rstrip().endswith("ROLLBACK;")
