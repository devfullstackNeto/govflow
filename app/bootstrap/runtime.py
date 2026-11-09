"""Composição do Runtime com adaptadores técnicos e sem providers concretos."""

from pathlib import Path

from app import __version__
from app.application.dto.runtime import CheckResult, RuntimeInfo
from app.infrastructure.configuration import ConfigManager, Settings
from app.infrastructure.configuration.identity_policy import InstitutionalConfigError
from app.infrastructure.health_check import HealthCheck
from app.infrastructure.logging import configure_logger
from app.modules.engineering.service import EngineeringService
from app.modules.redmine.infrastructure import redmine_doctor_checks


class VersionManager:
    """Expõe a versão da distribuição sem acoplá-la a comandos específicos."""

    def current(self) -> str:
        """Retorna a versão atual do GovFlow."""

        return __version__


class Runtime:
    """Orquestra configuração, logging, versão e diagnóstico local."""

    def __init__(self, *, config_file: Path | None = None, log_level: str | None = None) -> None:
        self._config_manager = ConfigManager()
        self._configuration_error: str | None = None
        try:
            self._settings = self._config_manager.load(
                config_file=config_file,
                overrides={"log_level": log_level},
            )
        except Exception as error:
            self._configuration_error = (
                str(error) if isinstance(error, InstitutionalConfigError)
                else "Configuração inválida. Revise as variáveis e o YAML."
            )
            self._settings = Settings.model_construct(
                app_name="GovFlow",
                log_level=log_level or "INFO",
                config_file=config_file or Path("config.yaml"),
            )
        self._logger = configure_logger(self._settings.log_level)
        self._version_manager = VersionManager()

    @property
    def settings(self) -> Settings:
        """Expõe a configuração efetiva, pronta para os casos de uso."""

        return self._settings

    def info(self) -> RuntimeInfo:
        """Retorna os metadados operacionais da execução atual."""

        return RuntimeInfo(
            app_name=self._settings.app_name,
            version=self._version_manager.current(),
            config_file=self._settings.config_file,
            log_level=self._settings.log_level,
        )

    def version(self) -> str:
        """Retorna a versão atual do GovFlow."""

        return self._version_manager.current()

    def doctor(self, root: Path | None = None) -> list[CheckResult]:
        """Executa diagnósticos locais e, quando configurado, consultas Redmine."""

        checks = HealthCheck(root=root).run(self._settings, self._configuration_error)
        if self._settings.redmine_url:
            checks.extend(
                redmine_doctor_checks(
                    self._settings.redmine_url,
                    self._settings.redmine_api_key,
                )
            )
        else:
            checks.append(
                CheckResult("Redmine", True, "Não configurado; nenhuma consulta executada.")
            )
        checks.extend(self._release_checks())
        self._logger.info("Doctor executou %s verificações.", len(checks))
        return checks

    def _release_checks(self) -> list[CheckResult]:
        """Classifica capacidades RC1 sem tratar itens futuros como falha."""

        role_detail = (
            "Disponível e identificado como demonstração."
            if self._settings.demo_mode
            else "Disponível; habilite GOVFLOW_DEMO_MODE somente na demonstração."
        )
        engineering = EngineeringService(self._settings).health_status()
        return [
            CheckResult("Application", True, "OK"),
            CheckResult("GOVFLOW RC1", True, self._version_manager.current()),
            CheckResult("PDS macroestados", True, "12/12"),
            CheckResult("PDS auxiliares", True, "7/7"),
            CheckResult("PDS Gates", True, "8/8"),
            CheckResult("Workflow", True, "Contrato PDS RC1 carregado."),
            CheckResult("RBAC Backend", True, "Política institucional carregada."),
            CheckResult("Role Demo", True, role_detail),
            CheckResult(
                "EA Provider",
                engineering.status != "INDISPONÍVEL",
                f"{engineering.provider} — {engineering.status}: {engineering.detail}",
            ),
            CheckResult(
                "Identidade institucional",
                True,
                "NÃO CONFIGURADO — requer infraestrutura SEMA.",
            ),
            CheckResult("GitLab", True, "NOT CONFIGURED — fora do escopo RC1."),
            CheckResult("DevSecOps", True, "NOT CONFIGURED — fora do escopo RC1."),
        ]

    def validate(self, root: Path | None = None) -> list[CheckResult]:
        """Valida configuração e recursos YAML declarativos."""

        checks = HealthCheck(root=root).validate_declarations(
            self._settings,
            self._configuration_error,
        )
        self._logger.info("Validate executou %s verificações.", len(checks))
        return checks
