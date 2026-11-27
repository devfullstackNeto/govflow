"""MVP FastAPI que consome casos de uso, sem acoplar templates ao cliente HTTP."""

import json
import logging
import re
import sqlite3
import uuid
from contextlib import asynccontextmanager
from dataclasses import asdict
from datetime import UTC, datetime
from functools import lru_cache
from pathlib import Path
from threading import Lock
from time import perf_counter
from urllib.parse import urlencode

import httpx
from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import ValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException

from app import __version__
from app.infrastructure.configuration import ConfigManager
from app.infrastructure.configuration.identity_policy import institutional, origin
from app.infrastructure.health_check import HealthCheck
from app.infrastructure.local_recovery import local_database_ready
from app.modules.engineering.service import (
    EngineeringService,
    EnterpriseArchitectUnavailableError,
)
from app.modules.governance import GovernanceService
from app.modules.identity import AuthorizationService, CurrentUser, DemoRole, IdentityService
from app.modules.identity.service import TrustedHeaderIdentityProvider
from app.modules.monitoring.policy import Policy
from app.modules.monitoring.store import MonitorStore
from app.modules.monitoring.worker import configured_projects
from app.modules.redmine.admin import AdminDoctor
from app.modules.redmine.application.command_service import RedmineCommandService
from app.modules.redmine.application.demand_service import CreateDemandUseCase
from app.modules.redmine.application.demand_tracker_resolver import (
    DemandTrackerNotFoundError,
    DemandTrackerResolver,
)
from app.modules.redmine.application.evidence_service import (
    AttachEvidenceUseCase,
    EvidenceAttachmentResult,
    EvidenceFile,
)
from app.modules.redmine.application.gate_service import GateBlockedError, GateService
from app.modules.redmine.application.governed_operations_service import (
    GovernedOperationsService,
)
from app.modules.redmine.application.project_demand_options_service import (
    ProjectDemandOptionsService,
    ProjectNotFoundError,
)
from app.modules.redmine.application.read_service import RedmineReadService
from app.modules.redmine.application.suspension_service import SuspensionService
from app.modules.redmine.application.workflow_service import (
    RedmineWorkflowService,
    WorkflowOutcomeConflict,
)
from app.modules.redmine.client import RedmineClient
from app.modules.redmine.domain import RedmineIssueCreationError, RedmineIssueUpdateError
from app.modules.redmine.providers import RedmineProvider
from app.modules.redmine.providers.issue_writer import IssueWriter
from app.web.dto.demand_wizard import DemandClassification, DemandNeed, DemandOrigin
from app.web.security import UNSAFE_METHODS, csrf_source_allowed, request_host_allowed
from app.web.services.acceptance_criteria_service import (
    AcceptanceCriteriaService,
    AcceptanceCriteriaValidationError,
)
from app.web.services.custom_field_mapping_service import (
    CustomFieldMapping,
    CustomFieldMappingService,
)
from app.web.services.demand_center_service import DemandCenterService, DemandFilters
from app.web.services.demand_draft_service import DemandDraftService
from app.web.services.demand_email_service import DemandEmailService, NewDemandTriageEmail
from app.web.services.demand_health_service import DemandHealthService
from app.web.services.demand_project_catalog_service import DemandProjectCatalogService
from app.web.services.demand_registration_validation_service import (
    DemandRegistrationValidationService,
)
from app.web.services.demand_traceability_service import DemandTraceabilityService
from app.web.services.demand_validation_service import DemandValidationService
from app.web.services.demand_wizard_service import DemandWizardService
from app.web.services.evidence_upload_service import (
    EvidenceBatchValidationError,
    EvidencePolicy,
    EvidenceUploadService,
)
from app.web.services.guided_experience_service import GuidedExperienceService
from app.web.services.institutional_catalog_service import InstitutionalCatalogService
from app.web.services.institutional_form_service import (
    InstitutionalFormService,
    InstitutionalFormValidationError,
)
from app.web.services.institutional_priority_service import (
    InstitutionalPriorityService,
    InstitutionalPriorityValidationError,
)
from app.web.services.kanban_service import KanbanService
from app.web.services.management_dashboard_service import (
    CUIABA,
    ManagementDashboardService,
)
from app.web.services.management_dashboard_service import (
    DashboardFilters as ManagementDashboardFilters,
)
from app.web.services.my_work_service import MyWorkService
from app.web.services.notification_service import NotificationService
from app.web.services.notification_store import NotificationStore
from app.web.services.operation_ledger import OperationLedger
from app.web.services.permissions_service import PermissionCatalogService
from app.web.services.process_document_service import ProcessDocumentService
from app.web.services.product_experience_service import ProductExperienceService
from app.web.services.project_center_service import ProjectCenterService
from app.web.services.role_experience_service import RoleExperienceService
from app.web.services.scoped_redmine_reader import ScopedRedmineReader

BASE_DIR = Path(__file__).parent
templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))
@asynccontextmanager
async def _lifespan(_app):
    try:
        settings = ConfigManager().load()
    except Exception:
        raise RuntimeError("Configuração GovFlow inválida. Execute govflow validate.") from None
    if institutional(settings):
        try:
            NotificationStore(settings.notification_store_path)
            _operation_ledger(settings).initialize()
        except (OSError, sqlite3.Error) as error:
            logger.error("event=local_store_startup_failure type=%s", type(error).__name__)
    logger.info("event=web_started version=%s", __version__)
    try:
        yield
    finally:
        logger.info("event=web_stopped")


app = FastAPI(title="GovFlow", lifespan=_lifespan)
app.mount("/static", StaticFiles(directory=str(BASE_DIR / "static")), name="static")
logger = logging.getLogger("govflow.web")
_demand_project_catalog = DemandProjectCatalogService()


def _evidence_policy() -> EvidencePolicy:
    settings = ConfigManager().load()
    return EvidencePolicy(
        max_file_size=getattr(settings, "upload_max_file_size", 10 * 1024 * 1024),
        max_files=getattr(settings, "upload_max_files", 10),
        max_total_size=getattr(settings, "upload_max_total_size", 50 * 1024 * 1024),
    )


def _drafts() -> DemandDraftService:
    settings = ConfigManager().load()
    return DemandDraftService(Path(getattr(
        settings, "draft_store_path", ".govflow/demand-drafts.json",
    )))


def _operation_ledger(settings) -> OperationLedger:
    return OperationLedger(Path(getattr(
        settings, "operation_store_path", ".govflow/operations.sqlite3",
    )))


def _validated_evidence_files(files: object) -> list[EvidenceFile]:
    if not isinstance(files, list):
        return []
    policy = _evidence_policy()
    selected = [item for item in files if item.filename]
    if len(selected) > policy.max_files:
        raise EvidenceBatchValidationError({
            "__batch__": f"Selecione no máximo {policy.max_files} arquivos por operação."
        })
    raw_files = []
    total = 0
    for item in selected:
        content = item.file.read(min(policy.max_file_size, policy.max_total_size - total) + 1)
        total += len(content)
        if total > policy.max_total_size:
            raise EvidenceBatchValidationError({
                "__total__": "O conjunto de arquivos excede o limite total da operação."
            })
        raw_files.append((item.filename, item.content_type, content))
    return EvidenceUploadService(policy).validate_many(raw_files)


@app.middleware("http")
async def operational_headers(request: Request, call_next):
    """Enforce the configured browser boundary before invoking protected routes."""
    supplied = request.headers.get("X-Correlation-ID", "")
    correlation_id = supplied if re.fullmatch(
        r"[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}", supplied
    ) else str(uuid.uuid4())
    request.state.correlation_id = correlation_id
    started = perf_counter()
    health = request.url.path in {"/health/live", "/health/ready", "/health/worker"}
    liveness = request.url.path == "/health/live" and request.method == "GET"
    secure = False
    settings = None
    if not liveness:
        try:
            settings = ConfigManager().load()
            request.state.settings = settings
        except Exception:
            pass
    if liveness:
        response = await call_next(request)
    elif settings is None:
        logger.error("event=config_rejected correlation=%s", correlation_id)
        response = Response("Configuração indisponível.", status_code=503)
    elif not health and not request_host_allowed(request, settings):
        logger.warning("event=host_denied correlation=%s", correlation_id)
        response = Response("Host não autorizado.", status_code=400)
    else:
        public = origin(getattr(settings, "public_origin", None) or "")
        if public and not health:
            request.scope["scheme"] = public[0]
        secure = request.scope["scheme"] == "https"
        if not csrf_source_allowed(request, settings):
            logger.warning("event=csrf_denied correlation=%s", correlation_id)
            response = Response("Origem da requisição não confirmada.", status_code=403)
        elif (
            not health and not request.url.path.startswith("/static/")
            and not settings.demo_mode and not _current_user(request).authenticated
        ):
            reason = getattr(request.state, "identity_failure", "identity_denied")
            logger.warning("event=%s correlation=%s", reason, correlation_id)
            status = 503 if reason == "identity_unavailable" else 403
            response = Response("Acesso institucional indisponível.", status_code=status)
        else:
            response = await call_next(request)
            endpoint = getattr(request.scope.get("route"), "name", "unknown")
            if response.status_code in {401, 403} or (
                response.status_code == 404 and endpoint in {"project_cockpit", "notification_open"}
            ):
                logger.warning(
                    "event=access_denied route=%s correlation=%s", endpoint, correlation_id
                )
            elif request.method in UNSAFE_METHODS or endpoint == "admin_infrastructure":
                logger.info(
                    "event=protected_operation route=%s status=%s correlation=%s",
                    endpoint, response.status_code, correlation_id,
                )
    response.headers["X-Correlation-ID"] = correlation_id
    if not request.url.path.startswith("/static/"):
        logger.info(
            "event=http_request route=%s status=%s elapsed_ms=%.1f correlation=%s",
            getattr(request.scope.get("route"), "name", "unknown"),
            response.status_code, (perf_counter() - started) * 1000, correlation_id,
        )
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "same-origin"
    response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
    if settings is not None and institutional(settings):
        response.headers["Cache-Control"] = "no-store"
        if secure:
            response.headers["Strict-Transport-Security"] = "max-age=31536000"
    token = getattr(request.state, "identity_session_token", None)
    if settings is not None:
        cookie = getattr(settings, "identity_session_cookie", "govflow_identity_session")
        if token:
            response.set_cookie(
                cookie, token, max_age=getattr(settings, "identity_session_ttl", 8 * 60 * 60),
                httponly=True, secure=secure, samesite="lax",
            )
            logger.info("event=identity_session_issued correlation=%s", correlation_id)
        elif getattr(request.state, "identity_clear_session", False):
            response.delete_cookie(cookie, httponly=True, secure=secure, samesite="lax")
    return response


@app.exception_handler(StarletteHTTPException)
def friendly_http_error(request: Request, error: StarletteHTTPException):
    is_command = (
        request.method == "POST"
        and request.url.path.startswith("/demands/")
        and request.url.path.endswith("/commands")
    )
    if request.url.path.startswith("/api/"):
        return JSONResponse({"detail": error.detail}, status_code=error.status_code)
    if is_command:
        error_codes = {
            403: "forbidden",
            404: "not_found",
            409: "conflict",
            422: "invalid_command",
            503: "redmine_unavailable",
        }
        return JSONResponse(
            {
                "ok": False,
                "error": error_codes.get(error.status_code, "request_failed"),
                "message": str(error.detail),
                "details": [],
            },
            status_code=error.status_code,
        )
    messages = {
        403: (
            "Acesso não permitido",
            "Seu perfil não possui permissão para esta ação.",
            "Solicite acesso ao responsável institucional.",
        ),
        404: (
            "Página não encontrada",
            "O conteúdo solicitado não existe ou não está mais disponível.",
            "Confira o endereço ou retorne à página anterior.",
        ),
        408: (
            "Tempo de resposta excedido",
            "A integração demorou mais que o esperado.",
            "Tente novamente; se persistir, consulte o diagnóstico.",
        ),
        503: (
            "Serviço temporariamente indisponível",
            "O Redmine ou outro provider não respondeu.",
            "Consulte o diagnóstico antes de repetir a operação.",
        ),
    }
    title, message, action = messages.get(
        error.status_code,
        (
            "Não foi possível concluir",
            str(error.detail),
            "Tente novamente ou retorne ao Dashboard.",
        ),
    )
    return templates.TemplateResponse(
        request=request,
        name="error_page.html",
        context=_context(
            request,
            refresh_notifications=False,
            status_code=error.status_code,
            error_title=title,
            error_message=message,
            error_action=action,
            action_url="/environment" if error.status_code in {408, 503} else "/",
            action_label="Abrir diagnóstico"
            if error.status_code in {408, 503}
            else "Voltar ao início",
        ),
        status_code=error.status_code,
    )


@app.exception_handler(httpx.HTTPError)
@app.exception_handler(json.JSONDecodeError)
def redmine_http_error(request: Request, error: httpx.HTTPError | json.JSONDecodeError):
    status = error.response.status_code if isinstance(error, httpx.HTTPStatusError) else None
    logger.warning(
        "Falha de integração Redmine: type=%s status=%s route=%s correlation=%s",
        type(error).__name__,
        status,
        getattr(request.scope.get("route"), "name", "unknown"),
        getattr(request.state, "correlation_id", "unknown"),
    )
    if request.url.path.startswith("/api/"):
        return JSONResponse(
            {"detail": "Redmine indisponível ou resposta recusada. Tente novamente."},
            status_code=503,
        )
    return HTMLResponse(
        '<!doctype html><html lang="pt-BR"><meta charset="utf-8">'
        '<title>Integração indisponível · GovFlow</title>'
        '<main role="alert"><h1>Redmine indisponível</h1>'
        '<p>Não foi possível consultar o Redmine. Atualize a página para tentar novamente.</p>'
        '<a href="/">Voltar ao início</a></main></html>',
        status_code=503,
    )


