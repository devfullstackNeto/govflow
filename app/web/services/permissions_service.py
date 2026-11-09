"""Projeções somente leitura das regras reais de identidade, RBAC e PDS."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from app.infrastructure.parsers import parse_yaml_file
from app.modules.identity import AuthorizationService, CurrentUser, DemoRole
from app.modules.redmine.application.gate_service import GateService
from app.modules.redmine.application.workflow_service import RedmineWorkflowService
from app.web.services.institutional_form_service import InstitutionalFormService
from app.web.services.role_experience_service import ContextualAction, RoleExperienceService
from app.web.services.workflow_progress_service import (
    EXCEPTIONAL_STATUSES,
    MAIN_FLOW,
    WorkflowProgressService,
)


@dataclass(frozen=True)
class PermissionActionView:
    key: str
    label: str
    description: str
    stages: tuple[str, ...]
    gates: tuple[str, ...]
    exceptional: bool


@dataclass(frozen=True)
class RolePermissionView:
    role: DemoRole
    responsibility: str
    stages: tuple[str, ...]
    actions: tuple[PermissionActionView, ...]
    exceptions: tuple[PermissionActionView, ...]
    gates: tuple[str, ...]
    conditions: tuple[str, ...]
    restrictions: tuple[str, ...]


@dataclass(frozen=True)
class MembershipView:
    project_id: int
    project_name: str
    roles: tuple[str, ...]


@dataclass(frozen=True)
class UserPermissionView:
    roles: tuple[str, ...]
    memberships: tuple[MembershipView, ...]
    stages: tuple[str, ...]
    actions: tuple[PermissionActionView, ...]
    gates: tuple[str, ...]
    limitations: tuple[str, ...]
    demo: bool


@dataclass(frozen=True)
class DemandPermissionView:
    roles: tuple[str, ...]
    responsible: str
    expected_role: str
    actions: tuple[ContextualAction, ...]
    gate: str
    gate_state: str
    blocker: str | None
    unavailable_reasons: tuple[str, ...]


class PermissionCatalogService:
    """Documenta o backend sem manter uma segunda matriz de autorização."""

    _SUPPORT_LABELS = {
        "create_demand": "Registrar demanda",
        "view_demand": "Consultar demanda",
        "view_history": "Consultar histórico",
        "add_evidence": "Adicionar evidência",
        "classify": "Classificar demanda",
        "refine": "Refinar análise",
        "technical_validation": "Registrar validação técnica",
        "update_execution": "Atualizar execução",
        "report_blocker": "Registrar impedimento",
        "correct_delivery": "Corrigir entrega",
        "inspect_delivery": "Fiscalizar entrega",
        "record_measurement": "Registrar medição",
        "view_governance": "Consultar governança",
        "manage_exception": "Gerir exceção de gate",
        "inspect_flow": "Inspecionar fluxo",
        "administrative_configuration": "Configurar ambiente",
        "admin": "Administrar GovFlow",
        "comment": "Comentar demanda",
        "update_own_demand_when_allowed": "Atualizar demanda própria quando permitido",
        "assign": "Atribuir responsável",
        "cancel": "Cancelar demanda",
        "mark_duplicate": "Marcar como duplicada",
        "reject_homologation": "Rejeitar homologação",
    }

    def __init__(self) -> None:
        self._authorization = AuthorizationService()
        self._experience = RoleExperienceService()
        self._forms = InstitutionalFormService().forms()
        self._states = self._configured_states()
        self._statuses = tuple(
            dict.fromkeys(alias for aliases in self._states.values() for alias in aliases)
        )

    def profiles(self) -> tuple[RolePermissionView, ...]:
        return tuple(self.profile(role) for role in DemoRole)

    def profile(self, role: DemoRole) -> RolePermissionView:
        user = CurrentUser("Catálogo institucional", role, demo=True)
        experience = self._experience.for_user(user)
        contextual = self._contextual_actions(user)
        contextual_keys = {action.key for action in contextual}
        support = tuple(
            self._support_action(action)
            for action in self._authorization.actions_for_role(role)
            if action not in contextual_keys
            and action not in {"view_demand", "view_history", "comment"}
        )
        actions = tuple(action for action in (*contextual, *support) if not action.exceptional)
        exceptions = tuple(action for action in (*contextual, *support) if action.exceptional)
        stages = self._ordered(
            stage
            for action in (*actions, *exceptions)
            for stage in action.stages
        )
        if self._authorization.can(user, "create_demand"):
            stages = self._ordered(("Registro", *stages))
        gates = self._ordered(gate for action in (*actions, *exceptions) for gate in action.gates)
        return RolePermissionView(
            role=role,
            responsibility=experience.work_description,
            stages=stages,
            actions=actions,
            exceptions=exceptions,
            gates=gates,
            conditions=self._conditions(role),
            restrictions=self._restrictions(role),
        )

    def for_user(
        self,
        user: CurrentUser,
        project_names: dict[int, str] | None = None,
    ) -> UserPermissionView:
        roles = tuple(sorted((role.value for role in user.all_roles), key=str.casefold))
        profiles = tuple(self.profile(role) for role in user.all_roles)
        actions_by_key = {
            action.key: action
            for profile in profiles
            for action in (*profile.actions, *profile.exceptions)
        }
        memberships = tuple(
            MembershipView(
                assignment.project_id,
                (project_names or {}).get(
                    assignment.project_id, f"Projeto #{assignment.project_id}"
                ),
                tuple(sorted((role.value for role in assignment.roles), key=str.casefold)),
            )
            for assignment in user.project_roles
        )
        limitations = (
            ("O perfil selecionado é uma simulação explícita de homologação.",)
            if user.demo
            else (
                "Ações operacionais exigem membership no projeto e, quando aplicável, "
                "atribuição atual.",
                "A disponibilidade final depende do status e dos gates da demanda.",
            )
        )
        return UserPermissionView(
            roles=roles,
            memberships=memberships,
            stages=self._ordered(stage for profile in profiles for stage in profile.stages),
            actions=tuple(actions_by_key.values()),
            gates=self._ordered(gate for profile in profiles for gate in profile.gates),
            limitations=limitations,
            demo=user.demo,
        )

    def for_demand(
        self,
        user: CurrentUser,
        issue: object,
        status: str,
        responsible: str,
        expected_role: str,
        gate: str,
    ) -> DemandPermissionView:
        actions = self._experience.contextual_actions(user, status, issue)
        candidates = self._experience.contextual_actions(
            CurrentUser("Catálogo institucional", DemoRole.ADMINISTRADOR, demo=True),
            status,
            issue,
        )
        candidate_by_key = {candidate.action: candidate for candidate in candidates}
        reasons = tuple(
            f"{candidate.label}: {reason}"
            for key, candidate in candidate_by_key.items()
            if key not in {action.action for action in actions}
            and (reason := self._authorization.denial_reason(user, key, issue))
        )
        evaluation = GateService().evaluate(gate, issue) if gate.startswith("G") else None
        blocker = None
        gate_state = "Sem validação nesta ação"
        if evaluation is not None:
            gate = evaluation.gate
            gate_state = "Atendido" if evaluation.passed else "Pendente"
            if not evaluation.passed:
                blocker = next(
                    (
                        requirement.message
                        for requirement in evaluation.requirements
                        if not requirement.passed
                    ),
                    f"{evaluation.gate} possui pendências.",
                )
        elif not actions and reasons:
            blocker = reasons[0].split(": ", 1)[-1]
        elif not actions:
            blocker = "O status atual não possui ação configurada para este contexto."
        roles = user.roles_for(self._nested_id(issue, "project"))
        return DemandPermissionView(
            roles=tuple(sorted((role.value for role in roles), key=str.casefold)),
            responsible=responsible,
            expected_role=expected_role,
            actions=actions,
            gate=gate,
            gate_state=gate_state,
            blocker=blocker,
            unavailable_reasons=reasons,
        )

    def _contextual_actions(self, user: CurrentUser) -> tuple[PermissionActionView, ...]:
        by_key: dict[str, dict[str, object]] = {}
        for status in self._statuses:
            for action in self._experience.contextual_actions(user, status):
                entry = by_key.setdefault(
                    action.action,
                    {
                        "definition": action,
                        "stages": [],
                        "gates": [],
                        "exceptional": False,
                    },
                )
                stage = self._stage_label(status)
                if stage not in entry["stages"]:
                    entry["stages"].append(stage)
                gate = self._gate_for_action(action.action)
                if gate and gate not in entry["gates"]:
                    entry["gates"].append(gate)
                target = RedmineWorkflowService.target_state_for_action(action.action)
                entry["exceptional"] = bool(
                    entry["exceptional"]
                    or action.requires_reason
                    or target in EXCEPTIONAL_STATUSES | {"Duplicada"}
                    or status in EXCEPTIONAL_STATUSES
                )
        return tuple(
            PermissionActionView(
                key=key,
                label=(definition := value["definition"]).label,
                description=definition.description,
                stages=tuple(value["stages"]),
                gates=tuple(value["gates"]),
                exceptional=bool(value["exceptional"]),
            )
            for key, value in by_key.items()
        )

    def _support_action(self, action: str) -> PermissionActionView:
        form = self._forms.get(action)
        label = self._SUPPORT_LABELS.get(action) or (form.title if form else action)
        gate = self._gate_for_action(action)
        target = RedmineWorkflowService.target_state_for_action(action)
        aliases = self._states.get(target or "", ())
        stage = (
            self._stage_label(aliases[0])
            if aliases and target not in EXCEPTIONAL_STATUSES | {"Duplicada"}
            else ""
        )
        return PermissionActionView(
            key=action,
            label=label,
            description="Permissão de apoio aplicada pelo backend.",
            stages=(stage,) if stage and stage != "" else (),
            gates=(gate,) if gate else (),
            exceptional=bool(target in EXCEPTIONAL_STATUSES | {"Duplicada"}),
        )

    def _conditions(self, role: DemoRole) -> tuple[str, ...]:
        actions = set(self._authorization.actions_for_role(role))
        conditions = ["Usuário autenticado e perfil reconhecido pelo AuthorizationService."]
        if actions.intersection(AuthorizationService.personal_actions()):
            conditions.append(
                "No modo real, ações operacionais exigem membership e atribuição atual."
            )
        if "complement_demand" in actions:
            conditions.append("Responder complementação exige autoria da demanda no modo real.")
        if "manage_exception" in actions:
            conditions.append("Exceções de gate exigem justificativa e registro completos.")
        return tuple(conditions)

    def _restrictions(self, role: DemoRole) -> tuple[str, ...]:
        actions = set(self._authorization.actions_for_role(role))
        restrictions = []
        if "technical_validate" not in actions:
            restrictions.append("Não executa validação técnica.")
        if "homologate" not in actions:
            restrictions.append("Não executa homologação funcional.")
        if "administrative_configuration" not in actions:
            restrictions.append("Não altera configuração administrativa.")
        return tuple(restrictions)

    @staticmethod
    def _gate_for_action(action: str) -> str | None:
        return GateService.gate_for_action(action)

    @staticmethod
    def _stage_label(status: str) -> str:
        states = PermissionCatalogService._configured_states()
        configured_state, aliases = next(
            (
                (state, aliases)
                for state, aliases in states.items()
                if status == state or status in aliases
            ),
            (status, ()),
        )
        workflow_status = next(
            (
                candidate
                for candidate in (status, *aliases, configured_state)
                if candidate in MAIN_FLOW or candidate in EXCEPTIONAL_STATUSES
            ),
            status,
        )
        stage = WorkflowProgressService.macro_stage_label(workflow_status)
        return {
            "Validação": "Validação Técnica",
            "Produção": "Produção / Monitoramento",
        }.get(stage, stage)

    @staticmethod
    def _configured_states() -> dict[str, tuple[str, ...]]:
        document = parse_yaml_file(Path("configs/sema/pds_workflow.yaml"))
        states = document.get("spec", {}).get("states", {}) if document else {}
        return {
            str(state): tuple(str(alias) for alias in aliases)
            for state, aliases in states.items()
            if isinstance(aliases, list)
        }

    @staticmethod
    def _ordered(values: object) -> tuple[str, ...]:
        gate_order = {f"G{index}": index for index in range(1, 9)}
        stage_order = {
            PermissionCatalogService._stage_label(status): index
            for index, status in enumerate(MAIN_FLOW)
        }
        unique = tuple(dict.fromkeys(str(value) for value in values if value))
        return tuple(
            sorted(
                unique,
                key=lambda item: (
                    gate_order.get(item, 99),
                    stage_order.get(item, 99),
                    item.casefold(),
                ),
            )
        )

    @staticmethod
    def _nested_id(resource: object, name: str) -> int | None:
        value = resource.get(name) if isinstance(resource, dict) else getattr(resource, name, None)
        identifier = value.get("id") if isinstance(value, dict) else getattr(value, "id", None)
        try:
            return int(identifier)
        except (TypeError, ValueError):
            return None
