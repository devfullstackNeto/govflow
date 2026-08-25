"""MVP FastAPI que consome casos de uso, sem acoplar templates ao cliente HTTP."""

import json
from dataclasses import asdict
from datetime import datetime
from functools import lru_cache
from pathlib import Path

import httpx
from fastapi import FastAPI, Form, HTTPException, Request
from fastapi.responses import JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import ValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.infrastructure.configuration import ConfigManager
from app.infrastructure.health_check import HealthCheck
from app.modules.engineering.service import (
    EngineeringService,
    EnterpriseArchitectUnavailableError,
)
from app.modules.governance import GovernanceService
from app.modules.identity import AuthorizationService, CurrentUser, DemoRole
from app.modules.redmine.admin import AdminDoctor
from app.modules.redmine.application.command_service import RedmineCommandService
from app.modules.redmine.application.demand_service import CreateDemandUseCase
from app.modules.redmine.application.demand_tracker_resolver import (
    DemandTrackerNotFoundError,
    DemandTrackerResolver,
)
from app.modules.redmine.application.gate_service import GateBlockedError
from app.modules.redmine.application.governed_operations_service import (
    GovernedOperationsService,
)
from app.modules.redmine.application.project_demand_options_service import (
    ProjectDemandOptionsService,
    ProjectNotFoundError,
)
from app.modules.redmine.application.read_service import RedmineReadService
from app.modules.redmine.application.workflow_service import RedmineWorkflowService
from app.modules.redmine.client import RedmineClient
from app.modules.redmine.domain import RedmineIssueCreationError, RedmineIssueUpdateError
from app.modules.redmine.providers import RedmineProvider
from app.modules.redmine.providers.issue_writer import IssueWriter
from app.web.dto.demand_wizard import DemandClassification, DemandNeed, DemandOrigin
from app.web.services.custom_field_mapping_service import (
    CustomFieldMapping,
    CustomFieldMappingService,
)
from app.web.services.dashboard_service import DashboardService
from app.web.services.demand_center_service import DemandCenterService, DemandFilters
from app.web.services.demand_validation_service import DemandValidationService
from app.web.services.demand_wizard_service import DemandWizardService
from app.web.services.guided_experience_service import GuidedExperienceService
from app.web.services.institutional_catalog_service import InstitutionalCatalogService
from app.web.services.my_work_service import MyWorkService
from app.web.services.product_experience_service import ProductExperienceService
from app.web.services.project_center_service import ProjectCenterService
from app.web.services.role_experience_service import RoleExperienceService

BASE_DIR = Path(__file__).parent
templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))
app = FastAPI(title="GovFlow")
app.mount("/static", StaticFiles(directory=str(BASE_DIR / "static")), name="static")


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


