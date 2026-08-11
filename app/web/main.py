"""MVP FastAPI que consome casos de uso, sem acoplar templates ao cliente HTTP."""

from datetime import datetime
from pathlib import Path

import httpx
from fastapi import FastAPI, Form, HTTPException, Request
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import ValidationError

from app.infrastructure.configuration import ConfigManager
from app.infrastructure.health_check import HealthCheck
from app.modules.engineering.service import (
    EngineeringService,
    EnterpriseArchitectUnavailableError,
)
from app.modules.redmine.admin import AdminDoctor
from app.modules.redmine.application.demand_service import CreateDemandUseCase
from app.modules.redmine.application.demand_tracker_resolver import (
    DemandTrackerNotFoundError,
    DemandTrackerResolver,
)
from app.modules.redmine.application.project_demand_options_service import (
    ProjectDemandOptionsService,
    ProjectNotFoundError,
)
from app.modules.redmine.application.read_service import RedmineReadService
from app.modules.redmine.client import RedmineClient
from app.modules.redmine.domain import RedmineIssueCreationError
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

BASE_DIR = Path(__file__).parent
templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))
app = FastAPI(title="GovFlow")
app.mount("/static", StaticFiles(directory=str(BASE_DIR / "static")), name="static")


def _services() -> tuple[RedmineReadService | None, CreateDemandUseCase | None, str | None]:
    settings = ConfigManager().load()
    if not settings.redmine_url:
        return None, None, None
    reader = RedmineReadService(
        RedmineProvider(RedmineClient(settings.redmine_url, settings.redmine_api_key))
    )
    writer = None
    try:
        tracker_id = DemandTrackerResolver().resolve(
            reader.trackers(),
            tracker_name=settings.redmine_tracker_name,
            configured_id=settings.redmine_tracker_id,
        )
    except DemandTrackerNotFoundError:
        tracker_id = None
    if tracker_id is not None:
        writer = CreateDemandUseCase(
            IssueWriter(settings.redmine_url, settings.redmine_api_key),
            tracker_id,
        )
    return reader, writer, settings.redmine_url.rstrip("/")


def _context(request: Request, **values: object) -> dict[str, object]:
    return {"request": request, **values}


def _engineering_service() -> EngineeringService:
    return EngineeringService(ConfigManager().load())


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
            context=_context(request, error="Configure Redmine e GOVFLOW_REDMINE_TRACKER_ID."),
        )
    trackers = reader.trackers()
    return templates.TemplateResponse(
        request=request,
        name="demand_form.html",
        context=_context(
            request,
            projects=reader.demand_options()[0],
            priorities=reader.demand_options()[1],
            trackers=trackers,
            users=reader.users(),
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
    project_id: int | None = None,
    status_id: int | None = None,
    tracker_id: int | None = None,
    priority_id: int | None = None,
    assigned_to_id: int | None = None,
    status: str | None = None,
    page: int = 1,
):
    reader, _, base_url = _services()
    center = DemandCenterService().list(
        reader,
        DemandFilters(
            text=text,
            project_id=project_id,
            status_id=status_id,
            tracker_id=tracker_id,
            priority_id=priority_id,
            assigned_to_id=assigned_to_id,
            status=status if status in {"open", "closed"} else None,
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
    if not detail.error:
        engineering = _engineering_service()
        try:
            traceability = engineering.traceability(issue_id, detail.issue.subject)
        except EnterpriseArchitectUnavailableError:
            traceability = None
    return templates.TemplateResponse(
        request=request,
        name="demand_detail.html",
        context=_context(request, detail=detail, engineering=traceability),
        status_code=detail.status_code,
    )


@app.get("/engineering")
def engineering(request: Request, issue_id: int = 18):
    service = _engineering_service()
    try:
        traceability = service.traceability(issue_id, f"Demanda {issue_id}")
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
    status = AdminDoctor().run()
    return templates.TemplateResponse(
        request=request,
        name="admin.html",
        context=_context(request, status=status),
    )
