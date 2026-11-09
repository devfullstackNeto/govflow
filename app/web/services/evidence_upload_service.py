"""Validação pura de evidências externas antes do envio ao Redmine."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from io import BytesIO
from pathlib import Path
from zipfile import BadZipFile, ZipFile

from app.modules.redmine.application.evidence_service import EvidenceFile


@dataclass(frozen=True)
class EvidencePolicy:
    max_file_size: int = 10 * 1024 * 1024
    max_files: int = 10
    max_total_size: int = 50 * 1024 * 1024


ValidatedEvidence = EvidenceFile


class EvidenceValidationError(ValueError):
    """Erro seguro e apresentável de validação de evidência."""


class EvidenceBatchValidationError(EvidenceValidationError):
    """Agrupa erros sem descartar a identificação do arquivo inválido."""

    def __init__(self, errors: dict[str, str]) -> None:
        super().__init__("Revise os arquivos de evidência antes de continuar.")
        self.errors = errors


class EvidenceUploadService:
    """Aplica limites institucionais sem conhecer FastAPI ou Redmine."""

    MAX_SIZE = 10 * 1024 * 1024
    DANGEROUS_EXTENSIONS = {
        ".bat",
        ".cmd",
        ".com",
        ".dll",
        ".exe",
        ".jar",
        ".msi",
        ".ps1",
        ".scr",
        ".sh",
    }
    MIME_TYPES = {
        ".csv": {"text/csv", "application/csv", "text/plain"},
        ".doc": {"application/msword"},
        ".docx": {
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
        },
        ".jpeg": {"image/jpeg"},
        ".jpg": {"image/jpeg"},
        ".json": {"application/json", "text/json", "text/plain"},
        ".odp": {"application/vnd.oasis.opendocument.presentation"},
        ".ods": {"application/vnd.oasis.opendocument.spreadsheet"},
        ".odt": {"application/vnd.oasis.opendocument.text"},
        ".pdf": {"application/pdf"},
        ".png": {"image/png"},
        ".ppt": {"application/vnd.ms-powerpoint"},
        ".pptx": {
            "application/vnd.openxmlformats-officedocument.presentationml.presentation"
        },
        ".rtf": {"application/rtf", "text/rtf"},
        ".txt": {"text/plain"},
        ".webp": {"image/webp"},
        ".xls": {"application/vnd.ms-excel"},
        ".xlsx": {"application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"},
        ".xml": {"application/xml", "text/xml", "text/plain"},
        ".yaml": {"application/yaml", "application/x-yaml", "text/yaml", "text/x-yaml"},
        ".yml": {"application/yaml", "application/x-yaml", "text/yaml", "text/x-yaml"},
    }
    ALLOWED_EXTENSIONS = frozenset(MIME_TYPES)
    TEXT_EXTENSIONS = {".csv", ".json", ".txt", ".xml", ".yaml", ".yml"}
    ZIP_FORMATS = {
        ".docx": "word/",
        ".odp": "mimetype",
        ".ods": "mimetype",
        ".odt": "mimetype",
        ".pptx": "ppt/",
        ".xlsx": "xl/",
    }

    def __init__(self, policy: EvidencePolicy | None = None) -> None:
        self.policy = policy or EvidencePolicy()

    def validate(
        self,
        filename: str | None,
        content_type: str | None,
        content: bytes,
    ) -> ValidatedEvidence:
        original = filename or ""
        self._validate_name(original)
        suffix = Path(original).suffix.casefold()
        if suffix not in self.ALLOWED_EXTENSIONS:
            raise EvidenceValidationError("O tipo de arquivo não é permitido como evidência.")
        if not content:
            raise EvidenceValidationError("Selecione um arquivo de evidência não vazio.")
        if len(content) > self.policy.max_file_size:
            limit = self.policy.max_file_size // (1024 * 1024)
            raise EvidenceValidationError(f"A evidência excede o limite de {limit} MB.")
        normalized_type = (content_type or "application/octet-stream").split(";", 1)[0].lower()
        allowed_types = self.MIME_TYPES[suffix] | {"application/octet-stream"}
        if normalized_type not in allowed_types:
            raise EvidenceValidationError(
                "O Content-Type informado não corresponde ao tipo de arquivo."
            )
        if not self._matches_signature(suffix, content):
            raise EvidenceValidationError(
                "O conteúdo do arquivo não corresponde ao formato informado."
            )
        stem = re.sub(r"[^\w.-]+", "-", Path(original).stem, flags=re.ASCII).strip("-._")
        safe_name = f"{stem or 'evidencia'}{suffix}"
        return ValidatedEvidence(safe_name, normalized_type, content)

    def validate_many(
        self,
        files: list[tuple[str | None, str | None, bytes]],
    ) -> list[ValidatedEvidence]:
        errors: dict[str, str] = {}
        if len(files) > self.policy.max_files:
            errors["__batch__"] = (
                f"Selecione no máximo {self.policy.max_files} arquivos por operação."
            )
        total_size = sum(len(content) for _, _, content in files)
        if total_size > self.policy.max_total_size:
            limit = self.policy.max_total_size // (1024 * 1024)
            errors["__total__"] = f"O conjunto de arquivos excede o limite total de {limit} MB."
        validated: list[ValidatedEvidence] = []
        for index, (filename, content_type, content) in enumerate(files, start=1):
            label = filename or f"Arquivo {index}"
            try:
                validated.append(self.validate(filename, content_type, content))
            except EvidenceValidationError as error:
                errors[label] = str(error)
        if errors:
            raise EvidenceBatchValidationError(errors)
        return validated

    def _validate_name(self, original: str) -> None:
        if (
            not original
            or Path(original).name != original
            or any(separator in original for separator in ("/", "\\"))
            or ".." in original
            or any(ord(character) < 32 for character in original)
        ):
            raise EvidenceValidationError("O nome do arquivo de evidência é inválido.")
        suffixes = [suffix.casefold() for suffix in Path(original).suffixes]
        if any(suffix in self.DANGEROUS_EXTENSIONS for suffix in suffixes):
            raise EvidenceValidationError("O nome contém uma extensão perigosa.")

    def _matches_signature(self, suffix: str, content: bytes) -> bool:
        if suffix == ".pdf":
            return content.startswith(b"%PDF-")
        if suffix == ".png":
            return content.startswith(b"\x89PNG\r\n\x1a\n")
        if suffix in {".jpg", ".jpeg"}:
            return content.startswith(b"\xff\xd8\xff")
        if suffix == ".webp":
            return len(content) >= 12 and content[:4] == b"RIFF" and content[8:12] == b"WEBP"
        if suffix in {".doc", ".xls", ".ppt"}:
            return content.startswith(b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1")
        if suffix == ".rtf":
            return content.lstrip().startswith(b"{\\rtf")
        if suffix in self.ZIP_FORMATS:
            return self._valid_zip_format(content, self.ZIP_FORMATS[suffix])
        if suffix in self.TEXT_EXTENSIONS:
            return self._valid_text_format(suffix, content)
        return False

    @staticmethod
    def _valid_zip_format(content: bytes, marker: str) -> bool:
        try:
            with ZipFile(BytesIO(content)) as archive:
                names = archive.namelist()
        except (BadZipFile, OSError):
            return False
        return marker in names or any(name.startswith(marker) for name in names)

    @staticmethod
    def _valid_text_format(suffix: str, content: bytes) -> bool:
        if b"\x00" in content:
            return False
        try:
            text = content.decode("utf-8-sig").strip()
        except UnicodeDecodeError:
            return False
        if not text:
            return False
        if suffix == ".json":
            try:
                json.loads(text)
            except json.JSONDecodeError:
                return False
        if suffix == ".xml":
            return text.startswith("<") and text.endswith(">")
        return True
