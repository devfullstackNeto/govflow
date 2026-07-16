"""Repositórios read-only para recursos da API Redmine."""

from app.modules.redmine.repositories.resources import (
    CustomFieldsRepository,
    IssuePrioritiesRepository,
    IssuesRepository,
    IssueStatusesRepository,
    PluginsRepository,
    ProjectsRepository,
    RolesRepository,
    TrackersRepository,
    UsersRepository,
)

__all__ = [
    "CustomFieldsRepository",
    "IssuePrioritiesRepository",
    "IssueStatusesRepository",
    "IssuesRepository",
    "PluginsRepository",
    "ProjectsRepository",
    "RolesRepository",
    "TrackersRepository",
    "UsersRepository",
]
