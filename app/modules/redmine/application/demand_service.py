"""Caso de uso para criação controlada de uma demanda no Redmine."""

from pydantic import BaseModel, Field, field_validator

from app.modules.redmine.application.models import CreatedIssue
from app.modules.redmine.providers.issue_writer import IssueWriter


class DemandInput(BaseModel):
    project_id: int
    requester_area: str = Field(min_length=2, max_length=120)
    title: str = Field(min_length=3, max_length=255)
    description: str = Field(min_length=3, max_length=10_000)
    priority_id: int | None = None
    requester: str = Field(min_length=2, max_length=120)
    tracker_id: int | None = None
    assigned_to_id: int | None = None
    due_date: str | None = None
    custom_fields: list[dict[str, object]] | None = None

    @field_validator("requester_area", "title", "description", "requester")
    @classmethod
    def normalize_text(cls, value: str) -> str:
        value = " ".join(value.replace("\x00", "").split())
        if not value:
            raise ValueError("O campo é obrigatório.")
        return value


class CreateDemandUseCase:
    """Cria uma issue com dados adicionais registrados na descrição."""

    def __init__(self, writer: IssueWriter, tracker_id: int) -> None:
        self._writer = writer
        self._tracker_id = tracker_id

    def execute(self, demand: DemandInput) -> CreatedIssue:
        description = (
            f"{demand.description}\n\n"
            f"Área solicitante: {demand.requester_area}\n"
            f"Solicitante: {demand.requester}"
        )
        issue: dict[str, object] = {
            "project_id": demand.project_id,
            "tracker_id": demand.tracker_id or self._tracker_id,
            "subject": demand.title,
            "description": description,
        }
        if demand.priority_id:
            issue["priority_id"] = demand.priority_id
        if demand.assigned_to_id:
            issue["assigned_to_id"] = demand.assigned_to_id
        if demand.due_date:
            issue["due_date"] = demand.due_date
        if demand.custom_fields:
            issue["custom_fields"] = demand.custom_fields
        return self._writer.create(issue)