@app.get("/health/live")
def health_live():
    return {"application": "up"}


@app.get("/health/worker")
def health_worker():
    settings = ConfigManager().load()
    status = "not_configured"
    if configured_projects(settings):
        status = MonitorStore.operational_status(
            settings.notification_store_path, int(datetime.now(UTC).timestamp()),
            settings.monitor_stale_seconds, settings.monitor_backlog_seconds,
        )
    return JSONResponse(
        {"worker": status},
        status_code=200 if status in {"up", "disabled", "not_configured"} else 503,
    )


@app.get("/health/ready")
def health_ready():
    settings = ConfigManager().load()
    if institutional(settings) and not (
        local_database_ready(settings.notification_store_path, "notifications")
        and local_database_ready(settings.operation_store_path, "operations")
    ):
        return JSONResponse(
            {"application": "up", "storage": "unavailable", "ready": False}, status_code=503,
        )
    if not settings.redmine_url or not settings.redmine_api_key:
        return JSONResponse(
            {"application": "up", "redmine": "not_configured", "ready": False},
            status_code=503,
        )
    try:
        response = httpx.get(
            f"{str(settings.redmine_url).rstrip('/')}/issues.json",
            params={"limit": 1},
            headers={"X-Redmine-API-Key": settings.redmine_api_key},
            timeout=3,
        )
        response.raise_for_status()
        payload = response.json()
        if not isinstance(payload, dict) or not isinstance(payload.get("issues"), list):
            raise ValueError("Resposta Redmine inválida")
    except (httpx.HTTPError, ValueError) as error:
        logger.warning("Healthcheck Redmine indisponível: %s", type(error).__name__)
        return JSONResponse(
            {"application": "up", "redmine": "down", "ready": False},
            status_code=503,
        )
    return {"application": "up", "redmine": "up", "ready": True}


def _services() -> tuple[RedmineReadService | None, CreateDemandUseCase | None, str | None]:
    settings = ConfigManager().load()
    redmine_url = getattr(settings, "redmine_url", None)
    if not redmine_url:
        return None, None, None
    reader = RedmineReadService(
        RedmineProvider(RedmineClient(redmine_url, getattr(settings, "redmine_api_key", None)))
    )
    writer = None
    try:
        tracker_id = DemandTrackerResolver().resolve(
            reader.trackers(),
            tracker_name=getattr(settings, "redmine_tracker_name", "Demanda"),
            configured_id=getattr(settings, "redmine_tracker_id", None),
        )
    except (DemandTrackerNotFoundError, httpx.HTTPError, KeyError, TypeError, ValueError):
        tracker_id = None
    if tracker_id is not None:
        writer = CreateDemandUseCase(
            IssueWriter(redmine_url, getattr(settings, "redmine_api_key", None)),
            tracker_id,
        )
    return reader, writer, redmine_url.rstrip("/")


def _issue_writer_for(settings: object, user: CurrentUser) -> IssueWriter:
    """Propaga autoria real ao Redmine sem alterar o comportamento do modo demo."""

    return IssueWriter(
        str(getattr(settings, "redmine_url")),
        getattr(settings, "redmine_api_key", None),
        None,
        user.login if user.authenticated and not user.demo else None,
        user.redmine_user_id if user.authenticated and not user.demo else None,
    )


def _read_services(request: Request):
    """Keep the technical reader for identity resolution and scope portal reads."""
    services = getattr(request.state, "read_services", None)
    if services is None:
        reader, writer, base_url = _request_services(request)
        user = _current_user(request)
        if reader is not None and not user.demo:
            reader = ScopedRedmineReader(reader, user)
        services = request.state.read_services = reader, writer, base_url
    return services


def _request_services(request: Request):
    services = getattr(request.state, "technical_services", None)
    if services is None:
        services = request.state.technical_services = _services()
    return services


def _request_settings(request: Request):
    settings = getattr(request.state, "settings", None)
    return settings if settings is not None else ConfigManager().load()


def _identity_enforced(settings: object) -> bool:
    """Fora do demo, ausência de provider não libera dados nem mutações."""

    return not bool(getattr(settings, "demo_mode", False))


def _projects_for_user(projects: object, user: CurrentUser) -> tuple[object, ...]:
    values = tuple(projects) if projects else ()
    if user.demo or not user.authenticated:
        return values
    return tuple(
        project for project in values if int(getattr(project, "id", 0)) in user.project_ids
    )


def _notify_new_demand_for_triage(
    request: Request,
    reader: RedmineReadService | None,
    *,
    issue_id: int,
    fallback_title: str,
    fallback_project: str,
    requester: str,
) -> None:
    """Dispara notificação opcional sem alterar o resultado da criação PDS."""

    settings = ConfigManager().load()
    if not settings.demo_mode:
        return
    service = DemandEmailService(settings)
    if not service.configured:
        logger.info("Notificação SMTP não executada: configuração indisponível.")
        return
    if reader is None:
        logger.warning("Notificação SMTP não executada: releitura da issue indisponível.")
        return
    try:
        confirmed = reader.issue(issue_id)
        status = getattr(confirmed, "status", None) or {}
        project = getattr(confirmed, "project", None) or {}
        status_name = str(
            status.get("name") if isinstance(status, dict) else getattr(status, "name", "")
        )
        project_name = str(
            project.get("name")
            if isinstance(project, dict)
            else getattr(project, "name", fallback_project)
        )
        title = str(getattr(confirmed, "subject", None) or fallback_title)
    except (httpx.HTTPError, KeyError, TypeError, ValueError, AttributeError) as error:
        logger.warning(
            "Notificação SMTP não executada para issue=%s: releitura falhou tipo=%s.",
            issue_id,
            type(error).__name__,
        )
        return
    service.notify_new_for_triage(
        NewDemandTriageEmail(
            issue_id=issue_id,
            title=title,
            project=project_name or fallback_project,
            requester=requester,
            status=status_name,
            demand_url=f"{str(request.base_url).rstrip('/')}/demands/{issue_id}",
        )
    )


@lru_cache(maxsize=8)
def _notification_service(path: Path) -> NotificationService:
    return NotificationService(path)


def _sync_notifications(reader: RedmineReadService | None, issue: object | int) -> None:
    """Projeta a releitura confirmada; falha da Central não bloqueia o PDS."""

    if reader is None:
        return
    settings = ConfigManager().load()
    path = Path(getattr(settings, "notification_store_path", ".govflow/notifications.sqlite3"))
    try:
        confirmed = reader.issue(issue) if isinstance(issue, int) else issue
        _notification_service(path).sync_issue(reader, confirmed, demo=settings.demo_mode)
    except (AttributeError, KeyError, TypeError, ValueError, OSError, httpx.HTTPError) as error:
        logger.warning("Projeção de notificação indisponível: %s", type(error).__name__)


def _context(
    request: Request, *, refresh_notifications: bool = True, **values: object
) -> dict[str, object]:
    settings = _request_settings(request)
    path = request.url.path
    page = (
        "new_demand"
        if path == "/demands/new"
        else "demand_detail"
        if path.startswith("/demands/")
        else "demands"
        if path == "/demands"
        else "project"
        if path == "/portfolio" or path == "/projects" or path.startswith("/projects/")
        else "traceability"
        if path.startswith("/governance/traceability/")
        else "governance"
        if path.startswith("/governance")
        else "engineering"
        if path.startswith("/engineering")
        else "admin"
        if path.startswith("/admin") or path == "/environment"
        else "dashboard"
        if path in {"/", "/my-work", "/activities", "/search"}
        else None
    )
    guide_service = GuidedExperienceService()
    current_user = _current_user(request)
    notification_service = _notification_service(
        Path(getattr(settings, "notification_store_path", ".govflow/notifications.sqlite3"))
    )
    if refresh_notifications and current_user.authenticated:
        notification_service.refresh_recent(_read_services(request)[0], current_user)
    top_notifications, unread_count = _notification_summary(request, notification_service)
    return {
        "request": request,
        "demo_mode": settings.demo_mode,
        "presentation_mode": settings.presentation_mode,
        "page_guide": guide_service.guide_for(page),
        "glossary": guide_service.glossary(),
        "current_user": current_user,
        "role_experience": RoleExperienceService().for_user(current_user),
        "demo_roles": tuple(DemoRole),
        "top_notifications": top_notifications[:5],
        "top_notification_count": unread_count,
        "top_notifications_are_demo": settings.demo_mode,
        **values,
    }


@app.post("/demo/role")
def select_demo_role(
    request: Request,
    role: DemoRole = Form(...),
    next_url: str = Form("/"),
):
    """Altera somente o perfil visual do ambiente de demonstração."""

    if not ConfigManager().load().demo_mode:
        raise HTTPException(status_code=403, detail="O simulador está desabilitado.")
    safe_next_url = (
        next_url if next_url.startswith("/") and not next_url.startswith("//")
        and "\\" not in next_url and all(ord(char) >= 32 for char in next_url)
        else "/"
    )
    response = RedirectResponse(safe_next_url, status_code=303)
    response.set_cookie(
        "govflow_demo_role",
        role.value,
        httponly=True,
        samesite="lax",
        secure=request.url.scheme == "https",
        max_age=8 * 60 * 60,
    )
    return response


@lru_cache(maxsize=1)
def _demo_spec() -> dict[str, object]:
    from app.infrastructure.parsers import parse_yaml_file

    path = Path("configs/sema/demo/golden_path.yaml")
    document = parse_yaml_file(path)
    return document["spec"] if isinstance(document, dict) else {}


def _governance() -> GovernanceService:
    return GovernanceService(_demo_spec())


def _demand_key(subject: str) -> str | None:
    return next((key for key in _governance().demands if key in subject), None)


def _engineering_service() -> EngineeringService:
    return EngineeringService(ConfigManager().load())


def _current_user(request: Request) -> CurrentUser:
    cached = getattr(request.state, "current_user", None)
    if cached is not None:
        return cached
    settings = _request_settings(request)
    if not settings.demo_mode:
        trusted = TrustedHeaderIdentityProvider(settings).authenticate(request)
        try:
            reader = _request_services(request)[0] if trusted else None
            resolution = IdentityService(settings).resolve(request, reader)
        except (httpx.HTTPError, OSError, ValueError, TypeError):
            request.state.identity_failure = "identity_unavailable"
            request.state.current_user = IdentityService.anonymous()
            return request.state.current_user
        request.state.identity_failure = resolution.reason
        request.state.identity_clear_session = resolution.clear_session
        request.state.current_user = resolution.user
        if resolution.session_token:
            request.state.identity_session_token = resolution.session_token
        return resolution.user
    try:
        role = DemoRole(request.cookies.get("govflow_demo_role", DemoRole.VALIDADOR.value))
    except ValueError:
        role = DemoRole.VALIDADOR
    request.state.current_user = CurrentUser("Usuário de demonstração", role)
    return request.state.current_user


def _optional_query_id(value: str | None) -> int | None:
    """Interpreta filtro ausente, vazio ou inválido como não selecionado."""

    if value is None or not value.strip():
        return None
    try:
        parsed = int(value)
    except ValueError:
        return None
    return parsed if parsed > 0 else None


def _attach_process_document_for_completed_action(
    reader: RedmineReadService,
    writer: IssueWriter,
    issue_id: int,
    document_key: str,
    actor: str,
) -> str | None:
    """Usa o gerador existente e nunca bloqueia a transição já confirmada."""

    try:
        issue = reader.issue(issue_id)
        service = ProcessDocumentService()
        document = next(
            (item for item in service.catalog(issue) if item.definition.key == document_key),
            None,
        )
        if document is None or not document.current:
            return "Documento institucional ainda não disponível nesta etapa."
        if document.version is not None:
            return None
        filename = service.next_filename(issue, document_key)
        data = service.data(issue, document_key, actor)
        writer.upload_and_attach(
            issue_id,
            service.render_pdf(data),
            filename,
            notes=f"{data.title} gerado e anexado por {actor}.",
        )
        confirmed = reader.issue(issue_id)
        if not any(
            str(getattr(item, "filename", "")).casefold() == filename.casefold()
            for item in confirmed.attachments or []
        ):
            return "Documento gerado, mas a anexação não foi confirmada no Redmine."
    except (
        RedmineIssueUpdateError,
        httpx.HTTPError,
        AttributeError,
        KeyError,
        TypeError,
        ValueError,
    ) as error:
        logger.warning(
            "Falha sanitizada ao anexar documento institucional: %s",
            type(error).__name__,
        )
        return "A etapa foi concluída, mas o documento institucional ficou pendente."
    return None


@app.get("/api/institutional-priority/wsjf")
def institutional_priority_wsjf(
    business_value: int,
    urgency: int,
    risk_reduction: int,
    size: int,
):
    try:
        result = InstitutionalPriorityService().calculate(
            business_value,
            urgency,
            risk_reduction,
            size,
        )
    except InstitutionalPriorityValidationError as error:
        return JSONResponse({"ok": False, "message": str(error)}, status_code=422)
    return {
        "ok": True,
        "score": result.formatted_score,
        "recommendation": result.recommendation,
        "components": {
            "business_value": result.business_value,
            "urgency": result.urgency,
            "risk_reduction": result.risk_reduction,
            "size": result.size,
        },
    }


_COMMAND_LOCKS = tuple(Lock() for _ in range(128))


