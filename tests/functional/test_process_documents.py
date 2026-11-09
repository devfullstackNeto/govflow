from types import SimpleNamespace

from fastapi.testclient import TestClient

from app.modules.redmine.application.models import Attachment, Issue
from app.web import main


class Reader:
    def __init__(self) -> None:
        self.attached = False
        self.evidence = []

    def issue(self, issue_id: int) -> Issue:
        attachments = (
            [
                Attachment(
                    id=81,
                    filename=f"DEMANDA-{issue_id}_Ficha-Registro_v1.pdf",
                    filesize=2048,
                    content_type="application/pdf",
                    content_url="https://redmine.example/attachments/download/81",
                    created_on="2026-08-26T10:30:00Z",
                    author={"name": "Demandante"},
                )
            ]
            if self.attached
            else []
        )
        attachments.extend(self.evidence)
        return Issue(
            id=issue_id,
            subject="Demanda institucional",
            project={"name": "PDS"},
            tracker={"name": "Demanda"},
            status={"name": "Nova"},
            priority={"name": "Normal"},
            author={"name": "Demandante"},
            assigned_to=None,
            description="Necessidade institucional",
            created_on="2026-08-26T10:00:00Z",
            custom_fields=[{"id": 4, "name": "Área Solicitante", "value": "CSTI"}],
            journals=[],
            attachments=attachments,
        )


class Writer:
    def __init__(self, reader: Reader) -> None:
        self.reader = reader
        self.calls = []

    def upload_and_attach(self, issue_id, content, filename, **kwargs):
        self.calls.append((issue_id, content, filename, kwargs))
        self.reader.attached = True
        if not filename.startswith("DEMANDA-"):
            self.reader.evidence.append(
                Attachment(
                    id=90 + len(self.reader.evidence),
                    filename=filename,
                    filesize=len(content),
                    content_type=kwargs.get("content_type"),
                    description=kwargs.get("description"),
                    content_url=f"https://redmine.example/attachments/{filename}",
                )
            )


def _configure(monkeypatch):
    reader = Reader()
    writer = Writer(reader)
    settings = SimpleNamespace(
        redmine_url="https://redmine.example",
        redmine_api_key="secret-not-rendered",
        demo_mode=True,
        presentation_mode=False,
    )
    monkeypatch.setattr(main, "_services", lambda: (reader, None, settings.redmine_url))
    monkeypatch.setattr(
        main,
        "ConfigManager",
        lambda: SimpleNamespace(load=lambda: settings),
    )
    monkeypatch.setattr(main, "IssueWriter", lambda *_args: writer)
    return reader, writer


def test_document_page_and_pdf_use_real_issue_data(monkeypatch) -> None:
    _configure(monkeypatch)
    client = TestClient(main.app)

    page = client.get("/demands/42/documents/registration-fiche")
    pdf = client.get("/demands/42/documents/registration-fiche/pdf")

    assert page.status_code == 200
    assert "Ficha de Registro da Demanda" in page.text
    assert "Necessidade institucional" in page.text
    assert "secret-not-rendered" not in page.text
    assert pdf.status_code == 200
    assert pdf.headers["content-type"] == "application/pdf"
    assert pdf.content.startswith(b"%PDF-")


def test_attach_document_uploads_then_confirms_redmine_attachment(monkeypatch) -> None:
    _, writer = _configure(monkeypatch)
    client = TestClient(main.app)
    client.cookies.set("govflow_demo_role", "Demandante")
    client.headers["Origin"] = "http://testserver"

    response = client.post(
        "/demands/42/documents/registration-fiche/attach",
        follow_redirects=False,
    )

    assert response.status_code == 303
    assert response.headers["location"] == "/demands/42#documents"
    assert writer.calls[0][0] == 42
    assert writer.calls[0][1].startswith(b"%PDF-")
    assert writer.calls[0][2] == "DEMANDA-42_Ficha-Registro_v1.pdf"
    assert "gerado e anexado" in writer.calls[0][3]["notes"]


def test_completed_action_reuses_existing_generator_and_attaches_document(monkeypatch) -> None:
    reader, writer = _configure(monkeypatch)

    warning = main._attach_process_document_for_completed_action(
        reader,
        writer,
        42,
        "registration-fiche",
        "Demandante",
    )

    assert warning is None
    assert writer.calls[0][2] == "DEMANDA-42_Ficha-Registro_v1.pdf"
    assert writer.calls[0][1].startswith(b"%PDF-")


def test_external_evidence_uses_redmine_upload_and_rejects_executable(monkeypatch) -> None:
    _, writer = _configure(monkeypatch)
    client = TestClient(main.app)
    client.cookies.set("govflow_demo_role", "Analista CSTI")
    client.headers["Origin"] = "http://testserver"

    success = client.post(
        "/demands/42/evidence",
        files={"evidence": ("evidencia.pdf", b"%PDF-test", "application/pdf")},
        follow_redirects=False,
    )
    rejected = client.post(
        "/demands/42/evidence",
        files={"evidence": ("script.exe", b"unsafe", "application/octet-stream")},
    )

    assert success.status_code == 303
    assert success.headers["location"] == "/demands/42#documents"
    assert writer.calls[-1][2] == "evidencia.pdf"
    assert writer.calls[-1][3]["content_type"] == "application/pdf"
    assert rejected.status_code == 422
    assert "extensão perigosa" in rejected.text


def test_external_evidence_supports_multiple_files_and_enforces_role(monkeypatch) -> None:
    _, writer = _configure(monkeypatch)
    client = TestClient(main.app)
    client.cookies.set("govflow_demo_role", "Homologador")
    client.headers["Origin"] = "http://testserver"

    response = client.post(
        "/demands/42/evidence",
        files=[
            ("evidence", ("relatorio.pdf", b"%PDF-report", "application/pdf")),
            ("evidence", ("notas.txt", b"evidencia", "text/plain")),
        ],
        follow_redirects=False,
    )

    assert response.status_code == 303
    assert [call[2] for call in writer.calls[-2:]] == ["relatorio.pdf", "notas.txt"]
    assert writer.calls[-1][3]["notes"] == "Evidência 'notas.txt' anexada à demanda."

    client.cookies.set("govflow_demo_role", "Fiscal")
    forbidden = client.post(
        "/demands/42/evidence",
        files={"evidence": ("fiscal.txt", b"evidencia", "text/plain")},
    )
    assert forbidden.status_code == 403
    assert all(call[2] != "fiscal.txt" for call in writer.calls)
