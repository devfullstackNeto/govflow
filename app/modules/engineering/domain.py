from dataclasses import dataclass, field
from typing import Protocol


@dataclass(frozen=True)
class EngineeringArtifactDTO:
    external_id: str
    name: str
    kind: str
    redmine_issue_id: int


@dataclass(frozen=True)
class EngineeringPackageDTO:
    external_id: str
    name: str
    redmine_issue_id: int


@dataclass(frozen=True)
class TraceabilityDTO:
    issue_id: int
    package: EngineeringPackageDTO | None
    artifacts: tuple[EngineeringArtifactDTO, ...] = field(default_factory=tuple)
    provider_status: str = "Provider de demonstração"


class EngineeringRepositoryPort(Protocol):
    def get_or_create_package(self, issue_id: int, title: str) -> EngineeringPackageDTO: ...

    def get_or_create_artifact(
        self, package: EngineeringPackageDTO, artifact: EngineeringArtifactDTO
    ) -> EngineeringArtifactDTO: ...

    def traceability(self, issue_id: int) -> TraceabilityDTO: ...