@app.post("/demands/{issue_id}/commands")
async def update_demand(
    request: Request,
    issue_id: int,
    action: str = Form(...),
    subject: str | None = Form(None),
    description: str | None = Form(None),
    priority_id: int | None = Form(None),
    assigned_to_id: int | None = Form(None),
    tracker_id: int | None = Form(None),
    custom_fields_json: str | None = Form(None),
    notes: str | None = Form(None),
    reason: str | None = Form(None),
    evidence_applicable: bool = Form(False),
    evidence_reference: str | None = Form(None),
    unblock_owner: str | None = Form(None),
    original_issue_id: int | None = Form(None),
    expected_updated_on: str | None = Form(None),
    expected_status: str | None = Form(None),
):
    reader, _, _ = _read_services(request)
    settings = ConfigManager().load()
    if reader is None or not settings.redmine_url:
        raise HTTPException(status_code=503, detail="Redmine indisponível.")
    raw_form = await request.form()
    institutional_values = {
        key.removeprefix("record__"): str(value)
        for key, value in raw_form.multi_items()
        if key.startswith("record__")
    }
    criteria_json = raw_form.get("acceptance_criteria_json")
    try:
        custom_fields = json.loads(custom_fields_json) if custom_fields_json else None
    except json.JSONDecodeError as error:
        raise HTTPException(
            status_code=422,
            detail="Os campos personalizados são inválidos.",
        ) from error
    if custom_fields is not None and (
        not isinstance(custom_fields, list)
        or not all(isinstance(item, dict) for item in custom_fields)
    ):
        raise HTTPException(
            status_code=422,
            detail="Os campos personalizados devem ser uma lista de valores.",
        )
    changes = {
        key: value
        for key, value in {
            "subject": subject,
            "description": description,
            "priority_id": priority_id,
            "assigned_to_id": assigned_to_id,
            "tracker_id": tracker_id,
            "custom_fields": custom_fields,
        }.items()
        if value is not None
    }
    # The local lock also covers demo requests. Institutional workers share a durable claim.
    command_lock = _COMMAND_LOCKS[issue_id % len(_COMMAND_LOCKS)]
    ledger = None
    claimed = False
    uncertain = False
    command_lock.acquire()
    try:
        user = _current_user(request)
        current_issue = reader.issue(issue_id)
        if not user.demo:
            ledger = _operation_ledger(settings)
            claimed = ledger.claim_issue(issue_id)
            if not claimed:
                raise HTTPException(
                    status_code=409,
                    detail="A demanda tem uma operação em curso ou pendente de conferência.",
                )
            current_issue = reader.issue(issue_id)
        command = RedmineCommandService(_issue_writer_for(settings, user), reader, current_issue)
        if (
            expected_updated_on is not None
            and expected_updated_on != (current_issue.updated_on or "")
        ) or (
            expected_status is not None
            and expected_status != str(current_issue.status.get("name") or "")
        ):
            raise HTTPException(
                status_code=409,
                detail="A demanda foi alterada. Atualize a página antes de tentar novamente.",
            )
        if expected_updated_on is None and request.headers.get("sec-fetch-site"):
            raise HTTPException(
                status_code=409,
                detail="Atualize a página antes de registrar esta ação.",
            )
        if action in InstitutionalFormService().forms() and not AuthorizationService().can(
            user, action, current_issue
        ):
            raise PermissionError(f"{user.role} não possui permissão para {action}.")
        permitted_actions = {
            item.action
            for item in RoleExperienceService().contextual_actions(
                user,
                str(current_issue.status.get("name") or ""),
                current_issue,
            )
        }
        if action in InstitutionalFormService().forms() and action not in permitted_actions:
            raise PermissionError(
                "Seu perfil ou o status atual não permite esta decisão institucional."
            )
        if criteria_json is not None:
            criteria = AcceptanceCriteriaService().from_json(str(criteria_json))
            institutional_values["acceptance_criteria"] = AcceptanceCriteriaService().serialize(
                criteria
            )
        priority_id_from_decision = None
        if action == "prioritize":
            InstitutionalPriorityService().normalize_record(institutional_values)
            final_priority_id = institutional_values.get("final_priority", "").strip()
            priorities = reader.demand_options()[1]
            try:
                selected_priority_id = int(final_priority_id)
            except (TypeError, ValueError):
                selected_priority_id = None
            priority = next(
                (
                    item
                    for item in priorities
                    if selected_priority_id is not None
                    and int(getattr(item, "id")) == selected_priority_id
                ),
                None,
            )
            if priority is None:
                raise InstitutionalPriorityValidationError(
                    "A prioridade final deve corresponder ao catálogo atual do Redmine."
                )
            priority_id_from_decision = int(priority.id)
            institutional_values["final_priority"] = str(priority.name)
        institutional_record = InstitutionalFormService().record(
            action,
            institutional_values,
            current_issue.custom_fields or [],
            user.name,
        )
        if institutional_record is not None:
            if changes or notes:
                raise ValueError("Envie somente os campos do formulário institucional.")
            record_changes: dict[str, object] = {"notes": institutional_record.notes}
            if institutional_record.custom_fields:
                record_changes["custom_fields"] = institutional_record.custom_fields
            if priority_id_from_decision is not None:
                record_changes["priority_id"] = priority_id_from_decision
            issue = command.transition(
                issue_id, user, action, reason, record_changes=record_changes
            ).issue
        elif notes:
            if action != "comment":
                raise ValueError("Use a ação de comentário para enviar uma nota avulsa.")
            issue = command.comment(issue_id, user, notes)
        elif changes:
            issue = command.update(issue_id, user, action, changes)
        elif action in {
            "cancel",
            "block",
            "complement_demand",
            "request_complement",
            "mark_duplicate",
            "reject",
            "reopen",
            "suspend_demand",
            "resume_demand",
        }:
            operations = GovernedOperationsService(
                RedmineWorkflowService(command.writer, command.reader, expected_issue=current_issue)
            )
            if action == "cancel":
                issue = operations.cancel(issue_id, user, reason or "")
            elif action == "block":
                issue = operations.block(issue_id, user, reason or "", unblock_owner)
            elif action == "request_complement":
                issue = operations.request_complement(issue_id, user, reason or "")
            elif action == "complement_demand":
                issue = operations.complement_demand(issue_id, user, reason or "")
            elif action == "mark_duplicate":
                issue = operations.mark_duplicate(
                    issue_id, user, original_issue_id, reason or ""
                )
            elif action == "reject":
                issue = operations.reject(issue_id, user, reason or "")
            elif action == "suspend_demand":
                issue = operations.suspend(issue_id, user, reason or "")
            elif action == "resume_demand":
                issue = operations.resume_suspended(
                    issue_id, user, reason or "", evidence_applicable, evidence_reference
                )
            else:
                issue = operations.reopen(issue_id, user, reason or "")
        elif action in {
            "triage",
            "analyze",
            "refine",
            "prioritize",
            "plan",
            "start_execution",
            "resume_execution",
            "send_to_validation",
            "technical_validate",
            "homologate",
            "homologate_with_reservation",
            "reject_homologation",
            "block_homologation",
            "deploy",
            "send_to_receipt",
            "record_receipt",
            "correct_delivery",
            "reject_to_correction",
        }:
            issue = command.transition(issue_id, user, action, reason).issue
        else:
            raise ValueError("Informe uma alteração ou uma transição institucional válida.")
    except GateBlockedError as error:
        return JSONResponse(
            {
                "ok": False,
                "error": "gate_blocked",
                "message": str(error),
                "details": [
                    requirement.message
                    for requirement in error.evaluation.requirements
                    if not requirement.passed
                ],
            },
            status_code=409,
        )
    except InstitutionalFormValidationError as error:
        return JSONResponse(
            {
                "ok": False,
                "error": "institutional_form_invalid",
                "message": str(error),
                "details": list(error.errors.values()),
                "field_errors": error.errors,
            },
            status_code=422,
        )
    except InstitutionalPriorityValidationError as error:
        return JSONResponse(
            {
                "ok": False,
                "error": "institutional_priority_invalid",
                "message": str(error),
                "details": [str(error)],
                "field_errors": {"final_priority": str(error)},
            },
            status_code=422,
        )
    except PermissionError as error:
        raise HTTPException(status_code=403, detail=str(error)) from error
    except RedmineIssueUpdateError as error:
        uncertain = error.uncertain
        status_code = error.status_code or 503
        raise HTTPException(status_code=status_code, detail=error.user_message) from error
    except WorkflowOutcomeConflict as error:
        uncertain = True
        raise HTTPException(
            status_code=409, detail="Estado divergente no Redmine. Confira o histórico oficial.",
        ) from error
    except (httpx.HTTPError, sqlite3.Error, KeyError, TypeError) as error:
        raise HTTPException(
            status_code=503,
            detail="Não foi possível confirmar a ação. Consulte a demanda antes de reenviar.",
        ) from error
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    finally:
        if claimed and not uncertain:
            try:
                ledger.release_issue(issue_id)
            except sqlite3.Error:
                logging.getLogger(__name__).error("Falha ao liberar reserva de comando Redmine")
        command_lock.release()
    document_warning = None
    if institutional_record is not None and institutional_record.document:
        document_warning = _attach_process_document_for_completed_action(
            reader,
            command.writer,
            issue_id,
            institutional_record.document,
            user.name,
        )
    _sync_notifications(reader, issue)
    status_name = str(issue.status.get("name") or "Atualizado")
    messages = {
        "triage": "Demanda encaminhada para triagem.",
        "analyze": "Demanda encaminhada para análise.",
        "prioritize": "Priorização concluída; demanda mantida como Priorizada.",
        "plan": "Planejamento autorizado.",
    }
    return {
        "ok": True,
        "issue_id": issue.id,
        "status": status_name,
        "message": messages.get(action, "Ação registrada no Redmine."),
        "document_warning": document_warning,
        "issue": issue.model_dump(),
    }


@app.get("/glossary")
def institutional_glossary(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="glossary.html",
        context=_context(request),
    )


@app.get("/api/search")
def global_search_api(q: str = ""):
    service = ProductExperienceService()
    rows = service.search(q, _demo_spec(), _governance().snapshots())
    return {"query": q, "results": [asdict(row) for row in rows]}


@app.get("/search")
def global_search(request: Request, q: str = ""):
    rows = ProductExperienceService().search(q, _demo_spec(), _governance().snapshots())
    return templates.TemplateResponse(
        request=request,
        name="global_search.html",
        context=_context(request, query=q, results=rows),
    )


@app.get("/my-work")
def my_work(request: Request):
    reader, _, _ = _read_services(request)
    current_user = _current_user(request)
    data = MyWorkService().build(reader, current_user)
    return templates.TemplateResponse(
        request=request,
        name="my_work.html",
        context=_context(
            request,
            work=data,
            drafts=_drafts().list_for(current_user.storage_key),
        ),
    )


def _notification_visible(request: Request, item) -> bool:
    user = _current_user(request)
    if user.demo:
        return True
    cache = getattr(request.state, "notification_visibility", None)
    if cache is None:
        cache = request.state.notification_visibility = {}
    journal = item.source.removeprefix("Redmine journal #") if (
        item.source.startswith("Redmine journal #")
    ) else None
    key = item.issue_id, item.project_id, journal
    if key not in cache:
        reader, _, _ = _read_services(request)
        try:
            cache[key] = reader is not None and reader.can_view_notification_issue(*key)
        except (
            httpx.HTTPError, StarletteHTTPException, AttributeError,
            KeyError, TypeError, ValueError,
        ):
            cache[key] = False
    return cache[key]


def _visible_notifications(request: Request, service, **filters):
    user = _current_user(request)
    if not user.demo:
        filters["limit"] = min(filters.get("limit", 50), 50)
    return tuple(
        item for item in service.list_for(user, **filters) if _notification_visible(request, item)
    )


def _notification_summary(request: Request, service):
    user = _current_user(request)
    if user.demo:
        return service.list_for(user, unread_only=True, limit=5), service.unread_count(user)
    items = _visible_notifications(request, service, unread_only=True, limit=50)
    return items[:5], len(items)


@app.get("/activities")
def activity_center(request: Request):
    service = ProductExperienceService()
    snapshots = _governance().snapshots()
    settings = ConfigManager().load()
    notifications_service = _notification_service(
        Path(getattr(settings, "notification_store_path", ".govflow/notifications.sqlite3"))
    )
    user = _current_user(request)
    notifications_service.refresh_recent(_read_services(request)[0], user)
    return templates.TemplateResponse(
        request=request,
        name="activities.html",
        context=_context(
            request,
            activities=service.activities(snapshots),
            notifications=_visible_notifications(
                request, notifications_service, unread_only=True, limit=20
            ),
        ),
    )


@app.get("/notifications")
def notification_center(
    request: Request,
    view: str = "unread",
    kind: str | None = None,
    project_id: int | None = None,
    severity: str | None = None,
    period: int | None = None,
):
    settings = ConfigManager().load()
    user = _current_user(request)
    service = _notification_service(
        Path(getattr(settings, "notification_store_path", ".govflow/notifications.sqlite3"))
    )
    service.refresh_recent(_read_services(request)[0], user)
    period = period if period in {7, 30, 90} else None
    items = _visible_notifications(
        request, service, unread_only=view != "all", kind=kind, project_id=project_id,
        severity=severity, period_days=period,
    )
    catalog = _visible_notifications(request, service, limit=500)
    return templates.TemplateResponse(
        request=request,
        name="notifications.html",
        context=_context(
            request,
            notifications=items,
            unread_count=_notification_summary(request, service)[1],
            notification_kinds=tuple(sorted({item.kind for item in catalog})),
            notification_projects=tuple(sorted(
                {(item.project_id, item.project) for item in catalog},
                key=lambda value: value[1],
            )),
            filters={
                "view": view, "kind": kind, "project_id": project_id,
                "severity": severity, "period": period,
            },
        ),
    )


