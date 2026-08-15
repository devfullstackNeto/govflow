from typer.testing import CliRunner

from app.cli import app, main


def test_version_command_displays_framework_version() -> None:
    result = CliRunner().invoke(app, ["version"])

    assert result.exit_code == 0
    assert "GovFlow 0.9.0rc1" in result.stdout


def test_info_command_displays_runtime_banner() -> None:
    result = CliRunner().invoke(app, ["info"])

    assert result.exit_code == 0
    assert "Configuração" in result.stdout


def test_installed_entry_point_targets_main_callable() -> None:
    assert callable(main)
    assert app.info.name == "govflow"
