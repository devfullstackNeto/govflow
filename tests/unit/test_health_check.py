from pathlib import Path

from app.infrastructure.configuration import ConfigManager
from app.infrastructure.health_check import HealthCheck


def test_validate_declarations_detects_invalid_yaml_root(tmp_path: Path) -> None:
    (tmp_path / "configs").mkdir()
    (tmp_path / "configs" / "invalid.yaml").write_text("- invalid\n", encoding="utf-8")

    checks = HealthCheck(root=tmp_path).validate_declarations(ConfigManager().load())

    assert any(not check.passed for check in checks)
