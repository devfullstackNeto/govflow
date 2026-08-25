from types import SimpleNamespace

from app.modules.redmine.application.issue_classification_service import (
    IssueClassification,
    IssueClassificationPolicy,
    IssueClassificationService,
)


def policy() -> IssueClassificationPolicy:
    return IssueClassificationPolicy(
        legacy_catalog_min_id=10_000,
        legacy_name_marker="[LEGADO]",
        pds_trackers=frozenset({"Demanda", "Tarefa"}),
        pds_statuses=frozenset({"Nova", "Em Triagem"}),
        pds_field_markers=frozenset({"Área Solicitante"}),
    )


def test_classifies_pds_with_positive_tracker_and_status_evidence() -> None:
    issue = SimpleNamespace(
        tracker={"id": 2, "name": "Demanda"},
        status={"id": 1, "name": "Nova"},
        custom_fields=[],
    )

    assert IssueClassificationService(policy()).classify(issue) is IssueClassification.PDS


def test_classifies_legacy_catalog_and_marker_without_applying_pds_rules() -> None:
    service = IssueClassificationService(policy())
    legacy_id = {
        "tracker": {"id": 10_003, "name": "Demanda"},
        "status": {"id": 1, "name": "Nova"},
    }
    legacy_name = {
        "tracker": {"id": 2, "name": "Demanda [LEGADO]"},
        "status": {"id": 1, "name": "Nova"},
    }

    assert service.classify(legacy_id) is IssueClassification.LEGACY
    assert service.classify(legacy_name) is IssueClassification.LEGACY


def test_uses_safe_legacy_default_when_pds_evidence_is_incomplete() -> None:
    issue = {
        "tracker": {"id": 2, "name": "Demanda"},
        "status": {"id": 25, "name": "Status desconhecido"},
        "custom_fields": [],
    }

    assert IssueClassificationService(policy()).classify(issue) is IssueClassification.LEGACY


def test_recognizes_controlled_pds_custom_field_but_not_legacy_field_id() -> None:
    service = IssueClassificationService(policy())
    controlled = {
        "tracker": {"id": 99, "name": "Outro"},
        "status": {"id": 99, "name": "Outro"},
        "custom_fields": [{"id": 45, "name": "Área Solicitante"}],
    }
    legacy = {
        **controlled,
        "custom_fields": [{"id": 10_045, "name": "Área Solicitante"}],
    }

    assert service.classify(controlled) is IssueClassification.PDS
    assert service.classify(legacy) is IssueClassification.LEGACY


def test_builds_server_side_tracker_filter_for_pds_and_legacy() -> None:
    trackers = [
        {"id": 1, "name": "Tarefa"},
        SimpleNamespace(id=2, name="Demanda"),
        {"id": 10_001, "name": "Tarefa [LEGADO]"},
    ]
    service = IssueClassificationService(policy())

    assert service.tracker_filter(IssueClassification.PDS, trackers) == "1|2"
    assert service.tracker_filter(IssueClassification.LEGACY, trackers) == "10001"


def test_default_policy_is_loaded_from_declarative_yaml() -> None:
    service = IssueClassificationService()
    issue = {
        "tracker": {"id": 2, "name": "Demanda"},
        "status": {"id": 1, "name": "Nova"},
    }

    assert service.classify(issue) is IssueClassification.PDS
