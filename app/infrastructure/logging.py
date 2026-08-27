"""Configuração padronizada de logging para o Runtime."""

import json
import logging
from datetime import UTC, datetime

from rich.logging import RichHandler


class StructuredFormatter(logging.Formatter):
    """Serializa metadados operacionais sem incluir payloads ou credenciais."""

    def format(self, record: logging.LogRecord) -> str:
        event = {
            "timestamp": datetime.now(UTC).isoformat(timespec="seconds"),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        correlation_id = getattr(record, "correlation_id", None)
        if correlation_id:
            event["correlation_id"] = str(correlation_id)
        return json.dumps(event, ensure_ascii=False)


def configure_logger(level: str, *, structured: bool = False) -> logging.Logger:
    """Configura e retorna o logger raiz do GovFlow sem duplicar handlers."""

    logger = logging.getLogger("govflow")
    logger.setLevel(level.upper())
    logger.propagate = False

    if not logger.handlers:
        handler = RichHandler(rich_tracebacks=True, show_path=False)
        formatter: logging.Formatter = (
            StructuredFormatter() if structured else logging.Formatter("%(message)s")
        )
        handler.setFormatter(formatter)
        logger.addHandler(handler)

    return logger
