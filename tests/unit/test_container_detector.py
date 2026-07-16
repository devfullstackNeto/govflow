from unittest.mock import patch

from app.modules.redmine.admin import ContainerDetector


@patch("app.modules.redmine.admin.detector.shutil.which", return_value="docker")
@patch("app.modules.redmine.admin.detector.subprocess.run")
def test_detector_reads_single_redmine_container(run, _which) -> None:
    run.side_effect = [
        type("Result", (), {"stdout": "redmine|redmine:5\n"})(),
        type(
            "Result",
            (),
            {"stdout": '[{"Config":{"Image":"redmine:5","Labels":{}},"State":{"Running":true}}]'},
        )(),
    ]
    status = ContainerDetector().detect()
    assert status.container == "redmine"
    assert status.running
