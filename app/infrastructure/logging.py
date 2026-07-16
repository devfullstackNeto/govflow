"""Configuração padronizada de logging para o Runtime."""

import logging

from rich.logging import RichHandler


def configure_logger(level: str) -> logging.Logger:
    """Configura e retorna o logger raiz do GovFlow sem duplicar handlers."""

    logger = logging.getLogger("govflow")
    logger.setLevel(level.upper())
    logger.propagate = False

    if not logger.handlers:
        handler = RichHandler(rich_tracebacks=True, show_path=False)
        handler.setFormatter(logging.Formatter("%(message)s"))
        logger.addHandler(handler)

    return logger
