from pathlib import Path

from app.infrastructure.parsers import parse_yaml_file


def test_golden_path_has_stable_complete_demo_identifiers() -> None:
    spec = parse_yaml_file(Path("configs/sema/demo/golden_path.yaml"))["spec"]

    assert spec["project"]["identifier"] == "sema-governanca-desenvolvimento"
    assert len(spec["users"]) == 9
    assert len(spec["demands"]) == 5
    assert len(spec["tasks"]) >= 6
    assert spec["engineering"]["package"] == "DEM-SGLA-001"
    assert {item["id"] for item in spec["engineering"]["artifacts"]} >= {
        "REQ-SGLA-001",
        "UC-SGLA-001",
        "BR-SGLA-001",
        "NFR-SGLA-001",
    }


def test_reset_script_requires_explicit_scoped_confirmation() -> None:
    reset = Path("scripts/reset_sema_demo.rb").read_text(encoding="utf-8")

    assert "CONFIRM_SEMA_DEMO_RESET" in reset
    assert "[GOVFLOW_DEMO_SEMA]" in reset
    assert "Project.delete_all" not in reset
