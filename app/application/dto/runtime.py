"""DTOs imutáveis produzidos pelo Runtime e pelos diagnósticos."""

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class CheckResult:
    """Resultado de uma verificação operacional."""

    name: str
    passed: bool
    detail: str


@dataclass(frozen=True)
class RuntimeInfo:
    """Informações básicas da instância do Runtime."""

    app_name: str
    version: str
    config_file: Path
    log_level: str
