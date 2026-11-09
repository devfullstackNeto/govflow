"""Composição da experiência institucional por papel de demonstração."""

from dataclasses import dataclass

from app.modules.identity import AuthorizationService, CurrentUser, DemoRole
from app.modules.redmine.application.pds_status import canonical_status
from app.modules.redmine.application.workflow_service import RedmineWorkflowService


@dataclass(frozen=True)
class RoleExperience:
    greeting: str
    attention_label: str
    work_title: str
    work_description: str
    primary_action_label: str
    primary_action_url: str
    can_create_demand: bool
    show_my_work: bool
    demands_label: str
    show_projects: bool
    show_governance: bool
    show_engineering: bool
    show_process: bool
    show_admin: bool
    focus_statuses: tuple[str, ...]


@dataclass(frozen=True)
class ContextualAction:
    action: str
    label: str
    description: str
    requires_reason: bool = False
    destructive: bool = False


class RoleExperienceService:
    """Traduz permissões existentes em linguagem e navegação orientadas à tarefa."""

    _COPY = {
        DemoRole.DEMANDANTE: (
            "Demandas",
            "Demandas que precisam da sua complementação",
            "Acompanhe os registros disponíveis e responda às solicitações da CSTI.",
            "Registrar demanda",
            "/demands/new",
        ),
        DemoRole.GESTOR: (
            "Decisões da área",
            "Demandas aguardando decisão do negócio",
            "Priorize necessidades, confirme valor e acompanhe resultados.",
            "Revisar demandas",
            "/my-work",
        ),
        DemoRole.ANALISTA: (
            "Fila de triagem",
            "Demandas aguardando triagem e análise",
            "Qualifique registros e conduza cada demanda à próxima decisão.",
            "Abrir fila de trabalho",
            "/my-work",
        ),
        DemoRole.EXECUTOR: (
            "Execução",
            "Itens prontos para execução ou correção",
            "Acompanhe entregas, impedimentos e validações técnicas.",
            "Ver itens em execução",
            "/demands?status=open",
        ),
        DemoRole.VALIDADOR: (
            "Validação técnica",
            "Entregas aguardando sua validação",
            "Verifique critérios, evidências e pendências antes de liberar.",
            "Revisar validações",
            "/my-work",
        ),
        DemoRole.HOMOLOGADOR: (
            "Homologação",
            "Demandas aguardando sua homologação",
            "Confirme o resultado esperado e registre ressalvas quando necessário.",
            "Revisar homologações",
            "/my-work",
        ),
        DemoRole.FISCAL: (
            "Recebimento",
            "Entregas aguardando fiscalização ou recebimento",
            "Confira produtos, evidências, medição e pendências contratuais.",
            "Abrir recebimentos",
            "/my-work",
        ),
        DemoRole.GOVERNANCA: (
            "Governança por exceção",
            "Exceções e gates que precisam de acompanhamento",
            "Atue sobre bloqueios, riscos e decisões sem responsável.",
            "Ver gates e pendências",
            "/governance/gates",
        ),
        DemoRole.ADMINISTRADOR: (
            "Operação do GovFlow",
            "Diagnósticos e configurações que exigem administração",
            "Acompanhe integrações, catálogos, workflow e saúde do ambiente.",
            "Abrir administração",
            "/admin/infrastructure",
        ),
    }
    _FOCUS = {
        DemoRole.DEMANDANTE: ("Em Complementação",),
        DemoRole.GESTOR: ("Priorizada", "Em Homologação", "Em Recebimento"),
        DemoRole.ANALISTA: ("Nova", "Em Triagem", "Em Análise", "Priorizada"),
        DemoRole.EXECUTOR: ("Planejada", "Em Execução", "Em Correção", "Bloqueada"),
        DemoRole.VALIDADOR: ("Em Validação Técnica",),
        DemoRole.HOMOLOGADOR: ("Em Homologação",),
        DemoRole.FISCAL: ("Implantada", "Em Recebimento"),
        DemoRole.GOVERNANCA: ("Bloqueada", "Suspensa", "Rejeitada"),
        DemoRole.ADMINISTRADOR: (),
    }

    def for_user(self, user: CurrentUser) -> RoleExperience:
        title, attention, description, action_label, action_url = self._COPY[user.role]
        authorization = AuthorizationService()
        return RoleExperience(
            greeting=title,
            attention_label=attention,
            work_title=title,
            work_description=description,
            primary_action_label=action_label,
            primary_action_url=action_url,
            can_create_demand=authorization.can(user, "create_demand"),
            show_my_work=(not user.demo and user.authenticated)
            or user.role is not DemoRole.DEMANDANTE,
            demands_label="Demandas",
            show_projects=user.role is not DemoRole.DEMANDANTE,
            show_governance=user.role is DemoRole.ANALISTA
            or authorization.can(user, "view_governance"),
            show_engineering=user.role
            in {
                DemoRole.ANALISTA,
                DemoRole.EXECUTOR,
                DemoRole.VALIDADOR,
                DemoRole.GOVERNANCA,
                DemoRole.ADMINISTRADOR,
            },
            show_process=user.role
            in {
                DemoRole.ANALISTA,
                DemoRole.HOMOLOGADOR,
                DemoRole.FISCAL,
                DemoRole.ADMINISTRADOR,
            },
            show_admin=authorization.can(user, "admin"),
            focus_statuses=self.focus_statuses(user),
        )

    def focus_statuses(self, user: CurrentUser) -> tuple[str, ...]:
        """Combina as filas de todos os papéis reais do usuário sem duplicá-las."""

        roles = user.all_roles if not user.demo else frozenset({user.role})
        return tuple(
            dict.fromkeys(status for role in roles for status in self._FOCUS.get(role, ()))
        )

    def contextual_actions(
        self,
        user: CurrentUser,
        status: str,
        resource: object | None = None,
    ) -> tuple[ContextualAction, ...]:
        """Retorna somente ações compatíveis com o estado e o RBAC existentes."""

        candidates = {
            "Nova": (("triage", "Avançar para triagem", "Iniciar qualificação", False),),
            "Em Triagem": (
                ("analyze", "Avançar para análise", "Concluir a triagem", False),
                (
                    "request_complement",
                    "Solicitar complementação",
                    "Devolver ao demandante",
                    True,
                ),
            ),
            "Em Análise": (
                ("prioritize", "Priorizar", "Concluir análise e registrar prioridade", False),
                (
                    "request_complement",
                    "Solicitar complementação",
                    "Devolver ao demandante",
                    True,
                ),
                ("reject", "Rejeitar", "Encerrar por inviabilidade", True),
                ("suspend_demand", "Suspender demanda", "Registrar suspensão", True),
            ),
            "Em Complementação": (
                (
                    "complement_demand",
                    "Responder complementação",
                    "Responder às pendências da análise",
                    True,
                ),
            ),
            "Priorizada": (
                ("plan", "Autorizar planejamento", "Planejar execução", False),
                ("suspend_demand", "Suspender demanda", "Registrar suspensão", True),
            ),
            "Planejada": (
                ("start_execution", "Iniciar execução", "Assumir o trabalho", False),
                ("suspend_demand", "Suspender demanda", "Registrar suspensão", True),
            ),
            "Suspensa": (
                ("resume_demand", "Retomar demanda", "Retornar à etapa de origem", True),
            ),
            "Em Execução": (
                ("send_to_validation", "Enviar para validação", "Concluir entrega", False),
                ("block", "Registrar bloqueio", "Informar impedimento", True),
            ),
            "Em Correção": (
                (
                    "send_to_validation",
                    "Reenviar para validação",
                    "Comprovar as correções executadas",
                    False,
                ),
                ("block", "Registrar bloqueio", "Informar impedimento", True),
            ),
            "Bloqueada": (
                (
                    "resume_execution",
                    "Retomar execução",
                    "Registrar a resolução do impedimento",
                    False,
                ),
            ),
            "Em Validação Técnica": (
                ("technical_validate", "Aprovar validação", "Enviar à homologação", False),
                (
                    "reject_to_correction",
                    "Devolver para correção",
                    "Registrar não conformidade",
                    True,
                ),
            ),
            "Em Homologação": (
                ("homologate", "Aprovar homologação", "Liberar implantação", False),
                (
                    "homologate_with_reservation",
                    "Aprovar com ressalva",
                    "Liberar com observação registrada",
                    True,
                ),
                (
                    "reject_homologation",
                    "Reprovar",
                    "Registrar resultado negativo",
                    True,
                ),
                (
                    "reject_to_correction",
                    "Devolver para correção",
                    "Registrar pendências e retornar à execução técnica",
                    True,
                ),
                ("block_homologation", "Bloquear", "Impedir avanço", True),
            ),
            "Pronta para Implantação": (
                ("deploy", "Confirmar implantação", "Registrar entrada em produção", False),
            ),
            "Implantada": (
                ("send_to_receipt", "Enviar para recebimento", "Iniciar conferência fiscal", True),
            ),
            "Em Recebimento": (
                ("record_receipt", "Registrar recebimento", "Encerrar o ciclo", True),
                ("block", "Registrar bloqueio", "Informar impedimento", True),
            ),
            "Encerrada": (("reopen", "Reabrir demanda", "Retornar à triagem", True),),
        }
        authorization = AuthorizationService()
        return tuple(
            ContextualAction(
                action,
                label,
                description,
                requires_reason,
                action
                in {
                    "reject",
                    "reject_homologation",
                    "block",
                    "block_homologation",
                },
            )
            for action, label, description, requires_reason in candidates.get(
                canonical_status(status), ()
            )
            if authorization.can(user, action, resource)
            and RedmineWorkflowService.action_is_configured_for_status(status, action)
        )
