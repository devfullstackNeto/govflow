"""Validação pura de evidências externas antes do envio ao Redmine."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class ValidatedEvidence:
    filename: str
    content_type: str
    content: bytes


class EvidenceValidationError(ValueError):
    """Erro seguro e apresentável de validação de evidência."""


class EvidenceUploadService:
    """Aplica limites institucionais sem conhecer FastAPI ou Redmine."""

    MAX_SIZE = 10 * 1024 * 1024
    ALLOWED_EXTENSIONS = {
        ".csv",
        ".doc",
        ".docx",
        ".jpeg",
        ".jpg",
        ".ods",
        ".odt",
        ".pdf",
        ".png",
        ".txt",
        ".xls",
        ".xlsx",
    }

    def validate(
        self,
        filename: str | None,
        content_type: str | None,
        content: bytes,
    ) -> ValidatedEvidence:
        original = filename or ""
        if not original or Path(original).name != original or ".." in original:
            raise EvidenceValidationError("O nome do arquivo de evidência é inválido.")
        suffix = Path(original).suffix.casefold()
        if suffix not in self.ALLOWED_EXTENSIONS:
            raise EvidenceValidationError("O tipo de arquivo não é permitido como evidência.")
        if not content:
            raise EvidenceValidationError("Selecione um arquivo de evidência não vazio.")
        if len(content) > self.MAX_SIZE:
            raise EvidenceValidationError("A evidência excede o limite de 10 MB.")
        stem = re.sub(r"[^A-Za-z0-9._-]+", "-", Path(original).stem).strip("-._")
        safe_name = f"{stem or 'evidencia'}{suffix}"
        return ValidatedEvidence(
            filename=safe_name,
            content_type=content_type or "application/octet-stream",
            content=content,
        )
