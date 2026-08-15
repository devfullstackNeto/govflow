"""Conversão do resumo Redmine em verificações compreensíveis pelo Runtime."""

from time import perf_counter

import httpx

from app.application.dto.runtime import CheckResult
from app.modules.redmine.application.pds_diagnostic_service import PdsDiagnosticService
from app.modules.redmine.application.read_service import RedmineReadService
from app.modules.redmine.client import RedmineClient
from app.modules.redmine.infrastructure.operational_diagnostics import operational_diagnostics
from app.modules.redmine.providers import RedmineProvider


def redmine_doctor_checks(base_url: str, api_key: str | None) -> list[CheckResult]:
    """Executa somente GETs e retorna métricas do Redmine configurado."""

    try:
        started_at = perf_counter()
        provider = RedmineProvider(RedmineClient(base_url, api_key))
        reader = RedmineReadService(provider)
        overview = reader.overview()
        elapsed_ms = round((perf_counter() - started_at) * 1000)
        projects, _, statuses = reader.demand_options()
        pilot_project = next(
            (project for project in projects if "piloto" in project.identifier.casefold()),
            projects[0] if projects else None,
        )
        trackers = reader.trackers()
        custom_fields = reader.custom_fields()
        snapshot = operational_diagnostics.snapshot()
        pds = PdsDiagnosticService().evaluate(statuses)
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
            CheckResult("Redmine: URL", True, base_url.rstrip("/")),
            CheckResult("Redmine: latência", True, f"{elapsed_ms} ms"),
            CheckResult("Redmine: API", True, "Disponível"),
            CheckResult(
                "Redmine: projeto piloto",
                pilot_project is not None,
                pilot_project.name if pilot_project else "Nenhum projeto retornado",
            ),
            CheckResult(
                "Redmine: tracker",
                bool(trackers),
                ", ".join(tracker.name for tracker in trackers) or "Nenhum tracker retornado",
            ),
            CheckResult("Redmine: custom fields", True, str(len(custom_fields))),
            CheckResult(
                "Redmine: statuses encontrados",
                True,
                ", ".join(status.name for status in statuses) or "Nenhum",
            ),
            CheckResult("Redmine: última escrita", True, snapshot.last_write or "Nenhuma"),
            CheckResult("Redmine: última leitura", True, snapshot.last_read or "Nenhuma"),
            CheckResult("Redmine: último erro", True, snapshot.last_error or "Nenhum"),
            CheckResult(
                "PDS workflow: macroestados",
                pds.macro_configured == pds.macro_total,
                f"{pds.macro_configured}/{pds.macro_total}",
            ),
            CheckResult(
                "PDS workflow: auxiliares",
                pds.auxiliary_configured == pds.auxiliary_total,
                f"{pds.auxiliary_configured}/{pds.auxiliary_total}",
            ),
            CheckResult(
                "PDS workflow: gates",
                pds.gates_implemented == pds.gates_total,
                f"{pds.gates_implemented}/{pds.gates_total}",
            ),
        ]
    except (KeyError, TypeError, ValueError, httpx.HTTPError) as error:
        operational_diagnostics.record_error(error)
        return [CheckResult("Redmine", False, f"Falha sanitizada: {type(error).__name__}")]
