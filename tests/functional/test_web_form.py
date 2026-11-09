import pytest
from fastapi.testclient import TestClient

from app.modules.redmine.application.evidence_service import (
    ConfirmedEvidence,
    EvidenceAttachmentResult,
)
from app.modules.redmine.application.models import (
    IssuePriority,
    Project,
    ProjectDetails,
    Tracker,
)
from app.web import main


class FakeReader:
    def demand_options(self):
        projects = [Project(id=1, name="PDS", identifier="pds")]
        priorities = [IssuePriority(id=1, name="Normal")]
        return projects, priorities, []

    def trackers(self):
        return [Tracker(id=2, name="Demanda")]

    def users(self):
        return []

    def custom_fields(self):
        return []

    def project_details(self, project_id):
        return ProjectDetails(
            id=project_id,
            name="PDS",
            identifier="pds",
            trackers=self.trackers(),
            issue_custom_fields=[],
        )


class FakeWriter:
    demand = None

    def execute(self, demand):
        from app.modules.redmine.application.models import CreatedIssue

        self.demand = demand
        return CreatedIssue(id=9, subject=demand.title)


@pytest.mark.usefixtures("demo_portal")
def test_web_form_creates_and_displays_issue(monkeypatch) -> None:
    writer = FakeWriter()
    monkeypatch.setattr(
        main,
        "_services",
        lambda: (FakeReader(), writer, "http://redmine"),
    )
    client = TestClient(main.app)

    response = client.post(
        "/demands",
        data={
            "project_id": "1",
            "requester_area": "TI",
            "title": "Demanda web",
            "description": "Descrição válida",
            "requester": "Ana",
            "perceived_impact": "Alto",
        },
    )

    assert response.status_code == 200
    assert "criada e registrada com sucesso no Redmine" in response.text
    assert "Demanda #9" in response.text
    assert "PDS" in response.text
    assert "Demanda" in response.text
    assert "Normal" in response.text
    assert "## Necessidade" in response.text
    assert "http://redmine/issues/9" in response.text
    assert "Registrar nova demanda" in response.text
    assert "Ver Dashboard" in response.text
    assert "Ver Demandas" in response.text
    assert "Acompanhar no GovFlow" in response.text
    assert 'href="/demands/9"' in response.text
    assert "Abrir no Redmine" in response.text
    assert writer.demand is not None
    assert "Impacto percebido: Alto" in writer.demand.description


@pytest.mark.usefixtures("demo_portal")
def test_creation_accepts_multiple_evidence_and_displays_confirmed_ids(monkeypatch) -> None:
    writer = FakeWriter()
    captured = []

    class Attacher:
        def execute(self, issue_id, files, *, origin):
            captured.extend(files)
            attached = tuple(
                ConfirmedEvidence(
                    attachment_id=80 + index,
                    filename=item.filename,
                    content_type=item.content_type,
                    size=len(item.content),
                    content_url=f"http://redmine/attachments/{80 + index}",
                    origin=origin,
                )
                for index, item in enumerate(files, start=1)
            )
            return EvidenceAttachmentResult(len(files), attached, (), ())

    monkeypatch.setattr(
        main,
        "_services",
        lambda: (FakeReader(), writer, "http://redmine"),
    )
    monkeypatch.setattr(main, "AttachEvidenceUseCase", lambda *_args: Attacher())
    response = TestClient(main.app).post(
        "/demands",
        data={
            "project_id": "1",
            "requester_area": "TI",
            "title": "Demanda com evidências",
            "description": "Descrição válida",
            "requester": "Ana",
        },
        files=[
            ("evidence_files", ("contexto.pdf", b"%PDF-context", "application/pdf")),
            ("evidence_files", ("dados.csv", b"campo,valor", "text/csv")),
        ],
    )

    assert response.status_code == 200
    assert [item.filename for item in captured] == ["contexto.pdf", "dados.csv"]
    assert "ID 81" in response.text
    assert "ID 82" in response.text
    assert "Arquivos da demanda" in response.text
