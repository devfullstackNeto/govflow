"""Modelos Pydantic para respostas read-only da API do Redmine."""

from pydantic import BaseModel, ConfigDict


class RedmineModel(BaseModel):
    """Modelo permissivo para compatibilidade entre versões do Redmine."""

    model_config = ConfigDict(extra="ignore")


class User(RedmineModel):
    id: int
    login: str
    firstname: str | None = None
    lastname: str | None = None
    mail: str | None = None
    status: int | None = None


class Project(RedmineModel):
    id: int
    name: str
    identifier: str
    description: str | None = None
    status: int | None = None


class Tracker(RedmineModel):
    id: int
    name: str
    default_status: dict[str, object] | None = None


class Role(RedmineModel):
    id: int
    name: str
    assignable: bool | None = None


class IssueStatus(RedmineModel):
    id: int
    name: str
    is_closed: bool | None = None


class CustomField(RedmineModel):
    id: int
    name: str
    field_format: str
    customized_type: str | None = None
    visible: bool | None = None
    possible_values: list[str] | None = None


class IssuePriority(RedmineModel):
    id: int
    name: str
    is_default: bool | None = None


class Plugin(RedmineModel):
    id: int | None = None
    name: str
    version: str | None = None


class Issue(RedmineModel):
    id: int
    subject: str
    project: dict[str, object]
    status: dict[str, object]
    priority: dict[str, object] | None = None
    assigned_to: dict[str, object] | None = None


class CreatedIssue(RedmineModel):
    id: int
    subject: str | None = None


class RedmineOverview(BaseModel):
    """Resumo das capacidades consultadas pelo doctor."""

    version: str | None = None
    projects: int
    users: int
    trackers: int
    roles: int
    statuses: int
    plugins: int | None = None
