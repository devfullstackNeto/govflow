"""Resolve the configured Redmine aliases without changing official status names."""

from functools import lru_cache
from pathlib import Path

from app.infrastructure.parsers import parse_yaml_file


def load_status_aliases(
    path: Path = Path("configs/sema/pds_workflow.yaml"),
) -> dict[str, tuple[str, ...]]:
    document = parse_yaml_file(path)
    states = document.get("spec", {}).get("states", {}) if isinstance(document, dict) else {}
    if not isinstance(states, dict):
        return {}
    return {
        str(state): tuple(str(name) for name in names)
        for state, names in states.items()
        if isinstance(names, list) and names
    }


@lru_cache(maxsize=1)
def _canonical_names() -> dict[str, str]:
    return {name: aliases[0] for aliases in load_status_aliases().values() for name in aliases}


def canonical_status(status: str) -> str:
    return _canonical_names().get(status, status)
