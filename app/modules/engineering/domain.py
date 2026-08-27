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


@dataclass(frozen=True)
class EngineeringHealthDTO:
    status: str
    detail: str
    provider: str

    @property
    def available(self) -> bool:
        return self.status == "ONLINE"


class EngineeringRepositoryPort(Protocol):
    def health(self) -> EngineeringHealthDTO: ...

    def get_or_create_package(self, issue_id: int, title: str) -> EngineeringPackageDTO: ...

    def get_or_create_artifact(
        self, package: EngineeringPackageDTO, artifact: EngineeringArtifactDTO
    ) -> EngineeringArtifactDTO: ...

    def traceability(self, issue_id: int) -> TraceabilityDTO: ...