def _context(request: Request, **values: object) -> dict[str, object]:
    settings = ConfigManager().load()
    path = request.url.path
    page = (
        "new_demand"
        if path == "/demands/new"
        else "demand_detail"
        if path.startswith("/demands/")
        else "demands"
        if path == "/demands"
        else "project"
        if path == "/projects" or path.startswith("/projects/")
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
    return {
        "request": request,
        "demo_mode": settings.demo_mode,
        "presentation_mode": settings.presentation_mode,
        "page_guide": guide_service.guide_for(page),
        "glossary": guide_service.glossary(),
        "current_user": current_user,
        "role_experience": RoleExperienceService().for_user(current_user),
        "demo_roles": tuple(DemoRole),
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
    safe_next_url = next_url if next_url.startswith("/") and not next_url.startswith("//") else "/"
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
    if not ConfigManager().load().demo_mode:
        return CurrentUser("Usuário não autenticado", DemoRole.DEMANDANTE, demo=False)
    try:
        role = DemoRole(request.cookies.get("govflow_demo_role", DemoRole.VALIDADOR.value))
    except ValueError:
        role = DemoRole.VALIDADOR
    return CurrentUser("Usuário de demonstração", role)


def _optional_query_id(value: str | None) -> int | None:
    """Interpreta filtro ausente, vazio ou inválido como não selecionado."""

    if value is None or not value.strip():
        return None
    try:
        parsed = int(value)
    except ValueError:
        return None
    return parsed if parsed > 0 else None


@app.post("/demands/{issue_id}/commands")
def update_demand(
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
    unblock_owner: str | None = Form(None),
    original_issue_id: int | None = Form(None),
):
    reader, _, _ = _services()
    settings = ConfigManager().load()
    if reader is None or not settings.redmine_url:
        raise HTTPException(status_code=503, detail="Redmine indisponível.")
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
    try:
        command = RedmineCommandService(
            IssueWriter(settings.redmine_url, settings.redmine_api_key), reader
        )
        user = _current_user(request)
        if notes:
            issue = command.comment(issue_id, user, notes)
        elif changes:
            issue = command.update(issue_id, user, action, changes)
        elif action in {
            "cancel",
            "block",
            "request_complement",
            "mark_duplicate",
            "reject",
            "reopen",
        }:
            operations = GovernedOperationsService(
                RedmineWorkflowService(command.writer, command.reader),
                command.writer,
            )
            if action == "cancel":
                issue = operations.cancel(issue_id, user, reason or "")
            elif action == "block":
                issue = operations.block(issue_id, user, reason or "", unblock_owner)
            elif action == "request_complement":
                issue = operations.request_complement(issue_id, user, reason or "")
            elif action == "mark_duplicate":
                issue = operations.mark_duplicate(issue_id, user, original_issue_id, reason or "")
            elif action == "reject":
                issue = operations.reject(issue_id, user, reason or "")
            else:
                issue = operations.reopen(issue_id, user, reason or "")
        elif action in {
            "triage",
            "analyze",
            "refine",
            "prioritize",
            "plan",
            "start_execution",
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
    except PermissionError as error:
        raise HTTPException(status_code=403, detail=str(error)) from error
    except RedmineIssueUpdateError as error:
        status_code = error.status_code or 503
        raise HTTPException(status_code=status_code, detail=error.user_message) from error
    except (httpx.HTTPError, KeyError, TypeError) as error:
        raise HTTPException(
            status_code=503,
            detail="Não foi possível confirmar a ação no Redmine. Tente novamente.",
        ) from error
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    status_name = str(issue.status.get("name") or "Atualizado")
    messages = {
        "triage": "Demanda encaminhada para triagem.",
        "analyze": "Demanda encaminhada para análise.",
    }
    return {
        "ok": True,
        "issue_id": issue.id,
        "status": status_name,
        "message": messages.get(action, "Ação registrada no Redmine."),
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
    reader, _, _ = _services()
    data = MyWorkService().build(reader, _current_user(request))
    return templates.TemplateResponse(
        request=request,
        name="my_work.html",
        context=_context(request, work=data),
    )


@app.get("/activities")
def activity_center(request: Request):
    service = ProductExperienceService()
    snapshots = _governance().snapshots()
    return templates.TemplateResponse(
        request=request,
        name="activities.html",
        context=_context(
            request,
            activities=service.activities(snapshots),
            notifications=service.notifications(snapshots),
        ),
    )


def _demand_form_response(
    request: Request,
    *,
    error_message: str,
    form_data: dict[str, object],
    projects: list[object],
    trackers: list[object],
    priorities: list[object],
    users: list[object],
    validation_errors: dict[str, str] | None = None,
) -> object:
    """Renderiza o formulário mantendo dados e catálogos após uma falha."""

    return templates.TemplateResponse(
        request=request,
        name="demand_form.html",
        context=_context(
            request,
            error_message=error_message,
            form_data=form_data,
            validation_errors=validation_errors or {},
            projects=projects,
            trackers=trackers,
            priorities=priorities,
            users=users,
            demand_tracker_available=any(
                getattr(tracker, "name", None) == "Demanda" for tracker in trackers
            ),
            catalogs=InstitutionalCatalogService().load(),
        ),
        status_code=200,
    )


@app.get("/")
def dashboard(request: Request):
    reader, _, redmine_url = _services()
    data = DashboardService().build(reader, HealthCheck().run(ConfigManager().load()), redmine_url)
    return templates.TemplateResponse(
        request=request,
        name="dashboard.html",
        context=_context(request, dashboard=data),
    )


@app.get("/demands/new")
def new_demand(request: Request):
    reader, writer, _ = _services()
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
            ),
        )
    trackers = reader.trackers()
    projects, priorities, _ = reader.demand_options()
    return templates.TemplateResponse(
        request=request,
        name="demand_form.html",
        context=_context(
            request,
            projects=projects,
            priorities=priorities,
            trackers=trackers,
            users=reader.users(),
            catalogs=InstitutionalCatalogService().load(),
            demand_tracker_available=any(tracker.name == "Demanda" for tracker in trackers),
        ),
    )


@app.get("/api/projects/{project_id}/demand-options")
def project_demand_options(project_id: int):
    """Fornece opções read-only consolidadas para o projeto selecionado."""

    reader, _, _ = _services()
    if reader is None:
        raise HTTPException(status_code=503, detail="Redmine indisponível.")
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
):
    reader, writer, base_url = _services()
    if reader is None or writer is None or base_url is None:
        return RedirectResponse("/demands/new", status_code=303)

    form_data = {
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
    }
    try:
        projects, priorities, _ = reader.demand_options()
        trackers = reader.trackers()
        users = reader.users()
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
            projects=projects,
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

    effective_tracker_id = tracker_id or next(
        (tracker.id for tracker in trackers if tracker.name == "Demanda"),
        trackers[0].id if trackers else getattr(writer, "_tracker_id", None),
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
    if tracker_id is None and not trackers:
        validation.errors.pop("tracker_id", None)
        validation = type(validation)(
            valid=not validation.errors,
            errors=validation.errors,
        )
    if not validation.valid:
        return _demand_form_response(
            request,
            error_message="Revise os campos destacados antes de continuar.",
            form_data=form_data,
            validation_errors=validation.errors,
            projects=projects,
            trackers=trackers,
            priorities=priorities,
            users=users,
        )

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
            f"\nPúblico beneficiado: {benefited_audience or 'Não informado'}"
            f"\n\nContexto técnico: {technical_context or 'Não informado'}"
            f"\nIntegrações: {integrations or 'Não informadas'}"
            f"\nDados: {data_context or 'Não informados'}"
            f"\nSegurança: {security_context or 'Não informada'}"
            f"\nLegislação/normas: {regulations or 'Não informadas'}"
            f"\nDependências: {dependencies or 'Não informadas'}"
            f"\nTipo: {demand_type}\nBenefício: {benefit_type}\nRisco: {risk}"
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
        issue = writer.execute(wizard.to_create_demand_input(summary, resolution.custom_fields))
    except ValidationError:
        return _demand_form_response(
            request,
            error_message="Revise os dados obrigatórios da demanda antes de continuar.",
            form_data=form_data,
            projects=projects,
            trackers=trackers,
            priorities=priorities,
            users=users,
        )
    except RedmineIssueCreationError as error:
        return _demand_form_response(
            request=request,
            error_message=error.user_message,
            form_data=form_data,
            projects=projects,
            trackers=trackers,
            priorities=priorities,
            users=users,
        )
    return templates.TemplateResponse(
        request=request,
        name="demand_success.html",
        context=_context(
            request,
            issue=issue,
            issue_url=f"{base_url}/issues/{issue.id}",
            tracking_url=f"/demands/{issue.id}",
            summary=summary,
            project_name=next(
                (project.name for project in projects if project.id == project_id),
                "Indisponível",
            ),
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
    page: int = 1,
):
    reader, _, base_url = _services()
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
                classification if classification in {"PDS 2.0", "LEGADO SEMA"} else None
            ),
            page=max(page, 1),
        ),
        base_url,
    )
    return templates.TemplateResponse(
        request=request,
        name="demands.html",
        context=_context(request, center=center),
    )


