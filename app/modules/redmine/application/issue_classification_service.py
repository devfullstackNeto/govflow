"""Classificação segura e centralizada entre PDS 2.0 e legado SEMA."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path

from app.infrastructure.parsers import parse_yaml_file
from app.modules.redmine.application.pds_status import canonical_status


class IssueClassification(StrEnum):
    PDS = "PDS 2.0"
    LEGACY = "LEGADO SEMA"


@dataclass(frozen=True)
class IssueClassificationPolicy:
    legacy_catalog_min_id: int
    legacy_name_marker: str
    pds_trackers: frozenset[str]
    pds_statuses: frozenset[str]
    pds_field_markers: frozenset[str]


class IssueClassificationService:
    """Usa evidências positivas do PDS e adota legado como fallback seguro."""

    def __init__(self, policy: IssueClassificationPolicy | None = None) -> None:
        self._policy = policy or self._load_policy()

    def classify(self, issue: object) -> IssueClassification:
        tracker = self._value(issue, "tracker") or {}
        status = self._value(issue, "status") or {}
        tracker_id = self._integer(self._value(tracker, "id"))
        status_id = self._integer(self._value(status, "id"))
        tracker_name = str(self._value(tracker, "name") or "")
        status_name = str(self._value(status, "name") or "")
        if self._is_legacy_catalog(tracker_id, tracker_name) or self._is_legacy_catalog(
            status_id,
            status_name,
        ):
            return IssueClassification.LEGACY
        catalog_evidence = (
            tracker_id is not None
            and tracker_id < self._policy.legacy_catalog_min_id
            and tracker_name in self._policy.pds_trackers
            and status_id is not None
            and status_id < self._policy.legacy_catalog_min_id
            and canonical_status(status_name) in self._policy.pds_statuses
        )
        field_evidence = any(
            self._is_pds_field(field) for field in (self._value(issue, "custom_fields") or [])
        )
        if catalog_evidence or field_evidence:
            return IssueClassification.PDS
        return IssueClassification.LEGACY

    def tracker_filter(
        self,
        classification: IssueClassification,
        trackers: list[object],
    ) -> str | None:
        identifiers = [
            self._integer(self._value(tracker, "id"))
            for tracker in trackers
            if self._tracker_classification(tracker) is classification
        ]
        values = [str(identifier) for identifier in identifiers if identifier is not None]
        return "|".join(values) or None

    def _tracker_classification(self, tracker: object) -> IssueClassification:
        identifier = self._integer(self._value(tracker, "id"))
        name = str(self._value(tracker, "name") or "")
        if (
            identifier is not None
            and identifier < self._policy.legacy_catalog_min_id
            and name in self._policy.pds_trackers
        ):
            return IssueClassification.PDS
        return IssueClassification.LEGACY

    def _is_legacy_catalog(self, identifier: int | None, name: str) -> bool:
        return bool(
            (identifier is not None and identifier >= self._policy.legacy_catalog_min_id)
            or self._policy.legacy_name_marker.casefold() in name.casefold()
        )

    def _is_pds_field(self, field: object) -> bool:
        identifier = self._integer(self._value(field, "id"))
        name = str(self._value(field, "name") or "")
        return bool(
            identifier is not None
            and identifier < self._policy.legacy_catalog_min_id
            and name in self._policy.pds_field_markers
        )

    @staticmethod
    def _value(item: object, name: str) -> object | None:
        if isinstance(item, dict):
            return item.get(name)
        return getattr(item, name, None)

    @staticmethod
    def _integer(value: object | None) -> int | None:
        return value if isinstance(value, int) else None

    @staticmethod
    def _load_policy() -> IssueClassificationPolicy:
        document = parse_yaml_file(Path("configs/sema/issue_classification.yaml"))
        spec = document.get("spec", {}) if isinstance(document, dict) else {}
        if not isinstance(spec, dict):
            spec = {}
        return IssueClassificationPolicy(
            legacy_catalog_min_id=int(spec.get("legacy_catalog_min_id", 10000)),
            legacy_name_marker=str(spec.get("legacy_name_marker", "[LEGADO]")),
            pds_trackers=frozenset(str(value) for value in spec.get("pds_trackers", [])),
            pds_statuses=frozenset(str(value) for value in spec.get("pds_statuses", [])),
            pds_field_markers=frozenset(str(value) for value in spec.get("pds_field_markers", [])),
        )
