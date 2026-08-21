from pathlib import Path

from app.infrastructure.parsers import parse_yaml_file


def test_parse_yaml_file_returns_mapping(tmp_path: Path) -> None:
    document = tmp_path / "resource.yaml"
    document.write_text("kind: Resource\n", encoding="utf-8")

    assert parse_yaml_file(document) == {"kind": "Resource"}


def test_parse_yaml_file_returns_none_for_missing_file(tmp_path: Path) -> None:
    assert parse_yaml_file(tmp_path / "missing.yaml") is None