@app.post("/notifications/{notification_id}/read")
def notification_mark_read(request: Request, notification_id: int):
    settings = ConfigManager().load()
    service = _notification_service(
        Path(getattr(settings, "notification_store_path", ".govflow/notifications.sqlite3"))
    )
    user = _current_user(request)
    item = service.get_for(user, notification_id)
    if item is None or not _notification_visible(request, item) or not service.mark_read(
        user, notification_id
    ):
        raise HTTPException(status_code=404, detail="Notificação não encontrada.")
    return RedirectResponse("/notifications", status_code=303)


@app.post("/notifications/read-all")
def notifications_mark_all_read(request: Request):
    settings = ConfigManager().load()
    service = _notification_service(
        Path(getattr(settings, "notification_store_path", ".govflow/notifications.sqlite3"))
    )
    user = _current_user(request)
    if user.demo:
        service.mark_all_read(user)
    else:
        for item in _visible_notifications(request, service, unread_only=True):
            service.mark_read(user, item.id)
    return RedirectResponse("/notifications", status_code=303)


@app.get("/notifications/{notification_id}/open")
def notification_open(request: Request, notification_id: int):
    settings = ConfigManager().load()
    service = _notification_service(
        Path(getattr(settings, "notification_store_path", ".govflow/notifications.sqlite3"))
    )
    user = _current_user(request)
    item = service.get_for(user, notification_id)
    if item is None or not _notification_visible(request, item):
        raise HTTPException(status_code=404, detail="Notificação não encontrada.")
    # A cross-site navigation may redirect but cannot modify read state.
    referers = request.headers.getlist("referer")
    expected = origin(getattr(settings, "public_origin", None) or str(request.url))
    if (
        len(referers) == 1 and expected is not None and origin(referers[0]) == expected
        and request.headers.get("sec-fetch-site") in (None, "same-origin")
    ):
        service.mark_read(user, notification_id)
    return RedirectResponse(f"/demands/{item.issue_id}", status_code=303)


def _demand_form_response(
    request: Request,
    *,
    error_message: str,
    form_data: dict[str, object],
    projects: list[object],
    trackers: list[object],
    priorities: list[object],
    users: list[object],
    requesters: list[object] | None = None,
    validation_errors: dict[str, str] | None = None,
    upload_errors: dict[str, str] | None = None,
) -> object:
    """Renderiza o formulário mantendo dados e catálogos após uma falha."""

    if requesters is None:
        reader, _, _ = _read_services(request)
        try:
            requesters = reader.users() if reader is not None else users
        except (httpx.HTTPError, KeyError, TypeError, ValueError, ValidationError):
            requesters = users

    return templates.TemplateResponse(
        request=request,
        name="demand_form.html",
        context=_context(
            request,
            error_message=error_message,
            form_data=form_data,
            draft_id=form_data.get("draft_id") or None,
            validation_errors=validation_errors or {},
            upload_errors=upload_errors or {},
            upload_policy=_evidence_policy(),
            projects=projects,
            trackers=trackers,
            priorities=priorities,
            users=users,
            demand_tracker_available=any(
                getattr(tracker, "name", None) == "Demanda" for tracker in trackers
            ),
            demand_tracker_id=next(
                (
                    tracker.id
                    for tracker in trackers
                    if getattr(tracker, "name", "").strip().casefold()
                    == "demanda"
                ),
                None,
            ),
            catalogs=InstitutionalCatalogService().load(),
        ),
        status_code=200,
    )


def _management(request, reader, filters):
    return ManagementDashboardService().build(
        reader, _current_user(request), filters, settings=_request_settings(request),
    )


@app.get("/")
def dashboard(
    request: Request,
    period: int | None = None,
    project_id: int | None = None,
    area: str | None = None,
    assigned_to_id: int | None = None,
    status: str | None = None,
    priority_id: int | None = None,
    risk: str | None = None,
    gate: str | None = None,
    inactivity: str | None = None,
):
    reader, _, redmine_url = _read_services(request)
    management = _management(
        request,
        reader,
        ManagementDashboardFilters(
            period_days=period if period in {7, 30, 90, 180, 365} else None,
            project_id=project_id or None,
            area=area,
            assigned_to_id=assigned_to_id or None,
            status=status,
            priority_id=priority_id or None,
            risk=risk,
            gate=gate,
            inactivity=inactivity,
        ),
    )
    return templates.TemplateResponse(
        request=request,
        name="dashboard.html",
        context=_context(
            request,
            management=management,
            health=HealthCheck().run(_request_settings(request)),
            updated_at=datetime.now(CUIABA).strftime("%d/%m/%Y %H:%M"),
            redmine_url=redmine_url,
        ),
    )


@app.get("/demands/new")
def new_demand(request: Request):
    current_user = _current_user(request)
    if _identity_enforced(ConfigManager().load()) and not AuthorizationService().can(
        current_user, "create_demand"
    ):
        raise HTTPException(status_code=403, detail="Sua identidade não pode registrar demandas.")
    reader, writer, base_url = _read_services(request)
    if reader is None or writer is None:
        return templates.TemplateResponse(
            request=request,
            name="demand_form.html",
            context=_context(
                request,
                error="Configure Redmine e GOVFLOW_REDMINE_TRACKER_ID.",
                projects=[],
                priorities=[],
                trackers=[],
                users=[],
                catalogs=InstitutionalCatalogService().load(),
                demand_tracker_available=False,
                upload_policy=_evidence_policy(),
            ),
        )
    try:
        trackers = reader.trackers()
        _, priorities, _ = reader.demand_options()
        users = reader.users()
        project_catalog = _demand_project_catalog.build(
            reader,
            cache_key=(
                f"{base_url}:{type(reader).__module__}."
                f"{type(reader).__qualname__}"
            ),
        )
    except (httpx.HTTPError, KeyError, TypeError, ValueError, ValidationError) as error:
        logger.warning(
            "Falha sanitizada ao preparar Nova Demanda: %s",
            type(error).__name__,
        )
        return templates.TemplateResponse(
            request=request,
            name="demand_form.html",
            context=_context(
                request,
                error=(
                    "Não foi possível consultar o Redmine. Verifique a conexão "
                    "ou abra o diagnóstico antes de iniciar o registro."
                ),
                projects=[],
                priorities=[],
                trackers=[],
                users=[],
                catalogs=InstitutionalCatalogService().load(),
                demand_tracker_available=False,
                upload_policy=_evidence_policy(),
            ),
            status_code=200,
        )
    return templates.TemplateResponse(
        request=request,
        name="demand_form.html",
        context=_context(
            request,
            projects=_projects_for_user(project_catalog.enabled, current_user),
            priorities=priorities,
            trackers=trackers,
            users=users,
            catalogs=InstitutionalCatalogService().load(),
            demand_tracker_available=bool(
                _projects_for_user(project_catalog.enabled, current_user)
            ),
            demand_tracker_id=next(
                (
                    tracker.id
                    for tracker in trackers
                    if tracker.name.strip().casefold() == "demanda"
                ),
                None,
            ),
            project_catalog=project_catalog,
            submission_id=str(uuid.uuid4()),
            upload_policy=_evidence_policy(),
        ),
    )


@app.post("/api/demand-drafts")
async def save_demand_draft(request: Request):
    """Cria ou atualiza rascunho local sem qualquer escrita no Redmine."""

    try:
        payload = await request.json()
    except json.JSONDecodeError:
        return JSONResponse(
            {"ok": False, "message": "Não foi possível interpretar o rascunho."},
            status_code=400,
        )
    values = payload.get("values") if isinstance(payload, dict) else None
    if not isinstance(values, dict):
        return JSONResponse(
            {"ok": False, "message": "Os dados do rascunho são inválidos."},
            status_code=400,
        )
    draft = _drafts().save(
        owner=_current_user(request).storage_key,
        values=values,
        current_step=int(payload.get("currentStep", 0)),
        draft_id=payload.get("draftId") or None,
    )
    return {
        "ok": True,
        "draft_id": draft.id,
        "updated_at": draft.updated_at,
        "message": "Rascunho salvo no GovFlow.",
    }


@app.get("/demands/drafts/{draft_id}")
def resume_demand_draft(request: Request, draft_id: str):
    current_user = _current_user(request)
    draft = _drafts().get(draft_id, current_user.storage_key)
    if draft is None:
        raise HTTPException(status_code=404, detail="Rascunho não encontrado.")
    reader, writer, base_url = _read_services(request)
    if reader is None or writer is None:
        return templates.TemplateResponse(
            request=request,
            name="demand_form.html",
            context=_context(
                request,
                error="Configure o Redmine antes de continuar este rascunho.",
                form_data=draft.values,
                draft_id=draft.id,
                submission_id=str(uuid.uuid4()),
                projects=[],
                priorities=[],
                trackers=[],
                users=[],
                catalogs=InstitutionalCatalogService().load(),
                demand_tracker_available=False,
                upload_policy=_evidence_policy(),
            ),
        )
    try:
        trackers = reader.trackers()
        _, priorities, _ = reader.demand_options()
        users = reader.users()
        project_catalog = _demand_project_catalog.build(
            reader,
            cache_key=(
                f"{base_url}:{type(reader).__module__}."
                f"{type(reader).__qualname__}"
            ),
        )
    except (httpx.HTTPError, KeyError, TypeError, ValueError, ValidationError) as error:
        logger.warning(
            "Falha sanitizada ao preparar Nova Demanda: %s",
            type(error).__name__,
        )
        return templates.TemplateResponse(
            request=request,
            name="demand_form.html",
            context=_context(
                request,
                error=(
                    "Não foi possível consultar o Redmine. Verifique a conexão "
                    "ou abra o diagnóstico antes de iniciar o registro."
                ),
                projects=[],
                priorities=[],
                trackers=[],
                users=[],
                catalogs=InstitutionalCatalogService().load(),
                demand_tracker_available=False,
                upload_policy=_evidence_policy(),
            ),
            status_code=200,
        )
    return templates.TemplateResponse(
        request=request,
        name="demand_form.html",
        context=_context(
            request,
            form_data=draft.values,
            draft_id=draft.id,
            submission_id=str(uuid.uuid4()),
            projects=_projects_for_user(project_catalog.enabled, current_user),
            priorities=priorities,
            trackers=trackers,
            users=users,
            catalogs=InstitutionalCatalogService().load(),
            demand_tracker_available=bool(
                _projects_for_user(project_catalog.enabled, current_user)
            ),
            demand_tracker_id=next(
                (
                    tracker.id
                    for tracker in trackers
                    if tracker.name.strip().casefold() == "demanda"
                ),
                None,
            ),
            project_catalog=project_catalog,
            upload_policy=_evidence_policy(),
        ),
    )


@app.post("/demands/drafts/{draft_id}/delete")
def delete_demand_draft(request: Request, draft_id: str):
    _drafts().delete(draft_id, _current_user(request).storage_key)
    return RedirectResponse("/my-work#drafts", status_code=303)


@app.get("/api/projects/{project_id}/demand-options")
def project_demand_options(request: Request, project_id: int):
    """Fornece opções read-only consolidadas para o projeto selecionado."""

    reader, _, _ = _read_services(request)
    if reader is None:
        raise HTTPException(status_code=503, detail="Redmine indisponível.")
    user = _current_user(request)
    if user.authenticated and not user.demo and project_id not in user.project_ids:
        raise HTTPException(status_code=403, detail="Você não participa deste projeto.")
    try:
        return ProjectDemandOptionsService().build(reader, project_id)
    except ProjectNotFoundError as error:
        raise HTTPException(status_code=404, detail="Projeto não encontrado.") from error
    except (httpx.HTTPError, KeyError, TypeError, ValueError):
        raise HTTPException(
            status_code=503,
            detail="Não foi possível carregar as opções do projeto.",
        ) from None


