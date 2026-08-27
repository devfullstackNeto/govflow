from app.modules.engineering.domain import (
    EngineeringArtifactDTO,
    EngineeringHealthDTO,
    EngineeringPackageDTO,
    TraceabilityDTO,
)


class DemoEnterpriseArchitectProvider:
    """Provider in-memory; não representa uma integração EA real."""

    def __init__(self) -> None:
        self.packages: dict[int, EngineeringPackageDTO] = {}
        self.artifacts: dict[int, dict[str, EngineeringArtifactDTO]] = {}

    def health(self) -> EngineeringHealthDTO:
        return EngineeringHealthDTO(
            "ONLINE", "Provider determinístico sem conexão com EA.", "EA DEMONSTRAÇÃO"
        )

    def get_or_create_package(self, issue_id: int, title: str) -> EngineeringPackageDTO:
        external_id = (
            "DEM-SGLA-001"
            if "SGLA" in title.upper() or "LICENCIAMENTO AMBIENTAL" in title.upper()
            else f"DEM-{issue_id}"
        )
        package = EngineeringPackageDTO(external_id, f"{external_id} — {title}", issue_id)
        return self.packages.setdefault(issue_id, package)

    def get_or_create_artifact(
        self, package: EngineeringPackageDTO, artifact: EngineeringArtifactDTO
    ) -> EngineeringArtifactDTO:
        items = self.artifacts.setdefault(package.redmine_issue_id, {})
        return items.setdefault(artifact.external_id, artifact)

    def traceability(self, issue_id: int) -> TraceabilityDTO:
        return TraceabilityDTO(
            issue_id, self.packages.get(issue_id), tuple(self.artifacts.get(issue_id, {}).values())
        )
