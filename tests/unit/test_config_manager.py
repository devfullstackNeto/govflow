from pathlib import Path

from app.infrastructure.configuration import ConfigManager


def test_command_line_override_has_highest_precedence(tmp_path: Path, monkeypatch) -> None:
    config_file = tmp_path / "config.yaml"
    config_file.write_text("log_level: WARNING\n", encoding="utf-8")
    monkeypatch.setenv("GOVFLOW_LOG_LEVEL", "INFO")

    settings = ConfigManager().load(config_file=config_file, overrides={"log_level": "DEBUG"})

    assert settings.log_level == "DEBUG"
    assert settings.config_file == config_file
