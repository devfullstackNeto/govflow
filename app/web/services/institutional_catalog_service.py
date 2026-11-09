from dataclasses import dataclass
from pathlib import Path

from app.infrastructure.parsers import parse_yaml_file


@dataclass(frozen=True)
class InstitutionalCatalogs:
    areas: list[dict[str, object]]
    systems: list[dict[str, object]]
    demand_types: list[str]
    benefits: list[str]
    risks: list[str]


class InstitutionalCatalogService:
    def load(self, path: Path = Path("configs/sema/catalogs.yaml")) -> InstitutionalCatalogs:
        document = parse_yaml_file(path)
        spec = document["spec"]
        return InstitutionalCatalogs(
            areas=self._active(spec["areas"]),
            systems=self._active(spec["systems"]),
            demand_types=list(spec["demand_types"]),
            benefits=list(spec["benefits"]),
            risks=list(spec["risks"]),
        )

    @staticmethod
    def _active(items: list[dict[str, object]]) -> list[dict[str, object]]:
        """Expõe somente valores institucionais explicitamente ativos."""

        return [dict(item) for item in items if item.get("active", True) is True]
