"""Interfaces abstratas para adaptadores de infraestrutura."""

from typing import Protocol


class Provider(Protocol):
    """Porta para uma plataforma externa."""


class Installer(Protocol):
    """Porta para preparação de ambientes e componentes."""


class Generator(Protocol):
    """Porta para geração de artefatos."""


class Exporter(Protocol):
    """Porta para exportação de dados ou artefatos."""


class Importer(Protocol):
    """Porta para importação de dados ou artefatos."""


class Validator(Protocol):
    """Porta para validação de regras, configurações ou artefatos."""
