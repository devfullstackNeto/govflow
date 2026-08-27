import pytest

from app.web.services.evidence_upload_service import (
    EvidenceUploadService,
    EvidenceValidationError,
)


def test_accepts_and_sanitizes_supported_evidence() -> None:
    result = EvidenceUploadService().validate(
        "evidência técnica.pdf", "application/pdf", b"%PDF-evidence"
    )

    assert result.filename == "evid-ncia-t-cnica.pdf"
    assert result.content_type == "application/pdf"


@pytest.mark.parametrize("filename", ["malware.exe", "../segredo.pdf", "folder/file.pdf"])
def test_rejects_unsafe_or_unsupported_filename(filename: str) -> None:
    with pytest.raises(EvidenceValidationError):
        EvidenceUploadService().validate(filename, None, b"content")


def test_rejects_empty_and_oversized_evidence() -> None:
    service = EvidenceUploadService()
    with pytest.raises(EvidenceValidationError):
        service.validate("evidence.pdf", "application/pdf", b"")
    with pytest.raises(EvidenceValidationError):
        service.validate("evidence.pdf", "application/pdf", b"x" * (service.MAX_SIZE + 1))
