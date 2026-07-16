"""Conversão do resumo Redmine em verificações compreensíveis pelo Runtime."""

from app.application.dto.runtime import CheckResult
from app.modules.redmine.application.read_service import RedmineReadService
from app.modules.redmine.client import RedmineClient
from app.modules.redmine.providers import RedmineProvider


def redmine_doctor_checks(base_url: str, api_key: str | None) -> list[CheckResult]:
    """Executa somente GETs e retorna métricas do Redmine configurado."""

    try:
        provider = RedmineProvider(RedmineClient(base_url, api_key))
        overview = RedmineReadService(provider).overview()
        version = overview.version or "Não informada pelo servidor"
        plugins = "Indisponível" if overview.plugins is None else str(overview.plugins)
        return [
            CheckResult("Redmine: versão", True, version),
            CheckResult("Redmine: projetos", True, str(overview.projects)),
            CheckResult("Redmine: usuários", True, str(overview.users)),
            CheckResult("Redmine: trackers", True, str(overview.trackers)),
            CheckResult("Redmine: papéis", True, str(overview.roles)),
            CheckResult("Redmine: status", True, str(overview.statuses)),
            CheckResult("Redmine: plugins", True, plugins),
        ]
    except Exception as error:
        return [CheckResult("Redmine", False, str(error))]
