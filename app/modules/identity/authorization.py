"""Portas de autorização; o simulador não representa autenticação institucional."""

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
class CurrentUser:
    name: str
    role: DemoRole
    demo: bool = True


class AuthorizationService:
    """Autoriza no backend; templates não são a fronteira de segurança."""

    def can(
        self,
        user: CurrentUser,
        action: str,
        resource: object | None = None,
    ) -> bool:
        """Retorna se o perfil pode executar a ação solicitada.

        ``resource`` é intencionalmente parte do contrato: a futura identidade
        institucional poderá acrescentar regras por projeto, demandante ou papel
        do Redmine sem espalhar decisões pelas rotas.
        """

        del resource
        grants = {
            "create_demand": {DemoRole.DEMANDANTE, DemoRole.GESTOR, DemoRole.ADMINISTRADOR},
            "view_demand": set(DemoRole),
            "view_history": set(DemoRole),
            "add_evidence": {
                DemoRole.DEMANDANTE,
                DemoRole.EXECUTOR,
                DemoRole.ANALISTA,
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
            "technical_validate": {
                DemoRole.VALIDADOR,
                DemoRole.ADMINISTRADOR,
            },
            "technical_validation": {DemoRole.VALIDADOR, DemoRole.ADMINISTRADOR},
            "homologate": {DemoRole.HOMOLOGADOR, DemoRole.ADMINISTRADOR},
            "homologate_with_reservation": {
                DemoRole.HOMOLOGADOR,
                DemoRole.ADMINISTRADOR,
            },
            "reject_to_correction": {DemoRole.VALIDADOR, DemoRole.ADMINISTRADOR},
            "reject_homologation": {DemoRole.HOMOLOGADOR, DemoRole.ADMINISTRADOR},
            "block_homologation": {DemoRole.HOMOLOGADOR, DemoRole.ADMINISTRADOR},
            "start_execution": {DemoRole.EXECUTOR, DemoRole.ADMINISTRADOR},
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
            "cancel": {DemoRole.GESTOR, DemoRole.GOVERNANCA, DemoRole.ADMINISTRADOR},
            "block": {DemoRole.EXECUTOR, DemoRole.ANALISTA, DemoRole.ADMINISTRADOR},
            "mark_duplicate": {DemoRole.ANALISTA, DemoRole.GESTOR, DemoRole.ADMINISTRADOR},
            "reject": {DemoRole.VALIDADOR, DemoRole.HOMOLOGADOR, DemoRole.ADMINISTRADOR},
            "reopen": {DemoRole.GESTOR, DemoRole.GOVERNANCA, DemoRole.ADMINISTRADOR},
        }
        return user.role in grants.get(action, set())