@app.post("/demands")
def create_demand(
    request: Request,
    project_id: int = Form(...),
    requester_area: str = Form(...),
    title: str = Form(...),
    description: str = Form(...),
    priority_id: int | None = Form(None),
    requester: str = Form(...),
    sistema: str = Form("Não informado"),
    objetivo: str = Form("Não informado"),
    beneficio_esperado: str | None = Form(None),
    tracker_id: int | None = Form(None),
    assigned_to_id: int | None = Form(None),
    urgencia: str = Form("Normal"),
    due_date: str | None = Form(None),
    demand_type: str = Form("Evolução"),
    benefit_type: str = Form("Eficiência operacional"),
    perceived_impact: str = Form("Médio"),
    problem_frequency: str = Form("Eventual"),
    risk: str = Form("Médio"),
    urgency_justification: str = Form(""),
    technical_context: str = Form(""),
    evidence: str = Form(""),
    category_id: int | None = Form(None),
    version_id: int | None = Form(None),
    affected_people: str = Form(""),
    current_situation: str = Form(""),
    benefited_audience: str = Form(""),
    integrations: str = Form(""),
    data_context: str = Form(""),
    security_context: str = Form(""),
    regulations: str = Form(""),
    dependencies: str = Form(""),
    draft_id: str | None = Form(None),
    submission_id: str | None = Form(None),
    wizard_step: int = Form(1),
    evidence_files: list[UploadFile] | None = File(default=None),
):
    current_user = _current_user(request)
    if _identity_enforced(ConfigManager().load()) and not AuthorizationService().can(
        current_user, "create_demand"
    ):
        raise HTTPException(status_code=403, detail="Sua identidade não pode registrar demandas.")
    form_data = {
        "submission_id": submission_id or "",
        "project_id": project_id,
        "requester_area": requester_area,
        "title": title,
        "description": description,
        "priority_id": priority_id,
        "requester": requester,
        "sistema": sistema,
        "objetivo": objetivo,
        "beneficio_esperado": beneficio_esperado,
        "tracker_id": tracker_id,
        "assigned_to_id": assigned_to_id,
        "urgencia": urgencia,
        "due_date": due_date,
        "demand_type": demand_type,
        "benefit_type": benefit_type,
        "perceived_impact": perceived_impact,
        "problem_frequency": problem_frequency,
        "risk": risk,
        "urgency_justification": urgency_justification,
        "technical_context": technical_context,
        "evidence": evidence,
        "category_id": category_id,
        "version_id": version_id,
        "affected_people": affected_people,
        "current_situation": current_situation,
        "benefited_audience": benefited_audience,
        "integrations": integrations,
        "data_context": data_context,
        "security_context": security_context,
        "regulations": regulations,
        "dependencies": dependencies,
        "draft_id": draft_id,
        "wizard_step": wizard_step,
    }
    reader, writer, base_url = _read_services(request)
    if reader is None or writer is None or base_url is None:
        return _demand_form_response(
            request,
            error_message="Não foi possível confirmar a configuração do Redmine.",
            form_data=form_data,
            projects=[],
            trackers=[],
            priorities=[],
            users=[],
        )
    try:
        projects, priorities, _ = reader.demand_options()
        trackers = reader.trackers()
        users = reader.users()
        project_catalog = _demand_project_catalog.build(
            reader,
            cache_key=(
                f"{base_url}:{type(reader).__module__}."
                f"{type(reader).__qualname__}"
            ),
        )
        form_projects = _projects_for_user(project_catalog.enabled, current_user)
        if (
            current_user.authenticated
            and not current_user.demo
            and project_id not in current_user.project_ids
        ):
            return _demand_form_response(
                request,
                error_message="Revise os campos destacados antes de continuar.",
                form_data=form_data,
                validation_errors={
                    "project_id": "Você não possui membership neste projeto."
                },
                projects=list(form_projects),
                trackers=trackers,
                priorities=priorities,
                users=users,
            )
        project_options = ProjectDemandOptionsService().build(reader, project_id)
        priorities = project_options.priorities
        trackers = project_options.trackers
        users = project_options.assignees
    except ProjectNotFoundError:
        return _demand_form_response(
            request,
            error_message="Revise os campos destacados antes de continuar.",
            form_data=form_data,
            validation_errors={"project_id": "Projeto inválido."},
            projects=form_projects,
            trackers=trackers,
            priorities=priorities,
            users=users,
        )
    except (
        AttributeError,
        httpx.HTTPError,
        KeyError,
        TypeError,
        ValueError,
        ValidationError,
    ):
        return _demand_form_response(
            request,
            error_message="Não foi possível carregar os catálogos do Redmine.",
            form_data=form_data,
            projects=[],
            trackers=[],
            priorities=[],
            users=[],
        )

    if not any(
        tracker.name.strip().casefold() == "demanda"
        for tracker in project_options.trackers
    ):
        return _demand_form_response(
            request,
            error_message=(
                "O projeto não disponibiliza o tracker Demanda para este registro."
            ),
            form_data=form_data,
            validation_errors={
                "project_id": (
                    "Selecione outro projeto ou consulte o diagnóstico do Redmine."
                )
            },
            projects=form_projects,
            trackers=trackers,
            priorities=priorities,
            users=users,
        )

    registration_validator = DemandRegistrationValidationService()
    text_validation = registration_validator.validate_text(
        title=title,
        description=description,
        objective=objetivo,
        benefit=beneficio_esperado,
    )


    tracker_validation = registration_validator.validate_demand_tracker(
        tracker_id=tracker_id,
        trackers=trackers,
    )
    registration_errors = {
        **text_validation.errors,
        **tracker_validation.errors,
    }
    if registration_errors:
        return _demand_form_response(
            request,
            error_message="Revise os campos destacados antes de continuar.",
            form_data=form_data,
            validation_errors=registration_errors,
            projects=form_projects,
            trackers=trackers,
            priorities=priorities,
            users=users,
        )

    effective_tracker_id = tracker_id or next(
        tracker.id for tracker in trackers if tracker.name.casefold() == "demanda"
    )
    effective_priority_id = priority_id or next(
        (priority.id for priority in priorities if priority.is_default),
        priorities[0].id if priorities else None,
    )
    validation = DemandValidationService().validate(
        project_id=project_id,
        tracker_id=effective_tracker_id,
        priority_id=effective_priority_id,
        assigned_to_id=assigned_to_id,
        due_date=due_date,
        projects=projects,
        trackers=trackers,
        priorities=priorities,
        users=users,
    )
    if not validation.valid:
        return _demand_form_response(
            request,
            error_message="Revise os campos destacados antes de continuar.",
            form_data=form_data,
            validation_errors=validation.errors,
            projects=form_projects,
            trackers=trackers,
            priorities=priorities,
            users=users,
        )

    try:
        validated_evidence = _validated_evidence_files(evidence_files)
    except EvidenceBatchValidationError as error:
        return _demand_form_response(
            request,
            error_message="Revise os arquivos de evidência antes de continuar.",
            form_data=form_data,
            upload_errors=error.errors,
            projects=form_projects,
            trackers=trackers,
            priorities=priorities,
            users=users,
        )

    submission_key = None
    ledger = _operation_ledger(ConfigManager().load())
    if isinstance(submission_id, str) and submission_id:
        try:
            submission_key = f"{current_user.storage_key}:{uuid.UUID(submission_id).hex}"
        except ValueError as error:
            raise HTTPException(
                status_code=422, detail="Identificador de envio inválido."
            ) from error
    elif request.headers.get("sec-fetch-site"):
        raise HTTPException(status_code=409, detail="Atualize o formulário antes de enviar.")

    try:
        mappings = [
            CustomFieldMapping("Área Solicitante", requester_area),
            CustomFieldMapping("Solicitante", requester),
            CustomFieldMapping("Sistema", sistema),
            CustomFieldMapping("Objetivo", objetivo),
            CustomFieldMapping("Benefício Esperado", beneficio_esperado),
            CustomFieldMapping("Urgência Declarada", urgencia),
        ]
        try:
            resolution = CustomFieldMappingService().resolve(
                project_options.custom_fields,
                mappings,
            )
        except (httpx.HTTPError, KeyError, TypeError, ValueError, ValidationError):
            resolution = CustomFieldMappingService().resolve([], mappings)
        wizard = DemandWizardService()
        description = (
            f"Problema atual: {description}"
            f"\nPessoas afetadas: {affected_people or 'Não informadas'}"
            f"\nSituação existente: {current_situation or 'Não informada'}"
            f"\nFrequência do problema: {problem_frequency}"
            f"\nPúblico beneficiado: {benefited_audience or 'Não informado'}"
            f"\n\nContexto técnico: {technical_context or 'Não informado'}"
            f"\nIntegrações: {integrations or 'Não informadas'}"
            f"\nDados: {data_context or 'Não informados'}"
            f"\nSegurança: {security_context or 'Não informada'}"
            f"\nLegislação/normas: {regulations or 'Não informadas'}"
            f"\nDependências: {dependencies or 'Não informadas'}"
            f"\nTipo: {demand_type}\nBenefício: {benefit_type}"
            f"\nImpacto percebido: {perceived_impact}\nRisco: {risk}"
            f"\nJustificativa da urgência: {urgency_justification or 'Não informada'}"
            f"\nEvidências: {evidence or 'Não informadas'}"
            f"\nCategoria Redmine: {category_id or 'Não informada'}"
            f"\nVersão Redmine: {version_id or 'Não informada'}"
        )
        summary = wizard.build_summary(
            DemandOrigin(
                area=requester_area,
                sistema=sistema,
                solicitante=requester,
                project_id=project_id,
            ),
            DemandNeed(
                titulo=title,
                descricao=description,
                objetivo=objetivo,
                beneficio_esperado=beneficio_esperado,
            ),
            DemandClassification(
                tracker_id=effective_tracker_id,
                priority_id=effective_priority_id,
                assigned_to_id=assigned_to_id,
                urgencia=urgencia,
                due_date=due_date or None,
            ),
            custom_field_names=resolution.found_names,
        )
        create_use_case = writer
        if not current_user.demo and current_user.authenticated:
            settings = ConfigManager().load()
            create_use_case = CreateDemandUseCase(
                _issue_writer_for(settings, current_user),
                effective_tracker_id,
            )
        if submission_key:
            fresh, previous_issue_id = ledger.reserve(submission_key)
            if not fresh:
                if previous_issue_id:
                    return RedirectResponse(f"/demands/{previous_issue_id}", status_code=303)
                raise HTTPException(
                    status_code=409,
                    detail=(
                        "Este envio já está em processamento ou teve resposta incerta. "
                        "Consulte as demandas antes de tentar novamente."
                    ),
                )
        issue = create_use_case.execute(
            wizard.to_create_demand_input(summary, resolution.custom_fields)
        )
        if submission_key:
            ledger.complete(submission_key, issue.id)
    except ValidationError:
        if submission_key:
            ledger.release(submission_key)
        return _demand_form_response(
            request,
            error_message="Revise os dados obrigatórios da demanda antes de continuar.",
            form_data=form_data,
            projects=form_projects,
            trackers=trackers,
            priorities=priorities,
            users=users,
        )
    except RedmineIssueCreationError as error:
        if submission_key and error.status_code in {400, 401, 403, 404, 422}:
            ledger.release(submission_key)
        return _demand_form_response(
            request=request,
            error_message=error.user_message,
            form_data=form_data,
            projects=form_projects,
            trackers=trackers,
            priorities=priorities,
            users=users,
        )
    upload_result = EvidenceAttachmentResult(0, (), (), ())
    if validated_evidence:
        settings = ConfigManager().load()
        upload_result = AttachEvidenceUseCase(
            _issue_writer_for(settings, current_user),
            reader,
        ).execute(issue.id, validated_evidence, origin="Registro da demanda")
    settings = ConfigManager().load()
    document_warning = _attach_process_document_for_completed_action(
        reader,
        _issue_writer_for(settings, current_user),
        issue.id,
        "registration-fiche",
        current_user.name,
    )
    project_name = next(
        (project.name for project in projects if project.id == project_id),
        "Indisponível",
    )
    _notify_new_demand_for_triage(
        request,
        reader,
        issue_id=issue.id,
        fallback_title=issue.subject,
        fallback_project=project_name,
        requester=requester,
    )
    _sync_notifications(reader, issue.id)
    if draft_id:
        _drafts().delete(draft_id, current_user.storage_key)
    return templates.TemplateResponse(
        request=request,
        name="demand_success.html",
        context=_context(
            request,
            issue=issue,
            issue_url=f"{base_url}/issues/{issue.id}",
            tracking_url=f"/demands/{issue.id}",
            summary=summary,
            project_name=project_name,
            tracker_name=next(
                (tracker.name for tracker in trackers if tracker.id == effective_tracker_id),
                "Indisponível",
            ),
            priority_name=next(
                (priority.name for priority in priorities if priority.id == effective_priority_id),
                "Padrão",
            ),
            assignee_name=next(
                (
                    getattr(user, "name", None)
                    or getattr(user, "firstname", None)
                    or getattr(user, "login", None)
                    for user in users
                    if user.id == assigned_to_id
                ),
                "Não atribuído",
            ),
            due_date=due_date,
            created_at=datetime.now().strftime("%d/%m/%Y %H:%M"),
            environment=ConfigManager().load().app_name,
            upload_result=upload_result,
            document_warning=document_warning,
        ),
    )


@app.get("/ai")
def ai_index(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="ai/index.html",
        context=_context(request),
    )


@app.get("/ai/suggestions")
def ai_suggestions_form(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="ai/suggestions_form.html",
        context=_context(request),
    )


@app.post("/ai/suggestions")
def ai_suggestions(
    request: Request,
    title: str = Form(...),
    description: str = Form(...),
    objetivo: str = Form(...),
    beneficio: str | None = Form(None),
    area: str = Form(...),
    sistema: str = Form(...),
    solicitante: str = Form(...),
):
    from app.modules.ai.application.service import AiService
    from app.modules.ai.providers import FakeProvider

    try:
        summary = DemandWizardService().build_summary(
            DemandOrigin(
                area=area,
                sistema=sistema,
                solicitante=solicitante,
                project_id=1,
            ),
            DemandNeed(
                titulo=title,
                descricao=description,
                objetivo=objetivo,
                beneficio_esperado=beneficio,
            ),
            DemandClassification(),
        )
        result = AiService(FakeProvider()).generate(summary)
    except ValidationError:
        return templates.TemplateResponse(
            request=request,
            name="ai/suggestions_form.html",
            context=_context(request, error="Revise os campos informados."),
            status_code=200,
        )
    return templates.TemplateResponse(
        request=request,
        name="ai/suggestions_result.html",
        context=_context(request, result=result),
    )


