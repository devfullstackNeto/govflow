"""Configuração centralizada por ambiente e arquivos declarativos YAML."""

from functools import lru_cache
from pathlib import Path
from typing import Any

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

from app.infrastructure.parsers.yaml_parser import parse_yaml_file


class Settings(BaseSettings):
    """Configurações técnicas; ambiente sobrescreve o arquivo YAML."""

    model_config = SettingsConfigDict(env_file=".env", env_prefix="GOVFLOW_", extra="ignore")

    app_name: str = "GovFlow"
    log_level: str = "INFO"
    config_file: Path = Field(default=Path("config.yaml"), exclude=True)
    redmine_url: str | None = None
    redmine_api_key: str | None = Field(default=None, exclude=True)
    redmine_tracker_id: int | None = None
    redmine_tracker_name: str = "Demanda"
    engineering_provider: str = "demo"
    demo_mode: bool = False
    presentation_mode: bool = False
    enterprise_architect_model_path: Path | None = Field(default=None, exclude=True)
    enterprise_architect_endpoint: str | None = Field(default=None, exclude=True)
    enterprise_architect_token: str | None = Field(default=None, exclude=True)
    enterprise_architect_timeout: float = 15.0
    enterprise_architect_verify_tls: bool = True
    enterprise_architect_circuit_failures: int = 3
    enterprise_architect_circuit_reset_seconds: float = 30.0


def load_yaml_config(path: Path) -> dict[str, Any]:
    """Carrega um mapa de configuração YAML opcional."""

    content = parse_yaml_file(path)
    if content is None:
        return {}
    if not isinstance(content, dict):
        raise ValueError("A configuração YAML deve conter um objeto no nível raiz.")
    return content


@lru_cache
def get_settings() -> Settings:
    """Monta as configurações com ambiente como fonte prioritária."""

    from app.infrastructure.configuration.config_manager import ConfigManager

    return ConfigManager().load()
