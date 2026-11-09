import pytest

from app.web.services.evidence_upload_service import (
    EvidenceBatchValidationError,
    EvidencePolicy,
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


def test_rejects_mime_signature_and_dangerous_double_extension() -> None:
    service = EvidenceUploadService()
    with pytest.raises(EvidenceValidationError, match="Content-Type"):
        service.validate("evidence.pdf", "image/png", b"%PDF-test")
    with pytest.raises(EvidenceValidationError, match="conteúdo"):
        service.validate("evidence.pdf", "application/pdf", b"not-a-pdf")
    with pytest.raises(EvidenceValidationError, match="perigosa"):
        service.validate("evidence.exe.pdf", "application/pdf", b"%PDF-test")


def test_batch_enforces_count_and_total_limits() -> None:
    service = EvidenceUploadService(
        EvidencePolicy(max_file_size=20, max_files=1, max_total_size=10)
    )
    with pytest.raises(EvidenceBatchValidationError) as captured:
        service.validate_many(
            [
                ("one.txt", "text/plain", b"123456"),
                ("two.txt", "text/plain", b"123456"),
            ]
        )

    assert "__batch__" in captured.value.errors
    assert "__total__" in captured.value.errors
