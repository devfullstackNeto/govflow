from pathlib import Path

import pytest

from app.infrastructure.configuration import get_settings, load_yaml_config


@pytest.fixture(autouse=True)
def clear_settings_cache() -> None:
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


def test_load_yaml_config_rejects_non_mapping_document(tmp_path: Path) -> None:
    config_file = tmp_path / "config.yaml"
    config_file.write_text("- invalid\n", encoding="utf-8")

    with pytest.raises(ValueError, match="nível raiz"):
        load_yaml_config(config_file)


def test_environment_overrides_yaml_configuration(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    config_file = tmp_path / "config.yaml"
    config_file.write_text("app_name: YAML value\n", encoding="utf-8")
    monkeypatch.setenv("GOVFLOW_CONFIG_FILE", str(config_file))
    monkeypatch.setenv("GOVFLOW_APP_NAME", "Environment value")

    assert get_settings().app_name == "Environment value"
