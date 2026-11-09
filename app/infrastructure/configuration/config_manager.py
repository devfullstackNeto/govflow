"""Resolução de configuração a partir de YAML, ambiente e linha de comando."""

from pathlib import Path
from typing import Any

from app.infrastructure.configuration.settings import Settings, load_yaml_config


class ConfigManager:
    """Monta configurações com precedência explícita entre as fontes disponíveis."""

    def load(
        self,
        *,
        config_file: Path | None = None,
        overrides: dict[str, Any] | None = None,
    ) -> Settings:
        """Retorna Settings com prioridade YAML, ambiente e, por fim, CLI."""

        environment = Settings()
        selected_file = config_file or environment.config_file
        values = load_yaml_config(selected_file)
        values.update(environment.model_dump(exclude_unset=True))
        values["config_file"] = selected_file
        if environment.redmine_api_key:
            values["redmine_api_key"] = environment.redmine_api_key
        if environment.identity_session_secret:
            values["identity_session_secret"] = environment.identity_session_secret
        command_line_values = {
            key: value for key, value in (overrides or {}).items() if value is not None
        }
        values.update(command_line_values)
        return Settings.model_validate(values)