@app.get("/demands")
def demands(
    request: Request,
    text: str | None = None,
    project_id: str | None = None,
    status_id: str | None = None,
    tracker_id: str | None = None,
    priority_id: str | None = None,
    assigned_to_id: str | None = None,
    status: str | None = None,
    classification: str | None = None,
    view: str = "list",
    page: int = 1,
):
    selected_view = "kanban" if view == "kanban" else "list"
    selected_classification = (
        "PDS 2.0"
        if selected_view == "kanban" and classification in (None, "")
        else classification
    )
    reader, _, base_url = _read_services(request)
    center = DemandCenterService().list(
        reader,
        DemandFilters(
            text=text,
            project_id=_optional_query_id(project_id),
            status_id=_optional_query_id(status_id),
            tracker_id=_optional_query_id(tracker_id),
            priority_id=_optional_query_id(priority_id),
            assigned_to_id=_optional_query_id(assigned_to_id),
            status=status if status in {"open", "closed"} else None,
            classification=(
                selected_classification
                if selected_classification in {"PDS 2.0", "LEGADO SEMA"}
                else None
            ),
            view=selected_view,
            page=max(page, 1),
        ),
        base_url,
    )
    return templates.TemplateResponse(
        request=request,
        name="demands.html",
        context=_context(
            request,
            center=center,
            kanban=(
                KanbanService().build(center, reader, _current_user(request))
                if selected_view == "kanban" and not center.error
                else None
            ),
        ),
    )


@app.get("/my-demands")
def my_demands(request: Request):
    user = _current_user(request)
    if user.demo:
        return RedirectResponse("/demands", status_code=303)
    if not user.authenticated:
        raise HTTPException(status_code=403, detail="Identidade institucional não disponível.")
    reader, _, base_url = _read_services(request)
    center = DemandCenterService().personal(reader, user, base_url)
    return templates.TemplateResponse(
        request=request,
        name="my_demands.html",
        context=_context(request, center=center),
    )


@app.get("/demands/kanban-page")
def demands_kanban_page(
    request: Request,
    text: str | None = None,
    project_id: str | None = None,
    status_id: str | None = None,
    tracker_id: str | None = None,
    priority_id: str | None = None,
    assigned_to_id: str | None = None,
    status: str | None = None,
    classification: str | None = None,
    page: int = 1,
):
    """Retorna somente os cards da página seguinte do quadro."""

    reader, _, base_url = _read_services(request)
    selected_classification = classification or "PDS 2.0"
    center = DemandCenterService().list(
        reader,
        DemandFilters(
            text=text,
            project_id=_optional_query_id(project_id),
            status_id=_optional_query_id(status_id),
            tracker_id=_optional_query_id(tracker_id),
            priority_id=_optional_query_id(priority_id),
            assigned_to_id=_optional_query_id(assigned_to_id),
            status=status if status in {"open", "closed"} else None,
            classification=(
                selected_classification
                if selected_classification in {"PDS 2.0", "LEGADO SEMA"}
                else None
            ),
            view="kanban",
            page=max(page, 1),
        ),
        base_url,
    )
    if center.error:
        raise HTTPException(status_code=503, detail=center.error)
    return templates.TemplateResponse(
        request=request,
        name="partials/kanban_page.html",
        context=_context(
            request,
            center=center,
            kanban=KanbanService().build(center, reader, _current_user(request)),
        ),
    )


@app.get("/demands/kanban-column")
def demands_kanban_column(
    request: Request,
    column: str,
    text: str | None = None,
    project_id: str | None = None,
    status_id: str | None = None,
    tracker_id: str | None = None,
    priority_id: str | None = None,
    assigned_to_id: str | None = None,
    status: str | None = None,
    classification: str | None = None,
    page: int = 1,
):
    """Carrega uma página limitada de uma única coluna do Kanban."""

    reader, _, base_url = _read_services(request)
    kanban_service = KanbanService()
    kanban_column = kanban_service.column(column)
    if reader is None or kanban_column is None:
        raise HTTPException(status_code=404, detail="Coluna do Kanban não encontrada.")
    _, _, statuses = reader.demand_options()
    status_names = set(kanban_service.status_names_for_column(column))
    status_ids = [
        int(item.id) for item in statuses if str(item.name) in status_names
    ]
    selected_status_id = _optional_query_id(status_id)
    if selected_status_id is not None:
        status_ids = [
            item_id for item_id in status_ids if item_id == selected_status_id
        ]
    if not status_ids:
        return Response(
            '<div data-kanban-column-fragment data-total="0"></div>',
            media_type="text/html",
        )
    center = DemandCenterService().list(
        reader,
        DemandFilters(
            text=text,
            project_id=_optional_query_id(project_id),
            status_id="|".join(str(item_id) for item_id in status_ids),
            tracker_id=_optional_query_id(tracker_id),
            priority_id=_optional_query_id(priority_id),
            assigned_to_id=_optional_query_id(assigned_to_id),
            status=status if status in {"open", "closed"} else None,
            classification=(
                classification
                if classification in {"PDS 2.0", "LEGADO SEMA"}
                else "PDS 2.0"
            ),
            view="kanban",
            page=max(page, 1),
        ),
        base_url,
    )
    if center.error:
        raise HTTPException(status_code=503, detail=center.error)
    query = dict(request.query_params)
    query["page"] = str(page + 1)
    next_url = (
        f"/demands/kanban-column?{urlencode(query)}"
        if center.next_query
        else None
    )
    return templates.TemplateResponse(
        request=request,
        name="partials/kanban_column.html",
        context=_context(
            request,
            center=center,
            kanban=kanban_service.build(center, reader, _current_user(request)),
            column=kanban_column,
            next_url=next_url,
        ),
    )


@app.get("/api/demands/{issue_id}/kanban-transition")
def kanban_transition_preview(
    request: Request,
    issue_id: int,
    target: str,
    from_status: str,
    from_updated_on: str | None = None,
):
    """Pré-valida um gesto do Kanban; não altera a issue nem a coluna."""

    reader, _, _ = _read_services(request)
    if reader is None:
        raise HTTPException(status_code=503, detail="Redmine indisponível.")
    try:
        issue = reader.issue(issue_id)
        observed_status = str(issue.status.get("name") or "")
        if observed_status != from_status or (
            from_updated_on not in (None, "", "Indisponível")
            and from_updated_on != issue.updated_on
        ):
            return JSONResponse(
                {
                    "ok": False,
                    "message": (
                        "A demanda foi atualizada no Redmine. Recarregue o Kanban antes de mover."
                    ),
                },
                status_code=409,
            )
        user = _current_user(request)
        if not AuthorizationService().can(user, "view_demand", issue):
            raise PermissionError("Você não participa do projeto desta demanda.")
        preview = KanbanService().preview(issue, user, target)
        form = InstitutionalFormService().forms().get(preview.action.action)
        unresolved = (
            [
                requirement
                for requirement in preview.gate.requirements
                if not requirement.passed
                and not (
                    form is not None
                    and GateService.form_can_supply(requirement.name, form.fields, issue)
                )
            ]
            if preview.gate is not None
            else []
        )
        if unresolved:
            return JSONResponse(
                {
                    "ok": False,
                    "error": "gate_blocked",
                    "message": (
                        f"Movimentação bloqueada pelo {preview.gate.gate} — "
                        f"{preview.gate.name}."
                    ),
                    "details": [
                        requirement.message
                        for requirement in unresolved
                    ],
                },
                status_code=409,
            )
        return {
            "ok": True,
            "action": preview.action.action,
            "label": preview.action.label,
            "target": preview.target.label,
            "requires_form": (
                preview.action.action in InstitutionalFormService().forms()
                or preview.action.requires_reason
            ),
            "url": f"/demands/{issue_id}?action={preview.action.action}",
            "message": "Transição validada. Confirme a ação no formulário institucional.",
        }
    except PermissionError as error:
        return JSONResponse(
            {"ok": False, "error": "forbidden", "message": str(error)},
            status_code=403,
        )
    except (AttributeError, KeyError, TypeError, ValueError) as error:
        return JSONResponse(
            {"ok": False, "error": "invalid_transition", "message": str(error)},
            status_code=422,
        )
    except httpx.HTTPError:
        raise HTTPException(
            status_code=503,
            detail="Não foi possível confirmar o estado atual no Redmine.",
        ) from None


@app.get("/demands/{issue_id}")
def demand_detail(request: Request, issue_id: int):
    reader, _, base_url = _read_services(request)
    detail = DemandCenterService().detail(reader, issue_id, base_url)
    action_assignees: list[object] = []
    action_priorities: list[object] = []
    source_issue = detail.source_issue
    if reader is not None and source_issue is not None:
        try:
            project = source_issue.project
            project_id = int(
                project.get("id") if isinstance(project, dict) else getattr(project, "id")
            )
            memberships = reader.project_memberships(project_id)
            action_assignees = sorted(
                {
                    membership.user.id: membership.user
                    for membership in memberships
                    if membership.user is not None
                }.values(),
                key=lambda member: member.name.casefold(),
            )
        except (AttributeError, httpx.HTTPError, KeyError, TypeError, ValueError):
            action_assignees = []
        try:
            action_priorities = list(reader.demand_options()[1])
        except (AttributeError, httpx.HTTPError, KeyError, TypeError, ValueError):
            action_priorities = []
    traceability = None
    is_pds = bool(detail.issue and detail.issue.classification == "PDS 2.0")
    if not detail.error and is_pds:
        engineering = _engineering_service()
        try:
            traceability = engineering.traceability(issue_id, detail.issue.subject)
        except EnterpriseArchitectUnavailableError:
            traceability = None
    key = _demand_key(detail.issue.subject) if detail.issue and is_pds else None
    governance = _governance().snapshot(key) if key else None
    actions = (
        RoleExperienceService().contextual_actions(
            _current_user(request),
            detail.issue.status,
            source_issue,
        )
        if detail.issue and is_pds
        else ()
    )
    permission_context = None
    if source_issue is not None and detail.issue and is_pds:
        current_step = next(
            (step for step in detail.workflow.steps if step.state == "current"),
            None,
        )
        permission_context = PermissionCatalogService().for_demand(
            _current_user(request),
            source_issue,
            detail.issue.status,
            detail.issue.assignee,
            detail.workflow.expected_owner,
            current_step.gate if current_step else "—",
        )
    demand_health = (
        DemandHealthService().build(
            source_issue,
            detail.workflow,
            detail.documents,
            _description_values(str(source_issue.description or "")),
        )
        if source_issue is not None and detail.workflow is not None and is_pds
        else None
    )
    suspension_context = (
        SuspensionService().current(source_issue, reader.demand_options()[2])
        if source_issue is not None and reader is not None and detail.issue
        and detail.issue.status == "Suspensa"
        else None
    )
    form_service = InstitutionalFormService()
    return templates.TemplateResponse(
        request=request,
        name="demand_detail.html",
        context=_context(
            request,
            refresh_notifications=detail.error is None,
            detail=detail,
            engineering=traceability,
            governance=governance,
            contextual_actions=actions,
            permission_context=permission_context,
            demand_health=demand_health,
            suspension_context=suspension_context,
            decision_responsible=_current_user(request).name,
            action_forms=form_service.forms(),
            action_assignees=action_assignees,
            action_priorities=action_priorities,
            action_prefill={
                action: form_service.prefill(action, source_issue)
                for action in form_service.forms()
            },
            analysis_context=_analysis_modal_context(detail.issue),
            acceptance_context=_acceptance_criteria_context(detail.issue),
            prioritization_context=_prioritization_context(detail.issue),
            complement_evaluation=_complement_evaluation_context(detail.issue),
            can_add_evidence=(
                not _identity_enforced(ConfigManager().load())
                or AuthorizationService().can(
                    _current_user(request), "add_evidence", source_issue
                )
            ),
            upload_policy=_evidence_policy(),
        ),
        status_code=detail.status_code,
    )


def _description_values(description: str) -> dict[str, str]:
    labels = (
        "Responsável pela decisão",
        "Justificativa da priorização",
        "Redução de risco / oportunidade",
        "Urgência / criticidade temporal",
        "Indicador WSJF adaptado",
        "Recomendação da análise",
        "Justificativa da recomendação",
        "Valor para o negócio",
        "Tamanho / esforço estimado",
        "Faixa indicativa",
        "Prioridade final",
        "Alinhamento institucional",
        "Data desejada para atendimento",
        "Justificativa da urgência",
        "Frequência do problema",
        "Categoria Redmine",
        "Benefício esperado",
        "Impacto percebido",
        "Público beneficiado",
        "Contexto técnico",
        "Situação existente",
        "Problema atual",
        "Pessoas afetadas",
        "Legislação/normas",
        "Critérios de aceite",
        "Escopo inicial",
        "Fora do escopo",
        "Restrições e premissas",
        "Data prevista",
        "Área solicitante",
        "Versão Redmine",
        "Solicitante",
        "Integrações",
        "Dependências",
        "Responsável",
        "Prioridade",
        "Evidências",
        "Segurança",
        "Objetivo",
        "Benefício",
        "Urgência",
        "Tracker",
        "Risco",
        "Dados",
        "Tipo",
    )
    label_pattern = "|".join(re.escape(label) for label in labels)
    matches = list(re.finditer(rf"(?P<label>{label_pattern}):\s*", description, re.IGNORECASE))
    values: dict[str, str] = {}
    for index, match in enumerate(matches):
        end = matches[index + 1].start() if index + 1 < len(matches) else len(description)
        value = description[match.end() : end].strip()
        value = re.split(r"\s+##", value, maxsplit=1)[0].strip()
        if value:
            values[match.group("label").strip().casefold()] = value
    for raw_line in description.splitlines():
        line = raw_line.strip().lstrip("#").strip()
        if ":" not in line:
            continue
        label, value = line.split(":", 1)
        if label.strip() and value.strip() and label.strip().casefold() not in values:
            values[label.strip().casefold()] = value.strip()
    return values


