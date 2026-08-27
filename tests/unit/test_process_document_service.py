from types import SimpleNamespace

from app.web.services.process_document_service import ProcessDocumentService


def _issue(status: str = "Em Homologação") -> SimpleNamespace:
    return SimpleNamespace(
        id=17025,
        subject="Painel institucional",
        project={"name": "Projeto PDS"},
        tracker={"name": "Demanda"},
        status={"name": status},
        priority={"name": "Alta"},
        author={"name": "Demandante"},
        assigned_to={"name": "Analista"},
        description="Problema real\ncom contexto.",
        created_on="2026-08-26T10:00:00Z",
        custom_fields=[
            {"id": 1, "name": "Área Solicitante", "value": "CSTI"},
            {"id": 2, "name": "Token secreto", "value": "never-render"},
        ],
        journals=[
            {
                "created_on": "2026-08-26T11:00:00Z",
                "user": {"name": "Analista"},
                "notes": "## Formulário de Triagem\n**Decisão:** Apta para análise",
            }
        ],
        attachments=[
            {
                "id": 900,
                "filename": "DEMANDA-17025_Registro-Triagem_v1.pdf",
                "content_url": "https://redmine/attachments/download/900",
                "created_on": "2026-08-26T11:05:00Z",
                "author": {"name": "Analista"},
            },
            {
                "id": 901,
                "filename": "DEMANDA-17025_Registro-Triagem_v2.pdf",
                "content_url": "https://redmine/attachments/download/901",
                "created_on": "2026-08-26T11:10:00Z",
                "author": {"name": "Analista"},
            },
        ],
    )


def test_catalog_groups_stages_and_marks_latest_version_as_current() -> None:
    catalog = ProcessDocumentService().catalog(_issue())
    triage = next(item for item in catalog if item.definition.key == "triage-record")

    assert triage.status == "VIGENTE"
    assert triage.version == 2
    assert triage.attachment_id == 901
    assert triage.previous_versions[0].status == "SUBSTITUÍDA"
    assert triage.previous_versions[0].version == 1
    assert catalog[-1].definition.stage == "Homologação"
    assert catalog[-1].status == "PENDENTE"


def test_next_filename_increments_without_overwriting_history() -> None:
    filename = ProcessDocumentService().next_filename(_issue(), "triage-record")

    assert filename == "DEMANDA-17025_Registro-Triagem_v3.pdf"


def test_document_uses_redmine_data_and_sanitizes_sensitive_fields() -> None:
    data = ProcessDocumentService().data(_issue(), "triage-record", "Analista")
    rendered = repr(data.sections)

    assert "Projeto PDS" in rendered
    assert "Apta para análise" in rendered
    assert "never-render" not in rendered


def test_pdf_is_valid_and_contains_no_secret_plaintext() -> None:
    service = ProcessDocumentService()
    content = service.render_pdf(service.data(_issue(), "triage-record", "Analista"))

    assert content.startswith(b"%PDF-")
    assert len(content) > 1_000
    assert b"never-render" not in content


def test_legacy_has_no_pds_documents() -> None:
    assert ProcessDocumentService().catalog(_issue(), legacy=True) == ()
