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

    def can(self, user: CurrentUser, action: str) -> bool:
        grants = {
            "create_demand": {DemoRole.DEMANDANTE, DemoRole.GESTOR, DemoRole.ADMINISTRADOR},
            "technical_validation": {DemoRole.VALIDADOR, DemoRole.ADMINISTRADOR},
            "homologate": {DemoRole.HOMOLOGADOR, DemoRole.ADMINISTRADOR},
            "execute": {DemoRole.EXECUTOR, DemoRole.ADMINISTRADOR},
            "admin": {DemoRole.ADMINISTRADOR},
        }
        return user.role in grants.get(action, set())