def _acceptance_criteria_context(issue: object | None) -> dict[str, object]:
    if issue is None:
        return {"items": (), "serialized": ""}
    custom = {name.casefold(): value for name, value in issue.custom_fields}
    raw = custom.get("critérios de aceite", "") or _description_values(
        str(getattr(issue, "description", "") or "")
    ).get("critérios de aceite", "")
    return {
        "items": AcceptanceCriteriaService().parse(raw),
        "serialized": raw,
    }


def _prioritization_context(issue: object | None) -> dict[str, str]:
    if issue is None:
        return {}
    values: dict[str, str] = {}
    for journal in issue.journals:
        values.update(_description_values(journal.notes or ""))
    aliases = {
        "business_value": "valor para o negócio",
        "urgency": "urgência / criticidade temporal",
        "risk_reduction": "redução de risco / oportunidade",
        "size": "tamanho / esforço estimado",
        "score": "indicador wsjf adaptado",
        "recommendation": "faixa indicativa",
        "analysis_recommendation": "recomendação da análise",
        "analysis_justification": "justificativa da recomendação",
    }
    result = {key: values.get(label, "") for key, label in aliases.items()}
    result["final_priority"] = issue.priority
    result["responsible"] = issue.assignee if issue.assignee != "Não informado" else ""
    return result


def _analysis_modal_context(issue: object | None) -> dict[str, object]:
    if issue is None:
        return {}
    description = _description_values(str(getattr(issue, "description", "") or ""))
    custom = {name.casefold(): value for name, value in issue.custom_fields}

    def value(*names: str, fallback: str = "") -> str:
        for name in names:
            key = name.casefold()
            found = custom.get(key) or description.get(key)
            if found and found not in {"Não informado", "Não informada", "Não informadas"}:
                return found
        return fallback

    impact = value("Impacto percebido")
    urgency = value("Urgência Declarada", "Urgência", fallback=issue.priority)
    risk = value("Risco percebido", "Risco")

    def score(source: str, mapping: tuple[tuple[str, int], ...]) -> str:
        normalized = source.casefold()
        return str(next((number for label, number in mapping if label in normalized), ""))

    return {
        "summary": (
            ("Título", issue.subject),
            ("Área solicitante", issue.area),
            ("Solicitante", value("Solicitante", fallback=issue.author)),
            ("Projeto", issue.project),
            ("Tipo da demanda", issue.tracker),
            ("Impacto percebido", impact or "Não informado"),
            ("Urgência declarada", urgency or "Não informada"),
            ("Prioridade declarada", issue.priority),
            ("Benefício principal", value("Benefício", fallback="Não informado")),
            (
                "Data desejada",
                value("Data desejada para atendimento", "Data prevista", fallback="Não informada"),
            ),
            ("Evidências existentes", f"{len(issue.attachments)} arquivo(s)"),
        ),
        "prefill": {
            "refined_problem": value("Problema atual"),
            "refined_objective": value("Objetivo", "Objetivo da demanda"),
            "audience": value("Público beneficiado", "Pessoas afetadas"),
            "benefit": value("Benefício Esperado", "Benefício"),
            "justification": "\n".join(
                item
                for item in (
                    value("Situação existente"),
                    value("Justificativa da urgência"),
                )
                if item
            ),
            "acceptance_criteria": value("Critérios de Aceite"),
            "scope": value("Escopo inicial"),
            "out_of_scope": value("Fora do escopo"),
            "dependencies": value("Dependências"),
            "restrictions": value("Restrições e premissas", "Legislação/normas"),
            "technical_context": value("Contexto técnico", "Integrações"),
            "security": value("Segurança", "Dados"),
            "risk": risk,
            "responsible": issue.assignee if issue.assignee != "Não informado" else "",
        },
        "suggestions": {
            "business_value": score(
                impact,
                (("muito alto", 5), ("alto", 4), ("moderado", 3), ("médio", 3), ("baixo", 2)),
            ),
            "urgency": score(
                urgency,
                (
                    ("imediata", 5),
                    ("urgente", 5),
                    ("alta", 4),
                    ("moderada", 3),
                    ("normal", 3),
                    ("baixa", 2),
                ),
            ),
            "risk_reduction": score(
                risk,
                (
                    ("crítico", 5),
                    ("muito alto", 5),
                    ("alto", 4),
                    ("moderado", 3),
                    ("médio", 3),
                    ("baixo", 2),
                ),
            ),
        },
    }


def _complement_evaluation_context(issue: object | None) -> dict[str, object]:
    if issue is None:
        return {}
    request_data: dict[str, str] | None = None
    response_data: dict[str, str] | None = None
    for journal in issue.journals:
        notes = journal.notes or ""
        if "Operação governada — Pendências:" in notes:
            raw = notes.split("Operação governada — Pendências:", 1)[1].strip()
            fields = _description_values(raw)
            request_data = {
                "motive": fields.get("motivo da complementação", "Não informado"),
                "request": fields.get("o que precisa ser complementado", raw),
                "guidance": fields.get("orientação ao demandante", "Não informada"),
                "due_date": fields.get("prazo sugerido para resposta", "Não informado"),
                "user": journal.user,
                "date": journal.created_at,
            }
            response_data = None
        elif request_data and "Operação governada — Complementação respondida:" in notes:
            response_data = {
                "response": notes.split(
                    "Operação governada — Complementação respondida:", 1
                )[1].strip(),
                "user": journal.user,
                "date": journal.created_at,
            }
    if not request_data or not response_data:
        return {}
    response_date = response_data["date"]
    attachments = [
        attachment
        for attachment in issue.attachments
        if attachment.created_at != "Indisponível" and attachment.created_at >= response_date
    ]
    return {
        "request": request_data,
        "response": response_data,
        "attachments": attachments,
    }
    if not request_data or not response_data:
        return {}
    response_date = response_data["date"]
    attachments = tuple(
        item
        for item in issue.attachments
        if item.created_at == "Indisponível" or item.created_at >= response_date
    )
    return {"request": request_data, "response": response_data, "attachments": attachments}


def _process_document_context(request: Request, issue_id: int, document_key: str):
    reader, _, base_url = _read_services(request)
    if reader is None:
        raise HTTPException(status_code=503, detail="Redmine indisponível.")
    try:
        issue = reader.issue(issue_id)
        service = ProcessDocumentService()
        data = service.data(issue, document_key, _current_user(request).name)
        filename = service.next_filename(issue, document_key)
    except KeyError as error:
        raise HTTPException(status_code=404, detail="Documento não encontrado.") from error
    except httpx.HTTPStatusError as error:
        status = 404 if error.response.status_code == 404 else 503
        raise HTTPException(
            status_code=status,
            detail="Demanda não disponível no Redmine.",
        ) from error
    return reader, issue, service, data, filename, base_url


@app.get("/demands/{issue_id}/documents/{document_key}")
def process_document(request: Request, issue_id: int, document_key: str):
    _, issue, service, data, filename, base_url = _process_document_context(
        request, issue_id, document_key
    )
    can_attach = AuthorizationService().can(
        _current_user(request), service.required_action(document_key), issue
    )
    return templates.TemplateResponse(
        request=request,
        name="process_document.html",
        context=_context(
            request,
            document=data,
            document_key=document_key,
            filename=filename,
            expected_updated_on=issue.updated_on or "",
            can_attach=can_attach,
            redmine_url=base_url,
            print_mode=False,
            error_message=None,
        ),
    )


@app.get("/demands/{issue_id}/documents/{document_key}/print")
def print_process_document(request: Request, issue_id: int, document_key: str):
    _, _, _, data, filename, _ = _process_document_context(request, issue_id, document_key)
    return templates.TemplateResponse(
        request=request,
        name="process_document.html",
        context=_context(
            request,
            document=data,
            document_key=document_key,
            filename=filename,
            can_attach=False,
            redmine_url=None,
            print_mode=True,
            error_message=None,
        ),
    )


