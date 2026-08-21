from pathlib import Path
from tomllib import loads


def test_console_script_uses_package_main_entry_point() -> None:
    project = loads(Path("pyproject.toml").read_text(encoding="utf-8"))

    assert project["project"]["scripts"]["govflow"] == "app.cli:main"
    assert project["tool"]["hatch"]["build"]["targets"]["wheel"]["packages"] == ["app"]
