"""Consolidação read-only de opções de demanda por projeto."""

import httpx

from app.modules.redmine.application.models import (
    CustomField,
    IssuePriority,
    ProjectAssignee,
    ProjectCategory,
    ProjectDemandCompatibility,
    ProjectDemandOptions,
    ProjectVersion,
    Tracker,
)
from app.modules.redmine.application.read_service import RedmineReadService


class ProjectNotFoundError(ValueError):
    """O projeto solicitado não está disponível para a credencial atual."""


class ProjectDemandOptionsService:
    """Expõe somente opções cuja compatibilidade é conhecida ou explicitamente incerta."""

    def build(self, reader: RedmineReadService, project_id: int) -> ProjectDemandOptions:
        projects, priorities, _ = reader.demand_options()
        if not any(project.id == project_id for project in projects):
            raise ProjectNotFoundError("Projeto não encontrado.")

        warnings = [
            "A API do Redmine não expõe prioridades por projeto; o catálogo global será validado "
            "novamente no momento da criação."
        ]
        global_trackers = reader.trackers()
        global_users = reader.users()
        trackers = global_trackers
        assignees = [
            ProjectAssignee(id=user.id, name=user.firstname or user.login) for user in global_users
        ]
        custom_fields = []
        trackers_confirmed = False
        assignees_confirmed = False
        custom_fields_confirmed = False

        try:
            details = reader.project_details(project_id)
        except (AttributeError, httpx.HTTPError, KeyError, TypeError, ValueError):
            warnings.append(
                "Não foi possível confirmar trackers e campos personalizados deste projeto; "
                "o Redmine validará a compatibilidade ao criar a demanda."
            )
        else:
            if not details.trackers:
                warnings.append(
                    "A API retornou trackers=[] para este projeto. Isso não comprova "
                    "incompatibilidade; o catálogo global será apresentado e o Redmine "
                    "fará a validação final ao criar a demanda."
                )
            else:
                trackers = details.trackers
                trackers_confirmed = True

            if not details.issue_custom_fields:
                warnings.append(
                    "A API não informou o escopo dos campos personalizados deste projeto; "
                    "as definições institucionais conhecidas serão validadas pelo Redmine "
                    "no momento da criação."
                )
                try:
                    custom_fields = reader.custom_fields()
                except (AttributeError, httpx.HTTPError, KeyError, TypeError, ValueError):
                    warnings.append(
                        "Não foi possível obter as definições dos campos personalizados; "
                        "eles serão mantidos na descrição estruturada."
                    )
            else:
                try:
                    field_ids = {field.id for field in details.issue_custom_fields}
                    custom_fields = [
                        field for field in reader.custom_fields() if field.id in field_ids
                    ]
                except (AttributeError, httpx.HTTPError, KeyError, TypeError, ValueError):
                    warnings.append(
                        "Não foi possível obter as definições dos campos personalizados; "
                        "eles serão mantidos na descrição estruturada."
                    )
                else:
                    custom_fields_confirmed = True

        try:
            memberships = reader.project_memberships(project_id)
        except (AttributeError, httpx.HTTPError, KeyError, TypeError, ValueError):
            warnings.append(
                "Não foi possível confirmar os responsáveis do projeto; o catálogo global "
                "será validado pelo Redmine ao criar a demanda."
            )
        else:
            assignees = [
                ProjectAssignee(id=membership.user.id, name=membership.user.name)
                for membership in memberships
                if membership.user is not None
            ]
            assignees_confirmed = True
            if any(membership.group is not None for membership in memberships):
                warnings.append(
                    "Membros obtidos por grupos não podem ser expandidos pela API; a "
                    "atribuição final será validada pelo Redmine."
                )
            warnings.append(
                "A associação ao projeto foi confirmada, mas permissões de atribuição são "
                "validadas pelo Redmine ao criar a demanda."
            )

        categories = []
        versions = []
        try:
            categories = reader.project_categories(project_id)
        except (AttributeError, httpx.HTTPError, KeyError, TypeError, ValueError):
            warnings.append("Categorias do projeto não foram disponibilizadas pelo Redmine.")
        try:
            versions = reader.project_versions(project_id)
        except (AttributeError, httpx.HTTPError, KeyError, TypeError, ValueError):
            warnings.append("Versões do projeto não foram disponibilizadas pelo Redmine.")

        return ProjectDemandOptions(
            project_id=project_id,
            trackers=[self._as_model(item, Tracker) for item in trackers],
            priorities=[self._as_model(item, IssuePriority) for item in priorities],
            assignees=assignees,
            custom_fields=[self._as_model(item, CustomField) for item in custom_fields],
            compatibility=ProjectDemandCompatibility(
                trackers_confirmed=trackers_confirmed,
                assignees_confirmed=assignees_confirmed,
                custom_fields_confirmed=custom_fields_confirmed,
            ),
            warnings=warnings,
            categories=[self._as_model(item, ProjectCategory) for item in categories],
            versions=[self._as_model(item, ProjectVersion) for item in versions],
        )

    @staticmethod
    def _as_model(
        item: object,
        model: type[Tracker]
        | type[IssuePriority]
        | type[CustomField]
        | type[ProjectCategory]
        | type[ProjectVersion],
    ):
        if isinstance(item, model):
            return item
        if isinstance(item, dict):
            return model.model_validate(item)
        return model.model_validate(vars(item))
