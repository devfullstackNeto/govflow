"""Diagnósticos locais do Runtime, sem dependência de providers concretos."""

import shutil
import subprocess
import sys
from pathlib import Path

from app.application.dto.runtime import CheckResult
from app.infrastructure.configuration.settings import Settings
from app.infrastructure.parsers import parse_yaml_file


class HealthCheck:
    """Verifica pré-requisitos de execução e declarações YAML do repositório."""

    def __init__(self, root: Path | None = None) -> None:
        self._root = root or Path.cwd()

    def run(self, settings: Settings, configuration_error: str | None = None) -> list[CheckResult]:
        """Executa o conjunto completo de diagnósticos locais."""

        return [
            self._project_structure(),
            self._configuration(settings, configuration_error),
            *self._yaml_files(),
            self._python(),
            self._command("Docker", "docker"),
            self._command("Git", "git"),
        ]

    def validate_declarations(
        self, settings: Settings, configuration_error: str | None = None
    ) -> list[CheckResult]:
        """Valida somente a configuração e todos os recursos YAML declarativos."""

        return [self._configuration(settings, configuration_error), *self._yaml_files()]

    def _project_structure(self) -> CheckResult:
        required = ("app", "configs", "docs", "tests", "pyproject.toml")
        missing = [name for name in required if not (self._root / name).exists()]
        detail = "Estrutura esperada encontrada."
        if missing:
            detail = f"Ausente: {', '.join(missing)}"
        return CheckResult("Estrutura do projeto", not missing, detail)

    def _configuration(self, settings: Settings, error: str | None) -> CheckResult:
        if error:
            return CheckResult("Configuração", False, error)
        return CheckResult("Configuração", True, f"Arquivo: {settings.config_file}")

    def _yaml_files(self) -> list[CheckResult]:
        files = sorted((self._root / "configs").rglob("*.yaml"))
        if not files:
            return [CheckResult("Arquivos YAML", False, "Nenhum arquivo YAML encontrado.")]

        results: list[CheckResult] = []
        for file in files:
            try:
                valid = isinstance(parse_yaml_file(file), dict)
                detail = "Válido." if valid else "A raiz deve ser um objeto YAML."
                results.append(CheckResult(f"YAML: {file.name}", valid, detail))
            except Exception as error:
                results.append(CheckResult(f"YAML: {file.name}", False, str(error)))
        return results

    @staticmethod
    def _python() -> CheckResult:
        version = sys.version_info
        passed = version >= (3, 13)
        return CheckResult("Python", passed, f"{version.major}.{version.minor}.{version.micro}")

    @staticmethod
    def _command(name: str, executable: str) -> CheckResult:
        if not shutil.which(executable):
            return CheckResult(name, False, "Não encontrado no PATH.")
        try:
            output = subprocess.run(
                [executable, "--version"],
                capture_output=True,
                check=True,
                text=True,
                timeout=5,
            )
            return CheckResult(name, True, (output.stdout or output.stderr).strip())
        except (OSError, subprocess.SubprocessError) as error:
            return CheckResult(name, False, str(error))
