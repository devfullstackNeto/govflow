from types import SimpleNamespace

from app.modules.redmine.application.evidence_service import (
    AttachEvidenceUseCase,
    EvidenceFile,
)
from app.modules.redmine.domain import RedmineIssueUpdateError


class Reader:
    def __init__(self, attachments=None) -> None:
        self.attachments = list(attachments or [])

    def issue(self, issue_id):
        del issue_id
        return SimpleNamespace(attachments=self.attachments)


class Writer:
    def __init__(self, reader, failing=()) -> None:
        self.reader = reader
        self.failing = set(failing)
        self.calls = []

    def upload_and_attach(self, issue_id, content, filename, **kwargs):
        self.calls.append((issue_id, filename, kwargs))
        if filename in self.failing:
            raise RedmineIssueUpdateError("Falha segura.")
        self.reader.attachments.append(
            SimpleNamespace(
                id=100 + len(self.reader.attachments),
                filename=filename,
                filesize=len(content),
                content_type=kwargs["content_type"],
                content_url=f"https://redmine/attachments/{filename}",
            )
        )


def _file(name: str) -> EvidenceFile:
    return EvidenceFile(name, "text/plain", b"conteudo")


def test_attaches_each_file_confirms_id_and_records_a_journal() -> None:
    reader = Reader()
    writer = Writer(reader)

    result = AttachEvidenceUseCase(writer, reader).execute(
        42,
        [_file("evidence-one.txt"), _file("evidence-two.txt")],
        origin="Registro da demanda",
    )

    assert [item.attachment_id for item in result.attached] == [100, 101]
    assert result.failed == ()
    assert writer.calls[0][2]["notes"] == (
        "Evidência 'evidence-one.txt' anexada à demanda."
    )
    assert writer.calls[0][2]["description"].endswith("Registro da demanda")


def test_partial_failure_keeps_confirmed_files_and_continues() -> None:
    reader = Reader()
    writer = Writer(reader, failing={"bad.txt"})

    result = AttachEvidenceUseCase(writer, reader).execute(
        42,
        [_file("good.txt"), _file("bad.txt"), _file("other.txt")],
        origin="Etapa Em Execução",
    )

    assert [item.filename for item in result.attached] == ["good.txt", "other.txt"]
    assert result.failed[0].filename == "bad.txt"
    assert result.partial is True


def test_retry_skips_file_already_confirmed_by_name_and_size() -> None:
    existing = SimpleNamespace(
        id=81,
        filename="same.txt",
        filesize=8,
        content_type="text/plain",
        content_url="https://redmine/attachments/81",
    )
    reader = Reader([existing])
    writer = Writer(reader)

    result = AttachEvidenceUseCase(writer, reader).execute(
        42,
        [_file("same.txt")],
        origin="Etapa Nova",
    )

    assert result.skipped[0].attachment_id == 81
    assert result.skipped[0].already_present is True
    assert writer.calls == []
