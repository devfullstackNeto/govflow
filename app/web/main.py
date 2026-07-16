"""MVP FastAPI que consome casos de uso, sem acoplar templates ao cliente HTTP."""

from pathlib import Path

from fastapi import FastAPI, Form, Request
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import ValidationError

from app.infrastructure.configuration import ConfigManager
from app.infrastructure.health_check import HealthCheck
from app.modules.redmine.application.demand_service import CreateDemandUseCase, DemandInput
from app.modules.redmine.application.read_service import RedmineReadService
from app.modules.redmine.client import RedmineClient
from app.modules.redmine.providers import RedmineProvider
from app.modules.redmine.providers.issue_writer import IssueWriter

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
    tracker_id = settings.redmine_tracker_id or reader.tracker_id("Demanda")
    if tracker_id:
        writer = CreateDemandUseCase(
            IssueWriter(settings.redmine_url, settings.redmine_api_key),
            tracker_id,
        )
    return reader, writer, settings.redmine_url.rstrip("/")


def _context(request: Request, **values: object) -> dict[str, object]:
    return {"request": request, **values}


@app.get("/")
def dashboard(request: Request):
    reader, _, _ = _services()
    if reader is None:
        return templates.TemplateResponse(
            request=request,
            name="dashboard.html",
            context=_context(request, error="Redmine não configurado."),
        )
    try:
        overview = reader.overview()
        issues = reader.issues()
        _, _, statuses = reader.demand_options()
        closed_statuses = {status.id for status in statuses if status.is_closed}
        open_demands = sum(
            1 for issue in issues if int(issue.status.get("id", 0)) not in closed_statuses
        )
        return templates.TemplateResponse(
            request=request,
            name="dashboard.html",
            context=_context(request, overview=overview, open_demands=open_demands),
        )
    except Exception as error:
        return templates.TemplateResponse(
            request=request,
            name="dashboard.html",
            context=_context(request, error=str(error)),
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
    return templates.TemplateResponse(
        request=request,
        name="demand_form.html",
        context=_context(
            request,
            projects=reader.demand_options()[0],
            priorities=reader.demand_options()[1],
        ),
    )


@app.post("/demands")
def create_demand(
    request: Request,
    project_id: int = Form(...),
    requester_area: str = Form(...),
    title: str = Form(...),
    description: str = Form(...),
    priority_id: int | None = Form(None),
    requester: str = Form(...),
):
    reader, writer, base_url = _services()
    if reader is None or writer is None or base_url is None:
        return RedirectResponse("/demands/new", status_code=303)
    try:
        issue = writer.execute(
            DemandInput(
                project_id=project_id,
                requester_area=requester_area,
                title=title,
                description=description,
                priority_id=priority_id,
                requester=requester,
            )
        )
    except ValidationError as error:
        return templates.TemplateResponse(
            request=request,
            name="demand_form.html",
            context=_context(request, error=str(error)),
            status_code=422,
        )
    return templates.TemplateResponse(
        request=request,
        name="demand_success.html",
        context=_context(request, issue=issue, issue_url=f"{base_url}/issues/{issue.id}"),
    )


@app.get("/demands")
def demands(request: Request, project_id: int | None = None, status_id: int | None = None):
    reader, _, _ = _services()
    if reader is None:
        return templates.TemplateResponse(
            request=request,
            name="demands.html",
            context=_context(request, error="Redmine não configurado."),
        )
    return templates.TemplateResponse(
        request=request,
        name="demands.html",
        context=_context(
            request,
            issues=reader.issues(project_id, status_id),
            projects=reader.demand_options()[0],
            statuses=reader.demand_options()[2],
            selected_project=project_id,
            selected_status=status_id,
        ),
    )


@app.get("/environment")
def environment(request: Request):
    settings = ConfigManager().load()
    checks = HealthCheck().run(settings)
    return templates.TemplateResponse(
        request=request,
        name="environment.html",
        context=_context(request, checks=checks),
    )