@app.get("/demands/{issue_id}")
def demand_detail(request: Request, issue_id: int):
    reader, _, base_url = _services()
    detail = DemandCenterService().detail(reader, issue_id, base_url)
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
        RoleExperienceService().contextual_actions(_current_user(request), detail.issue.status)
        if detail.issue and is_pds
        else ()
    )
    return templates.TemplateResponse(
        request=request,
        name="demand_detail.html",
        context=_context(
            request,
            detail=detail,
            engineering=traceability,
            governance=governance,
            contextual_actions=actions,
        ),
        status_code=detail.status_code,
    )


@app.get("/engineering")
def engineering(request: Request, issue_id: int | None = None):
    service = _engineering_service()
    selected_issue = issue_id or 18
    try:
        traceability = service.traceability(selected_issue, f"Demanda {selected_issue}")
    except EnterpriseArchitectUnavailableError as error:
        traceability = None
        error_message = str(error)
    else:
        error_message = None
    return templates.TemplateResponse(
        request=request,
        name="engineering.html",
        context=_context(request, trace=traceability, error=error_message),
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
    return _project_cockpit(request, "sema", tab)


@app.get("/projects")
def projects(request: Request, q: str | None = None, page: int = 1):
    reader, _, base_url = _services()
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


@app.get("/projects/{project_id}")
def project_cockpit(request: Request, project_id: str, tab: str = "overview"):
    del tab
    reader, _, base_url = _services()
    try:
        detail = ProjectCenterService().detail(reader, project_id, base_url)
    except (httpx.HTTPError, KeyError, TypeError, ValueError):
        raise HTTPException(
            status_code=503,
            detail="Não foi possível consultar o projeto no Redmine.",
        ) from None
    if detail is None:
        raise HTTPException(status_code=404, detail="Projeto não encontrado.")
    return templates.TemplateResponse(
        request=request,
        name="project_detail.html",
        context=_context(request, detail=detail),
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
    reader, _, base_url = _services()
    center = DemandCenterService().list(reader, DemandFilters(), base_url)
    return templates.TemplateResponse(
        request=request,
        name="workflow_demo.html",
        context=_context(request, center=center),
    )


@app.get("/environment")
def environment(request: Request):
    settings = ConfigManager().load()
    checks = HealthCheck().run(settings)
    engineering_health = _engineering_service().health()
    return templates.TemplateResponse(
        request=request,
        name="environment.html",
        context=_context(request, checks=checks, engineering_health=engineering_health),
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
