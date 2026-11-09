"""Modelos Pydantic para respostas read-only da API do Redmine."""

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.infrastructure.configuration.identity_policy import origin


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


class UserMembershipRole(RedmineModel):
    id: int
    name: str


class UserMembership(RedmineModel):
    id: int
    project: dict[str, object]
    roles: list[UserMembershipRole] = Field(default_factory=list)


class UserDetails(User):
    memberships: list[UserMembership] = Field(default_factory=list)


class Project(RedmineModel):
    id: int
    name: str
    identifier: str
    description: str | None = None
    status: int | None = None
    parent: dict[str, object] | None = None
    created_on: str | None = None
    updated_on: str | None = None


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
    is_required: bool | None = None
    multiple: bool | None = None

    @field_validator("possible_values", mode="before")
    @classmethod
    def normalize_possible_values(cls, values: object) -> object:
        if not isinstance(values, list):
            return values
        return [item.get("value", "") if isinstance(item, dict) else item for item in values]


class ProjectCustomFieldReference(RedmineModel):
    id: int
    name: str | None = None


class ProjectDetails(RedmineModel):
    id: int
    name: str
    identifier: str
    description: str | None = None
    status: int | None = None
    parent: dict[str, object] | None = None
    created_on: str | None = None
    updated_on: str | None = None
    trackers: list[Tracker] | None = None
    issue_custom_fields: list[ProjectCustomFieldReference] | None = None
    enabled_modules: list[dict[str, object]] | None = None


class ProjectMember(RedmineModel):
    id: int
    name: str


class ProjectMembership(RedmineModel):
    id: int
    user: ProjectMember | None = None
    group: ProjectMember | None = None
    roles: list[UserMembershipRole] = Field(default_factory=list)


class ProjectAssignee(BaseModel):
    id: int
    name: str


class ProjectCategory(RedmineModel):
    id: int
    name: str


class ProjectVersion(RedmineModel):
    id: int
    name: str
    status: str | None = None
    project: dict[str, object] | None = None


class ProjectDemandCompatibility(BaseModel):
    trackers_confirmed: bool
    assignees_confirmed: bool
    custom_fields_confirmed: bool
    priorities_confirmed: bool = False


class ProjectDemandOptions(BaseModel):
    project_id: int
    trackers: list[Tracker]
    priorities: list["IssuePriority"]
    assignees: list[ProjectAssignee]
    custom_fields: list[CustomField]
    compatibility: ProjectDemandCompatibility
    warnings: list[str]
    categories: list[ProjectCategory] = []
    versions: list[ProjectVersion] = []


class IssuePriority(RedmineModel):
    id: int
    name: str
    is_default: bool | None = None


class Plugin(RedmineModel):
    id: int | None = None
    name: str
    version: str | None = None


class Attachment(RedmineModel):
    id: int
    filename: str
    filesize: int | None = None
    content_type: str | None = None
    description: str | None = None
    content_url: str | None = None
    created_on: str | None = None
    author: dict[str, object] | None = None

    @field_validator("content_url")
    @classmethod
    def safe_download_url(cls, value: str | None) -> str | None:
        return value if value and origin(value) and "\\" not in value else None


class Issue(RedmineModel):
    id: int
    subject: str
    project: dict[str, object]
    tracker: dict[str, object] | None = None
    status: dict[str, object]
    priority: dict[str, object] | None = None
    assigned_to: dict[str, object] | None = None
    parent: dict[str, object] | None = None
    fixed_version: dict[str, object] | None = None
    author: dict[str, object] | None = None
    description: str | None = None
    created_on: str | None = None
    updated_on: str | None = None
    due_date: str | None = None
    custom_fields: list[dict[str, object]] | None = None
    journals: list[dict[str, object]] | None = None
    relations: list[dict[str, object]] | None = None
    attachments: list[Attachment] | None = None


class IssuePage(BaseModel):
    """Página de issues retornada pela API paginada do Redmine."""

    issues: list[Issue]
    total_count: int
    limit: int
    offset: int


class ProjectPage(BaseModel):
    """Página do catálogo de projetos visível ao usuário da API."""

    projects: list[Project]
    total_count: int
    limit: int
    offset: int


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
