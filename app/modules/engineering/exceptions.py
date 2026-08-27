"""Erros sanitizados da integração de Engenharia."""


class EngineeringIntegrationError(RuntimeError):
    """Erro base que não expõe detalhes internos do Agent ou do EA."""


class EngineeringUnavailableError(EngineeringIntegrationError):
    """Agent, Enterprise Architect ou repositório não está acessível."""


class EngineeringContractError(EngineeringIntegrationError):
    """O Agent respondeu fora do contrato versionado esperado."""


class EngineeringAuthenticationError(EngineeringIntegrationError):
    """A autenticação entre GovFlow e Agent foi recusada."""
