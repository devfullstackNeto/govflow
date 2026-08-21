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
        if "SGLA" in title.upper() or "LICENCIAMENTO AMBIENTAL" in title.upper():
            samples = (
                ("Requirement", "REQ-SGLA-001", "Visualizar quantidade por situação"),
                ("Requirement", "REQ-SGLA-002", "Filtrar processos por período"),
                ("Requirement", "REQ-SGLA-003", "Filtrar processos por unidade"),
                ("Use Case", "UC-SGLA-001", "Consultar Painel Gerencial"),
                ("Business Rule", "BR-SGLA-001", "Restringir processos ao perfil"),
                ("Business Rule", "BR-SGLA-002", "Separar processos cancelados"),
                ("Non-Functional Requirement", "NFR-SGLA-001", "Carregar em 3 segundos"),
                ("Non-Functional Requirement", "NFR-SGLA-002", "Atender acessibilidade"),
            )
        else:
            samples = tuple(
                (
                    kind,
                    f"{prefix}-DEM{issue_id:02d}-001",
                    f"{kind} de demonstração",
                )
                for kind, prefix in (
                    ("Requirement", "REQ"),
                    ("Use Case", "UC"),
                    ("Business Rule", "BR"),
                    ("Non-Functional Requirement", "NFR"),
                )
            )
        for kind, external_id, name in samples:
            artifact = EngineeringArtifactDTO(external_id, name, kind, issue_id)
            self.repository.get_or_create_artifact(package, artifact)
        return self.repository.traceability(issue_id)
