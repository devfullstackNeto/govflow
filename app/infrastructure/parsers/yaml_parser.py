"""Parser YAML genérico, independente do tipo de recurso declarado."""

from pathlib import Path
from typing import Any

import yaml


def parse_yaml_file(path: Path) -> Any:
    """Lê um documento YAML ou retorna ``None`` se o arquivo não existir ou estiver vazio."""

    if not path.is_file():
        return None

    with path.open(encoding="utf-8") as file:
        return yaml.safe_load(file)
