from dataclasses import dataclass
from pathlib import Path

from app.infrastructure.parsers import parse_yaml_file


@dataclass(frozen=True)
class InstitutionalCatalogs:
    areas: list[dict[str, str]]
    systems: list[dict[str, str]]
    demand_types: list[str]
    benefits: list[str]
    risks: list[str]


class InstitutionalCatalogService:
    def load(self, path: Path = Path("configs/sema/demo/catalogs.yaml")) -> InstitutionalCatalogs:
        document = parse_yaml_file(path)
        spec = document["spec"]
        return InstitutionalCatalogs(
            areas=list(spec["areas"]),
            systems=list(spec["systems"]),
            demand_types=list(spec["demand_types"]),
            benefits=list(spec["benefits"]),
            risks=list(spec["risks"]),
        )
