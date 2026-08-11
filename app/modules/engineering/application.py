from app.modules.engineering.domain import (
    EngineeringArtifactDTO,
    EngineeringRepositoryPort,
    TraceabilityDTO,
)


class EnsureEngineeringPackageForDemand:
    def __init__(self, repository: EngineeringRepositoryPort) -> None:
        self.repository = repository

    def execute(self, issue_id: int, title: str) -> TraceabilityDTO:
        package = self.repository.get_or_create_package(issue_id, title)
        samples = (
            ("Requirement", "REQ"),
            ("Use Case", "UC"),
            ("Business Rule", "BR"),
            ("Non-Functional Requirement", "NFR"),
        )
        for kind, prefix in samples:
            artifact = EngineeringArtifactDTO(
                f"{prefix}-DEM{issue_id:02d}-001", f"{kind} de demonstração", kind, issue_id
            )
            self.repository.get_or_create_artifact(package, artifact)
        return self.repository.traceability(issue_id)