@app.get("/demands/{issue_id}/documents/{document_key}/pdf")
def download_process_document(request: Request, issue_id: int, document_key: str):
    _, _, service, data, filename, _ = _process_document_context(request, issue_id, document_key)
    content = service.render_pdf(data)
    return Response(
        content,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@app.post("/demands/{issue_id}/documents/{document_key}/attach")
def attach_process_document(
    request: Request,
    issue_id: int,
    document_key: str,
    expected_updated_on: str | None = Form(None),
):
    reader, issue, service, data, filename, base_url = _process_document_context(
        request, issue_id, document_key
    )
    user = _current_user(request)
    if not AuthorizationService().can(user, service.required_action(document_key), issue):
        raise HTTPException(status_code=403, detail="Seu perfil não pode gerar este documento.")
    if expected_updated_on is not None and expected_updated_on != (issue.updated_on or ""):
        raise HTTPException(
            status_code=409,
            detail="A demanda foi alterada. Atualize o documento antes de anexar.",
        )
    if expected_updated_on is None and request.headers.get("sec-fetch-site"):
        raise HTTPException(status_code=409, detail="Atualize o documento antes de anexar.")
    eligible = next(
        (item for item in service.catalog(issue) if item.definition.key == document_key),
        None,
    )
    if eligible is None or not eligible.current:
        raise HTTPException(
            status_code=409,
            detail="O documento ainda não está disponível nesta etapa do processo.",
        )
    settings = ConfigManager().load()
    writer = _issue_writer_for(settings, user)
    try:
        writer.upload_and_attach(
            issue_id,
            service.render_pdf(data),
            filename,
            notes=f"{data.title} gerado e anexado por {user.name}.",
        )
        confirmed = reader.issue(issue_id)
        attachment = next(
            (
                item
                for item in confirmed.attachments or []
                if item.filename.casefold() == filename.casefold()
            ),
            None,
        )
        if attachment is None:
            raise RedmineIssueUpdateError(
                "O Redmine recebeu o arquivo, mas a associação ainda não foi confirmada."
            )
    except RedmineIssueUpdateError as error:
        return templates.TemplateResponse(
            request=request,
            name="process_document.html",
            context=_context(
                request,
                document=data,
                document_key=document_key,
                filename=filename,
                can_attach=True,
                redmine_url=base_url,
                print_mode=False,
                error_message=("Documento gerado - anexação pendente. " + error.user_message),
            ),
            status_code=200,
        )
    return RedirectResponse(f"/demands/{issue_id}#documents", status_code=303)


@app.post("/demands/{issue_id}/evidence")
async def attach_external_evidence(
    request: Request,
    issue_id: int,
    evidence: list[UploadFile] = File(...),
):
    """Valida e associa evidências externas à issue oficial no Redmine."""

    reader, _, _ = _read_services(request)
    if reader is None:
        raise HTTPException(status_code=503, detail="Redmine indisponível.")
    issue = reader.issue(issue_id)
    user = _current_user(request)
    if not AuthorizationService().can(user, "add_evidence", issue):
        raise HTTPException(status_code=403, detail="Seu perfil não pode anexar evidências.")
    try:
        validated = _validated_evidence_files(evidence)
    except EvidenceBatchValidationError as error:
        return templates.TemplateResponse(
            request=request,
            name="evidence_upload_result.html",
            context=_context(
                request,
                issue=issue,
                result=None,
                upload_errors=error.errors,
                upload_policy=_evidence_policy(),
            ),
            status_code=422,
        )
    except InstitutionalPriorityValidationError as error:
        return JSONResponse(
            {
                "ok": False,
                "error": "institutional_priority_invalid",
                "message": str(error),
                "details": [str(error)],
                "field_errors": {"final_priority": str(error)},
            },
            status_code=422,
        )
    except AcceptanceCriteriaValidationError as error:
        return JSONResponse(
            {
                "ok": False,
                "error": "acceptance_criteria_invalid",
                "message": str(error),
                "details": [str(error)],
                "field_errors": {"acceptance_criteria": str(error)},
            },
            status_code=422,
        )
    except InstitutionalPriorityValidationError as error:
        return JSONResponse(
            {
                "ok": False,
                "error": "institutional_priority_invalid",
                "message": str(error),
                "details": [str(error)],
            },
            status_code=422,
        )
    settings = ConfigManager().load()
    status = issue.status
    status_name = status.get("name") if isinstance(status, dict) else status.name
    result = AttachEvidenceUseCase(
        _issue_writer_for(settings, user),
        reader,
    ).execute(issue_id, validated, origin=f"Etapa {status_name}")
    if result.failed:
        return templates.TemplateResponse(
            request=request,
            name="evidence_upload_result.html",
            context=_context(
                request,
                issue=issue,
                result=result,
                upload_errors={},
                upload_policy=_evidence_policy(),
            ),
            status_code=200,
        )
    return RedirectResponse(f"/demands/{issue_id}#documents", status_code=303)


@app.get("/engineering")
def engineering(request: Request, issue_id: int | None = None):
    user = _current_user(request)
    if issue_id is not None and not user.demo:
        reader, _, _ = _read_services(request)
        if reader is None:
            raise HTTPException(503, "Redmine indisponível.")
        reader.issue(issue_id)
    service = _engineering_service()
    engineering_status = service.health_status()
    selected_issue = issue_id if issue_id is not None else (18 if user.demo else None)
    try:
        traceability = (
            service.traceability(selected_issue, f"Demanda {selected_issue}")
            if selected_issue is not None
            else None
        )
    except EnterpriseArchitectUnavailableError as error:
        traceability = None
        error_message = str(error)
    else:
        error_message = None
    return templates.TemplateResponse(
        request=request,
        name="engineering.html",
        context=_context(
            request,
            trace=traceability,
            error=error_message,
            engineering_status=engineering_status,
        ),
    )


@app.get("/engineering/demands/{issue_id}")
def engineering_demand(request: Request, issue_id: int):
    return engineering(request, issue_id)


def _project_cockpit(request: Request, project_id: str, tab: str):
    service = _governance()
    snapshots = service.snapshots()
    valid_tabs = {
        "overview",
        "demands",
        "backlog",
        "sprint",
        "engineering",
        "governance",
        "indicators",
        "team",
    }
    selected_tab = tab if tab in valid_tabs else "overview"
    return templates.TemplateResponse(
        request=request,
        name="sema_project.html",
        context=_context(
            request,
            spec=_demo_spec(),
            snapshots=snapshots,
            indicators=service.indicators(),
            inconsistencies=service.inconsistencies(),
            selected_tab=selected_tab,
            project_id=project_id,
        ),
    )


@app.get("/projects/sema")
def sema_project(request: Request, tab: str = "overview"):
    if _current_user(request).demo:
        return _project_cockpit(request, "sema", tab)
    return project_cockpit(request, "sema", tab)


@app.get("/projects")
def projects(request: Request, q: str | None = None, page: int = 1):
    reader, _, base_url = _read_services(request)
    center = ProjectCenterService().catalog(
        reader,
        base_url,
        query=q,
        page=max(1, page),
    )
    return templates.TemplateResponse(
        request=request,
        name="projects.html",
        context=_context(request, center=center, query=q or ""),
    )


@app.get("/portfolio")
def portfolio(
    request: Request,
    period: int | None = None,
    project_id: int | None = None,
    assigned_to_id: int | None = None,
    priority_id: int | None = None,
    status: str | None = None,
    gate: str | None = None,
    area: str | None = None,
    risk: str | None = None,
    inactivity: str | None = None,
):
    reader, _, _ = _read_services(request)
    management = _management(
        request,
        reader,
        ManagementDashboardFilters(
            period_days=period if period in {7, 30, 90, 180, 365} else None,
            project_id=project_id or None,
            assigned_to_id=assigned_to_id or None,
            priority_id=priority_id or None,
            status=status,
            gate=gate,
            area=area,
            risk=risk,
            inactivity=inactivity,
        ),
    )
    return templates.TemplateResponse(
        request=request,
        name="portfolio.html",
        context=_context(request, management=management),
    )


@app.get("/projects/{project_id}")
def project_cockpit(request: Request, project_id: str, tab: str = "overview"):
    reader, _, base_url = _read_services(request)
    try:
        detail = ProjectCenterService().detail(reader, project_id, base_url)
    except (httpx.HTTPError, KeyError, TypeError, ValueError):
        raise HTTPException(
            status_code=503,
            detail="Não foi possível consultar o projeto no Redmine.",
        ) from None
    if detail is None:
        raise HTTPException(status_code=404, detail="Projeto não encontrado.")
    allowed_tabs = {
        "overview",
        "demands",
        "kanban",
        "indicators",
        "gates",
        "risks",
        "team",
        "releases",
        "evidence",
    }
    selected_tab = tab if tab in allowed_tabs else "overview"
    project_dashboard = None
    if selected_tab in {"overview", "indicators", "gates", "risks"}:
        project_dashboard = _management(
            request,
            reader,
            ManagementDashboardFilters(period_days=None, project_id=detail.project.id),
        )
    return templates.TemplateResponse(
        request=request,
        name="project_detail.html",
        context=_context(
            request,
            detail=detail,
            project_dashboard=project_dashboard,
            selected_tab=selected_tab,
        ),
    )


@app.get("/demo/sema")
def sema_demo(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="sema_demo.html",
        context=_context(request, spec=_demo_spec()),
    )


@app.get("/demo/sema/full-cycle")
def sema_full_cycle(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="sema_full_cycle.html",
        context=_context(request, spec=_demo_spec()),
    )


@app.get("/governance")
def governance_dashboard(
    request: Request,
    q: str | None = None,
    gate: str | None = None,
    checklist: str | None = None,
    requirement: str | None = None,
):
    service = _governance()
    snapshots = service.snapshots()
    if q:
        needle = q.casefold()
        snapshots = [
            item
            for item in snapshots
            if needle in item.demand_key.casefold() or needle in item.subject.casefold()
        ]
    if gate:
        snapshots = [item for item in snapshots if any(g.state == gate for g in item.gates)]
    if checklist in {"complete", "incomplete"}:
        expected = checklist == "complete"
        snapshots = [
            item for item in snapshots if (item.gates[0].state.value == "Liberado") is expected
        ]
    if requirement:
        needle = requirement.casefold()
        snapshots = [
            item
            for item in snapshots
            if any(needle in row.origin.casefold() for row in item.traceability)
        ]
    return templates.TemplateResponse(
        request=request,
        name="governance_dashboard.html",
        context=_context(
            request,
            snapshots=snapshots,
            inconsistencies=service.inconsistencies(),
            indicators=service.indicators(),
            filters={
                "q": q or "",
                "gate": gate or "",
                "checklist": checklist or "",
                "requirement": requirement or "",
            },
        ),
    )


@app.get("/governance/gates")
def governance_gates(request: Request, state: str | None = None):
    snapshots = _governance().snapshots()
    rows = [(snapshot, gate) for snapshot in snapshots for gate in snapshot.gates]
    if state:
        rows = [(snapshot, gate) for snapshot, gate in rows if gate.state == state]
    return templates.TemplateResponse(
        request=request,
        name="governance_gates.html",
        context=_context(request, rows=rows, selected_state=state),
    )


@app.get("/governance/profiles")
def governance_profiles(
    request: Request,
    role: str | None = None,
    stage: str | None = None,
    gate: str | None = None,
):
    service = PermissionCatalogService()
    all_profiles = service.profiles()
    profiles = list(all_profiles)
    if role:
        profiles = [item for item in profiles if item.role.value == role]
    if stage:
        profiles = [item for item in profiles if stage in item.stages]
    if gate:
        profiles = [item for item in profiles if gate in item.gates]
    current_user = _current_user(request)
    project_names: dict[int, str] = {}
    if not current_user.demo and current_user.project_roles:
        reader, _, _ = _read_services(request)
        if reader is not None:
            try:
                project_names = {int(item.id): str(item.name) for item in reader.projects()}
            except (AttributeError, httpx.HTTPError, TypeError, ValueError):
                project_names = {}
    return templates.TemplateResponse(
        request=request,
        name="governance_profiles.html",
        context=_context(
            request,
            profiles=profiles,
            all_profiles=all_profiles,
            my_permissions=service.for_user(current_user, project_names),
            filters={"role": role or "", "stage": stage or "", "gate": gate or ""},
            stage_options=tuple(
                dict.fromkeys(stage for item in all_profiles for stage in item.stages)
            ),
            gate_options=tuple(f"G{index}" for index in range(1, 9)),
        ),
    )


@app.get("/governance/inconsistencies")
def governance_inconsistencies(request: Request, severity: str | None = None):
    items = _governance().inconsistencies()
    if severity:
        items = [item for item in items if item.severity == severity]
    return templates.TemplateResponse(
        request=request,
        name="governance_inconsistencies.html",
        context=_context(request, items=items, selected_severity=severity),
    )


@app.get("/governance/traceability/{demand_key}")
def governance_traceability(request: Request, demand_key: str):
    service = _governance()
    if demand_key not in service.demands:
        raise HTTPException(status_code=404, detail="Demanda de demonstração não encontrada.")
    return templates.TemplateResponse(
        request=request,
        name="governance_traceability.html",
        context=_context(request, snapshot=service.snapshot(demand_key)),
    )


@app.get("/demands/{issue_id}/traceability")
def demand_traceability(request: Request, issue_id: int):
    reader, _, base_url = _read_services(request)
    detail = DemandCenterService().detail(reader, issue_id, base_url)
    if detail.error or detail.issue is None:
        raise HTTPException(status_code=detail.status_code, detail=detail.error)
    if detail.issue.classification != "PDS 2.0" or detail.workflow is None:
        raise HTTPException(
            status_code=404, detail="Rastreabilidade PDS indisponível para esta demanda."
        )
    trace = DemandTraceabilityService().build(detail.source_issue, detail.workflow)
    return templates.TemplateResponse(
        request=request,
        name="demand_traceability.html",
        context=_context(request, trace=trace, detail=detail),
    )


@app.get("/reports/demands/{demand_key}/print")
def demand_print_report(request: Request, demand_key: str):
    service = _governance()
    if demand_key not in service.demands:
        raise HTTPException(status_code=404, detail="Demanda de demonstração não encontrada.")
    return templates.TemplateResponse(
        request=request,
        name="demand_print_report.html",
        context=_context(
            request,
            snapshot=service.snapshot(demand_key),
            demand=service.demands[demand_key],
        ),
    )


@app.get("/demo/workflow")
def workflow_demo(request: Request):
    reader, _, base_url = _read_services(request)
    center = DemandCenterService().list(reader, DemandFilters(), base_url)
    return templates.TemplateResponse(
        request=request,
        name="workflow_demo.html",
        context=_context(request, center=center),
    )


@app.get("/environment")
def environment(request: Request):
    settings = ConfigManager().load()
    if institutional(settings) and not AuthorizationService().can(_current_user(request), "admin"):
        raise HTTPException(status_code=403, detail="Diagnóstico institucional restrito.")
    checks = HealthCheck().run(settings)
    engineering_status = _engineering_service().health_status()
    return templates.TemplateResponse(
        request=request,
        name="environment.html",
        context=_context(request, checks=checks, engineering_status=engineering_status),
    )


@app.get("/admin/infrastructure")
def admin_infrastructure(request: Request):
    if not AuthorizationService().can(_current_user(request), "admin"):
        raise HTTPException(status_code=403, detail="Administração restrita.")
    status = AdminDoctor().run()
    return templates.TemplateResponse(
        request=request,
        name="admin.html",
        context=_context(request, status=status),
    )


def _monitor_admin(request: Request):
    user = _current_user(request)
    settings = ConfigManager().load()
    projects = frozenset(configured_projects(settings))
    if (
        user.demo or not projects
        or not AuthorizationService().can(user, "administrative_configuration")
        or any(DemoRole.ADMINISTRADOR not in user.roles_for(project) for project in projects)
    ):
        raise HTTPException(403, "Administração do monitor restrita ao escopo autorizado.")
    return user, projects, MonitorStore(settings.notification_store_path)


def _monitor_page(
    request: Request, store, projects, project_id, state, *,
    preview=None, error=None, form_text=None, form_revision=None,
):
    version = store.policy()
    issues, events = store.dashboard(projects, project_id, state)
    reader, _, _ = _read_services(request)
    checked = {}

    def visible(row):
        key = row["issue"], row["project"]
        if key not in checked:
            try:
                checked[key] = reader is not None and reader.can_view_notification_issue(*key)
            except (httpx.HTTPError, StarletteHTTPException, AttributeError, ValueError):
                checked[key] = False
        return checked[key]

    issues = [row for row in issues if visible(row)]
    events = [
        row for row in events if (not state or any(
            item["issue"] == row["issue"] for item in issues
        )) and (project_id is None or row["project"] == project_id) and visible(row)
    ]
    inactive = [
        row for row in issues
        if row["disposition"] in {"inativa", "destinatário indisponível", "gestor indisponível"}
    ]
    distribution = {}
    for row in inactive:
        key = row["project"], row["state"]
        distribution[key] = distribution.get(key, 0) + 1
    return templates.TemplateResponse(
        request=request, name="monitor_admin.html",
        context=_context(
            request, refresh_notifications=False,
            version=version, form_revision=version.revision if form_revision is None
            else form_revision,
            policy_json=(preview or version.policy).model_dump_json(indent=2)
            if form_text is None else form_text,
            issues=issues, events=events, runs=store.operational(projects),
            projects=sorted(projects), project_id=project_id, state=state,
            inactive_count=len(inactive), distribution=distribution,
            preview=preview, error=error,
            format_time=lambda value: (
                datetime.fromtimestamp(value, CUIABA).strftime("%d/%m/%Y %H:%M")
                if value else "—"
            ),
        ),
        status_code=422 if error else 200,
    )


@app.get("/admin/monitor")
def monitor_dashboard(request: Request, project_id: int | None = None, state: str | None = None):
    _, projects, store = _monitor_admin(request)
    return _monitor_page(request, store, projects, project_id or None, state)


@app.post("/admin/monitor")
def monitor_update(
    request: Request, revision: int = Form(...), policy_json: str = Form(...),
    operation: str = Form(...),
):
    user, projects, store = _monitor_admin(request)
    try:
        if len(policy_json) > 65536 or operation not in {"preview", "save"}:
            raise ValueError("Formulário inválido.")
        policy = Policy.model_validate_json(policy_json)
        if (set(policy.project_rules) | set(policy.specific_rules)) - projects:
            raise ValueError("Projeto fora do escopo.")
        if policy.enabled and (not projects or not (policy.internal or policy.email)):
            raise ValueError("Monitor sem escopo ou canal.")
        if operation == "preview":
            if revision != store.policy().revision:
                raise ValueError("Política desatualizada.")
            return _monitor_page(
                request, store, projects, None, None, preview=policy, form_revision=revision,
            )
        store.save_policy(
            policy, revision, user.redmine_user_id, int(datetime.now(UTC).timestamp())
        )
    except ValueError:
        return _monitor_page(
            request, store, projects, None, None,
            error="Política inválida ou desatualizada. Revise os campos e a revisão.",
            form_text=policy_json[:65536], form_revision=revision,
        )
    return RedirectResponse("/admin/monitor", status_code=303)
