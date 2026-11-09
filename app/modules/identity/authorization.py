"""Identidade vinculada ao Redmine e política central de autorização."""

from dataclasses import dataclass
from enum import StrEnum


class DemoRole(StrEnum):
    DEMANDANTE = "Demandante"
    GESTOR = "Gestor do Negócio"
    ANALISTA = "Analista CSTI"
    EXECUTOR = "Executor / Fábrica"
    VALIDADOR = "Validador Técnico"
    HOMOLOGADOR = "Homologador"
    FISCAL = "Fiscal"
    GOVERNANCA = "Governança / CPQSI"
    ADMINISTRADOR = "Administrador"


@dataclass(frozen=True)
class ProjectRoleAssignment:
    project_id: int
    roles: frozenset[DemoRole]


@dataclass(frozen=True)
class CurrentUser:
    name: str
    role: DemoRole
    demo: bool = True
    authenticated: bool = True
    redmine_user_id: int | None = None
    login: str | None = None
    email: str | None = None
    project_roles: tuple[ProjectRoleAssignment, ...] = ()

    def roles_for(self, project_id: int | None) -> frozenset[DemoRole]:
        if self.demo or project_id is None:
            return frozenset({self.role})
        return next(
            (
                assignment.roles
                for assignment in self.project_roles
                if assignment.project_id == project_id
            ),
            frozenset(),
        )

    @property
    def all_roles(self) -> frozenset[DemoRole]:
        if self.demo:
            return frozenset({self.role})
        roles = {role for assignment in self.project_roles for role in assignment.roles}
        return frozenset(roles)

    @property
    def project_ids(self) -> frozenset[int]:
        return frozenset(assignment.project_id for assignment in self.project_roles)

    @property
    def storage_key(self) -> str:
        """Chave estável para dados locais transitórios, sem expor credenciais."""

        return self.login or self.name


