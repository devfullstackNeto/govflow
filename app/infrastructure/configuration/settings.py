"""Configuração centralizada por ambiente e arquivos declarativos YAML."""

from functools import lru_cache
from pathlib import Path
from typing import Any, Literal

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
    redmine_api_key: str | None = Field(default=None, exclude=True, repr=False)
    redmine_tracker_id: int | None = None
    redmine_tracker_name: str = "Demanda"
    upload_max_file_size: int = 10 * 1024 * 1024
    upload_max_files: int = 10
    upload_max_total_size: int = 50 * 1024 * 1024
    engineering_provider: str = "demo"
    demo_mode: bool = False
    presentation_mode: bool = False
    environment: Literal["local", "homologation", "production"] = "local"
    public_origin: str | None = None
    identity_provider: str = "disabled"
    identity_trusted_proxy: bool = False
    identity_proxy_networks: str = ""
    identity_proxy_secret: str | None = Field(default=None, exclude=True, repr=False)
    identity_header_login: str = "X-Forwarded-User"
    identity_session_secret: str | None = Field(default=None, exclude=True, repr=False)
    identity_session_cookie: str = "govflow_identity_session"
    identity_session_ttl: int = 8 * 60 * 60
    enterprise_architect_model_path: Path | None = Field(default=None, exclude=True)
    enterprise_architect_endpoint: str | None = Field(default=None, exclude=True)
    enterprise_architect_token: str | None = Field(default=None, exclude=True, repr=False)
    enterprise_architect_timeout: float = 15.0
    enterprise_architect_verify_tls: bool = True
    enterprise_architect_circuit_failures: int = 3
    enterprise_architect_circuit_reset_seconds: float = 30.0
    smtp_enabled: bool = True
    smtp_host: str | None = None
    smtp_port: int = 587
    smtp_user: str | None = Field(default=None, exclude=True)
    smtp_password: str | None = Field(default=None, exclude=True, repr=False)
    smtp_from: str | None = None
    smtp_tls: bool = True
    smtp_timeout: float = 5.0
    demo_email_recipient: str | None = None
    notification_store_path: Path = Path(".govflow/notifications.sqlite3")
    operation_store_path: Path = Path(".govflow/operations.sqlite3")
    draft_store_path: Path = Path(".govflow/demand-drafts.json")
    monitor_project_ids: str = ""
    monitor_stale_seconds: int = Field(default=420, ge=30, le=3600)
    monitor_backlog_seconds: int = Field(default=900, ge=30, le=86400)
    monitor_scan_key: str | None = Field(default=None, exclude=True, repr=False)
    monitor_mail_enabled: bool = False
    monitor_mail_domains: str = ""
    monitor_smtp_mode: Literal["starttls", "tls"] = "starttls"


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