class AuthorizationService:
    """Autoriza no backend; templates não são a fronteira de segurança."""

    _GRANTS = {
        "create_demand": {DemoRole.DEMANDANTE, DemoRole.GESTOR, DemoRole.ADMINISTRADOR},
        "view_demand": set(DemoRole),
        "view_project": set(DemoRole),
        "view_history": set(DemoRole),
        "add_evidence": {
            DemoRole.DEMANDANTE,
            DemoRole.EXECUTOR,
            DemoRole.ANALISTA,
            DemoRole.VALIDADOR,
            DemoRole.HOMOLOGADOR,
            DemoRole.ADMINISTRADOR,
        },
        "complement_demand": {
            DemoRole.DEMANDANTE,
            DemoRole.GESTOR,
            DemoRole.ADMINISTRADOR,
        },
        "triage": {DemoRole.ANALISTA, DemoRole.ADMINISTRADOR},
        "classify": {DemoRole.ANALISTA, DemoRole.ADMINISTRADOR},
        "request_complement": {DemoRole.ANALISTA, DemoRole.ADMINISTRADOR},
        "analyze": {DemoRole.ANALISTA, DemoRole.ADMINISTRADOR},
        "refine": {DemoRole.ANALISTA, DemoRole.ADMINISTRADOR},
        "plan": {DemoRole.ANALISTA, DemoRole.GESTOR, DemoRole.ADMINISTRADOR},
        "technical_validate": {DemoRole.VALIDADOR, DemoRole.ADMINISTRADOR},
        "technical_validation": {DemoRole.VALIDADOR, DemoRole.ADMINISTRADOR},
        "homologate": {DemoRole.HOMOLOGADOR, DemoRole.ADMINISTRADOR},
        "homologate_with_reservation": {
            DemoRole.HOMOLOGADOR,
            DemoRole.ADMINISTRADOR,
        },
        "reject_to_correction": {
            DemoRole.VALIDADOR,
            DemoRole.HOMOLOGADOR,
            DemoRole.ADMINISTRADOR,
        },
        "reject_homologation": {DemoRole.HOMOLOGADOR, DemoRole.ADMINISTRADOR},
        "block_homologation": {DemoRole.HOMOLOGADOR, DemoRole.ADMINISTRADOR},
        "start_execution": {DemoRole.EXECUTOR, DemoRole.ADMINISTRADOR},
        "resume_execution": {
            DemoRole.EXECUTOR,
            DemoRole.GOVERNANCA,
            DemoRole.ADMINISTRADOR,
        },
        "update_execution": {DemoRole.EXECUTOR, DemoRole.ADMINISTRADOR},
        "report_blocker": {DemoRole.EXECUTOR, DemoRole.ADMINISTRADOR},
        "send_to_validation": {DemoRole.EXECUTOR, DemoRole.ADMINISTRADOR},
        "correct_delivery": {DemoRole.EXECUTOR, DemoRole.ADMINISTRADOR},
        "inspect_delivery": {DemoRole.FISCAL, DemoRole.ADMINISTRADOR},
        "record_measurement": {DemoRole.FISCAL, DemoRole.ADMINISTRADOR},
        "record_receipt": {DemoRole.FISCAL, DemoRole.ADMINISTRADOR},
        "deploy": {DemoRole.HOMOLOGADOR, DemoRole.ADMINISTRADOR},
        "send_to_receipt": {DemoRole.FISCAL, DemoRole.ADMINISTRADOR},
        "view_governance": {DemoRole.GOVERNANCA, DemoRole.ADMINISTRADOR},
        "manage_exception": {DemoRole.GOVERNANCA, DemoRole.ADMINISTRADOR},
        "inspect_flow": {DemoRole.GOVERNANCA, DemoRole.ADMINISTRADOR},
        "administrative_configuration": {DemoRole.ADMINISTRADOR},
        "admin": {DemoRole.ADMINISTRADOR},
        "comment": set(DemoRole),
        "update_own_demand_when_allowed": {
            DemoRole.DEMANDANTE,
            DemoRole.GESTOR,
            DemoRole.ADMINISTRADOR,
        },
        "assign": {DemoRole.ANALISTA, DemoRole.GESTOR, DemoRole.ADMINISTRADOR},
        "prioritize": {DemoRole.ANALISTA, DemoRole.GESTOR, DemoRole.ADMINISTRADOR},
        "suspend_demand": {DemoRole.ANALISTA, DemoRole.GESTOR, DemoRole.ADMINISTRADOR},
        "resume_demand": {
            DemoRole.ANALISTA,
            DemoRole.GESTOR,
            DemoRole.GOVERNANCA,
            DemoRole.ADMINISTRADOR,
        },
        "cancel": {DemoRole.GESTOR, DemoRole.GOVERNANCA, DemoRole.ADMINISTRADOR},
        "block": {
            DemoRole.EXECUTOR,
            DemoRole.ANALISTA,
            DemoRole.FISCAL,
            DemoRole.ADMINISTRADOR,
        },
        "mark_duplicate": {DemoRole.ANALISTA, DemoRole.GESTOR, DemoRole.ADMINISTRADOR},
        "reject": {DemoRole.VALIDADOR, DemoRole.HOMOLOGADOR, DemoRole.ADMINISTRADOR},
        "reopen": {DemoRole.GESTOR, DemoRole.GOVERNANCA, DemoRole.ADMINISTRADOR},
    }

    _PERSONAL_ACTIONS = {
        "triage",
        "classify",
        "request_complement",
        "analyze",
        "refine",
        "prioritize",
        "suspend_demand",
        "resume_demand",
        "plan",
        "start_execution",
        "resume_execution",
        "update_execution",
        "report_blocker",
        "send_to_validation",
        "technical_validate",
        "technical_validation",
        "homologate",
        "homologate_with_reservation",
        "reject_to_correction",
        "reject_homologation",
        "block_homologation",
        "correct_delivery",
        "inspect_delivery",
        "record_measurement",
        "record_receipt",
        "deploy",
        "send_to_receipt",
        "block",
        "mark_duplicate",
        "reject",
        "reopen",
    }

    def can(
        self,
        user: CurrentUser,
        action: str,
        resource: object | None = None,
    ) -> bool:
        """Retorna se o perfil pode executar a ação solicitada.

        No modo real, o papel vem do membership do projeto e ações operacionais
        exigem também que a issue esteja atribuída ao usuário. Administradores do
        projeto mantêm a exceção explícita. O modo demo preserva o simulador.
        """
        allowed_roles = self._GRANTS.get(action, set())
        if not user.authenticated:
            return False
        if user.demo:
            return user.role in allowed_roles

        project_id = self._nested_id(resource, "project")
        if resource is not None and project_id is None:
            return False
        roles = user.roles_for(project_id) if project_id is not None else user.all_roles
        if not roles.intersection(allowed_roles):
            return False
        if DemoRole.ADMINISTRADOR in roles:
            return True
        if resource is None:
            return action not in self._PERSONAL_ACTIONS

        author_id = self._nested_id(resource, "author")
        assignee_id = self._nested_id(resource, "assigned_to")
        if action == "update_own_demand_when_allowed":
            return author_id == user.redmine_user_id
        if action == "complement_demand":
            return author_id == user.redmine_user_id
        if action == "add_evidence":
            return user.redmine_user_id in {author_id, assignee_id}
        if action == "resume_demand" and DemoRole.GOVERNANCA in roles:
            return True
        if action in self._PERSONAL_ACTIONS:
            return assignee_id == user.redmine_user_id
        return True

    @classmethod
    def grants(cls) -> dict[str, frozenset[DemoRole]]:
        """Catálogo somente leitura usado pela documentação institucional."""

        return {action: frozenset(roles) for action, roles in cls._GRANTS.items()}

    @classmethod
    def actions_for_role(cls, role: DemoRole) -> tuple[str, ...]:
        return tuple(action for action, roles in cls._GRANTS.items() if role in roles)

    @classmethod
    def personal_actions(cls) -> frozenset[str]:
        return frozenset(cls._PERSONAL_ACTIONS)

    def denial_reason(
        self,
        user: CurrentUser,
        action: str,
        resource: object | None = None,
    ) -> str | None:
        """Explica uma negativa sem expor detalhes internos ou substituir ``can``."""

        if self.can(user, action, resource):
            return None
        if not user.authenticated:
            return "Usuário não autenticado."
        allowed_roles = self._GRANTS.get(action, set())
        project_id = self._nested_id(resource, "project")
        roles = (
            frozenset({user.role})
            if user.demo
            else user.roles_for(project_id)
            if project_id is not None
            else user.all_roles
        )
        if not roles.intersection(allowed_roles):
            if not user.demo and project_id is not None and not roles:
                return "Membership do projeto ausente."
            return "Perfil não autorizado para esta ação."
        if resource is None:
            return "A ação depende do contexto de uma demanda."
        assignee_id = self._nested_id(resource, "assigned_to")
        if action in {"complement_demand", "update_own_demand_when_allowed"}:
            return "A demanda não foi registrada por este usuário."
        if action == "add_evidence":
            return "O usuário não é autor nem responsável atual pela demanda."
        if action == "resume_demand" and DemoRole.GOVERNANCA in roles:
            return "A autorização contextual não foi atendida."
        if action in self._PERSONAL_ACTIONS and assignee_id != user.redmine_user_id:
            return "A demanda não está atribuída a este usuário."
        return "A autorização contextual não foi atendida."

    @staticmethod
    def _nested_id(resource: object | None, name: str) -> int | None:
        if resource is None:
            return None
        value = resource.get(name) if isinstance(resource, dict) else getattr(resource, name, None)
        if value is None:
            return None
        identifier = value.get("id") if isinstance(value, dict) else getattr(value, "id", None)
        try:
            return int(identifier)
        except (TypeError, ValueError):
            return None
