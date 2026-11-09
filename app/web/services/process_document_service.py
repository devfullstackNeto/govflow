"""Documentos institucionais gerados sempre a partir da issue Redmine vigente."""

from __future__ import annotations

import re
from dataclasses import dataclass
from html import escape
from io import BytesIO
from typing import ClassVar

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


@dataclass(frozen=True)
class DocumentDefinition:
    key: str
    title: str
    slug: str
    stage: str
    minimum_status: int
    journal_marker: str | None


@dataclass(frozen=True)
class ProcessDocumentView:
    definition: DocumentDefinition
    status: str
    version: int | None
    filename: str | None
    attachment_id: int | None
    content_url: str | None
    created_at: str | None
    author: str | None
    current: bool
    previous_versions: tuple[DocumentVersionView, ...]


@dataclass(frozen=True)
class DocumentVersionView:
    version: int
    filename: str
    attachment_id: int
    content_url: str | None
    created_at: str | None
    author: str | None
    status: str


@dataclass(frozen=True)
class DocumentSection:
    title: str
    rows: tuple[tuple[str, str], ...]


@dataclass(frozen=True)
class ProcessDocumentData:
    issue_id: int
    title: str
    project: str
    status: str
    generated_by: str
    sections: tuple[DocumentSection, ...]


class ProcessDocumentService:
    """Cataloga, versiona e renderiza documentos sem banco próprio."""

    DEFINITIONS: ClassVar[tuple[DocumentDefinition, ...]] = (
        DocumentDefinition(
            "registration-fiche",
            "Ficha de Registro da Demanda",
            "Ficha-Registro",
            "Registro",
            0,
            None,
        ),
        DocumentDefinition(
            "triage-record",
            "Registro de Triagem da Demanda",
            "Registro-Triagem",
            "Triagem",
            2,
            "Formulário de Triagem",
        ),
        DocumentDefinition(
            "analysis-report",
            "Relatório de Análise e Refinamento",
            "Relatorio-Analise",
            "Análise",
            3,
            "Análise e Refinamento",
        ),
        DocumentDefinition(
            "prioritization-opinion",
            "Parecer de Priorização",
            "Parecer-Priorizacao",
            "Priorização",
            4,
            "Priorização Institucional",
        ),
        DocumentDefinition(
            "service-plan",
            "Plano de Atendimento da Demanda",
            "Plano-Atendimento",
            "Planejamento",
            5,
            "Planejamento da Execução",
        ),
        DocumentDefinition(
            "technical-delivery",
            "Registro de Entrega Técnica",
            "Entrega-Tecnica",
            "Execução",
            6,
            "Conclusão da Execução",
        ),
        DocumentDefinition(
            "technical-validation-opinion",
            "Parecer de Validação Técnica",
            "Parecer-Validacao-Tecnica",
            "Validação",
            7,
            "Validação Técnica",
        ),
        DocumentDefinition(
            "homologation-term",
            "Termo de Homologação da Demanda",
            "Termo-Homologacao",
            "Homologação",
            8,
            "Homologação",
        ),
        DocumentDefinition(
            "deployment-record",
            "Registro de Implantação e Monitoramento",
            "Registro-Implantacao",
            "Implantação",
            9,
            "Registro de Implantação",
        ),
        DocumentDefinition(
            "receipt-opinion",
            "Parecer de Recebimento",
            "Parecer-Recebimento",
            "Recebimento",
            10,
            "Preparação do Recebimento",
        ),
        DocumentDefinition(
            "closure-term",
            "Termo de Encerramento",
            "Termo-Encerramento",
            "Encerramento",
            11,
            "Encerramento Institucional",
        ),
    )
    STATUS_ORDER: ClassVar[dict[str, int]] = {
        "Nova": 0,
        "Em Triagem": 1,
        "Em Análise": 2,
        "Priorizada": 3,
        "Planejada": 4,
        "Em Execução": 5,
        "Em Validação Técnica": 6,
        "Em Homologação": 7,
        "Pronta para Implantação": 8,
        "Implantada": 9,
        "Em Recebimento": 10,
        "Encerrada": 11,
    }
    _SENSITIVE = ("senha", "password", "secret", "token", "api key", "login/senha")
    REQUIRED_ACTION: ClassVar[dict[str, str]] = {
        "registration-fiche": "create_demand",
        "triage-record": "analyze",
        "analysis-report": "prioritize",
        "prioritization-opinion": "plan",
        "service-plan": "start_execution",
        "technical-delivery": "send_to_validation",
        "technical-validation-opinion": "technical_validate",
        "homologation-term": "homologate",
        "deployment-record": "deploy",
        "receipt-opinion": "send_to_receipt",
        "closure-term": "record_receipt",
    }

    def catalog(self, issue: object, *, legacy: bool = False) -> tuple[ProcessDocumentView, ...]:
        if legacy:
            return ()
        issue_id = int(self._value(issue, "id") or 0)
        current_status = self._name(self._value(issue, "status"))
        current_index = self.STATUS_ORDER.get(current_status, 0)
        attachments = self._value(issue, "attachments") or []
        result = []
        for definition in self.DEFINITIONS:
            if definition.minimum_status > current_index + 1:
                continue
            versions = self._versions(issue_id, definition, attachments)
            latest = versions[-1] if versions else None
            previous_versions = tuple(
                DocumentVersionView(
                    version=version,
                    filename=str(self._value(attachment, "filename") or ""),
                    attachment_id=int(self._value(attachment, "id") or 0),
                    content_url=(
                        str(self._value(attachment, "content_url"))
                        if self._value(attachment, "content_url")
                        else None
                    ),
                    created_at=(
                        str(self._value(attachment, "created_on"))
                        if self._value(attachment, "created_on")
                        else None
                    ),
                    author=self._name(self._value(attachment, "author")),
                    status="SUBSTITUÍDA",
                )
                for version, attachment in versions[:-1]
            )
            eligible = definition.minimum_status <= current_index
            result.append(
                ProcessDocumentView(
                    definition=definition,
                    status="VIGENTE" if latest else "PENDENTE",
                    version=latest[0] if latest else None,
                    filename=str(self._value(latest[1], "filename")) if latest else None,
                    attachment_id=int(self._value(latest[1], "id") or 0) if latest else None,
                    content_url=(
                        str(self._value(latest[1], "content_url"))
                        if latest and self._value(latest[1], "content_url")
                        else None
                    ),
                    created_at=(
                        str(self._value(latest[1], "created_on"))
                        if latest and self._value(latest[1], "created_on")
                        else None
                    ),
                    author=(self._name(self._value(latest[1], "author")) if latest else None),
                    current=eligible,
                    previous_versions=previous_versions,
                )
            )
        return tuple(result)

    def definition(self, key: str) -> DocumentDefinition:
        match = next((item for item in self.DEFINITIONS if item.key == key), None)
        if match is None:
            raise KeyError("Documento institucional desconhecido.")
        return match

    def required_action(self, key: str) -> str:
        self.definition(key)
        return self.REQUIRED_ACTION[key]

    def next_filename(self, issue: object, key: str) -> str:
        definition = self.definition(key)
        issue_id = int(self._value(issue, "id") or 0)
        versions = self._versions(issue_id, definition, self._value(issue, "attachments") or [])
        version = versions[-1][0] + 1 if versions else 1
        return f"DEMANDA-{issue_id}_{definition.slug}_v{version}.pdf"

    def data(self, issue: object, key: str, actor: str) -> ProcessDocumentData:
        definition = self.definition(key)
        fields = self._safe_custom_fields(self._value(issue, "custom_fields") or [])
        journals = self._related_journals(issue, definition)
        identity = (
            ("Número", str(self._value(issue, "id") or "Não informado")),
            ("Projeto", self._name(self._value(issue, "project"))),
            ("Título", str(self._value(issue, "subject") or "Não informado")),
            ("Status", self._name(self._value(issue, "status"))),
            ("Tracker", self._name(self._value(issue, "tracker"))),
            ("Prioridade", self._name(self._value(issue, "priority"))),
            ("Solicitante/autor", self._name(self._value(issue, "author"))),
            ("Responsável atual", self._name(self._value(issue, "assigned_to"))),
            ("Data de registro", str(self._value(issue, "created_on") or "Não informada")),
        )
        sections = [DocumentSection("Identificação", identity)]
        description = str(self._value(issue, "description") or "Não informada")
        sections.append(DocumentSection("Contexto da demanda", (("Descrição", description),)))
        if fields:
            sections.append(DocumentSection("Dados institucionais", tuple(fields)))
        if journals:
            sections.append(DocumentSection("Decisões e evidências", tuple(journals)))
        return ProcessDocumentData(
            issue_id=int(self._value(issue, "id") or 0),
            title=definition.title,
            project=self._name(self._value(issue, "project")),
            status=self._name(self._value(issue, "status")),
            generated_by=actor,
            sections=tuple(sections),
        )

    def render_pdf(self, data: ProcessDocumentData) -> bytes:
        stream = BytesIO()
        document = SimpleDocTemplate(
            stream,
            pagesize=A4,
            rightMargin=18 * mm,
            leftMargin=18 * mm,
            topMargin=18 * mm,
            bottomMargin=18 * mm,
            title=data.title,
            author="GovFlow",
        )
        styles = getSampleStyleSheet()
        styles.add(
            ParagraphStyle(
                "GovFlowTitle",
                parent=styles["Title"],
                textColor=colors.HexColor("#17324D"),
                alignment=TA_CENTER,
                spaceAfter=10,
            )
        )
        story = [
            Paragraph("GOVFLOW - PDS 2.0", styles["Heading2"]),
            Paragraph(escape(data.title), styles["GovFlowTitle"]),
            Paragraph(
                f"Demanda #{data.issue_id} | {escape(data.project)} | {escape(data.status)}",
                styles["Normal"],
            ),
            Spacer(1, 8 * mm),
        ]
        for index, section in enumerate(data.sections):
            if index and len(story) > 28:
                story.append(PageBreak())
            story.append(Paragraph(escape(section.title), styles["Heading2"]))
            rows = [
                [
                    Paragraph(f"<b>{escape(label)}</b>", styles["BodyText"]),
                    Paragraph(escape(value).replace("\n", "<br/>"), styles["BodyText"]),
                ]
                for label, value in section.rows
            ]
            table = Table(rows, colWidths=[48 * mm, 108 * mm], repeatRows=0)
            table.setStyle(
                TableStyle(
                    [
                        ("VALIGN", (0, 0), (-1, -1), "TOP"),
                        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CCD6E0")),
                        ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#F1F5F8")),
                        ("LEFTPADDING", (0, 0), (-1, -1), 6),
                        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                        ("TOPPADDING", (0, 0), (-1, -1), 5),
                        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                    ]
                )
            )
            story.extend([table, Spacer(1, 5 * mm)])
        story.append(
            Paragraph(
                "Gerado por GovFlow para conferência institucional. "
                f"Responsável: {escape(data.generated_by)}.",
                styles["Italic"],
            )
        )
        document.build(story, onFirstPage=self._footer, onLaterPages=self._footer)
        return stream.getvalue()

    def _safe_custom_fields(self, fields: list[object]) -> list[tuple[str, str]]:
        values = []
        for field in fields:
            name = str(self._value(field, "name") or "")
            value = self._display(self._value(field, "value"))
            if not name or not value or any(token in name.casefold() for token in self._SENSITIVE):
                continue
            values.append((name, value))
        return values

    def _related_journals(
        self, issue: object, definition: DocumentDefinition
    ) -> list[tuple[str, str]]:
        marker = definition.journal_marker
        if not marker:
            return []
        rows = []
        for journal in self._value(issue, "journals") or []:
            notes = str(self._value(journal, "notes") or "")
            if marker.casefold() not in notes.casefold():
                continue
            created_on = self._value(journal, "created_on") or "Data não informada"
            author = self._name(self._value(journal, "user"))
            label = f"{created_on} - {author}"
            rows.append((label, self._plain_text(notes)))
        return rows

    def _versions(
        self, issue_id: int, definition: DocumentDefinition, attachments: list[object]
    ) -> list[tuple[int, object]]:
        pattern = re.compile(
            rf"^DEMANDA-{issue_id}_{re.escape(definition.slug)}_v(\d+)\.pdf$",
            re.IGNORECASE,
        )
        versions = []
        for attachment in attachments:
            match = pattern.match(str(self._value(attachment, "filename") or ""))
            if match:
                versions.append((int(match.group(1)), attachment))
        return sorted(versions, key=lambda item: item[0])

    @staticmethod
    def _footer(canvas, document) -> None:
        canvas.saveState()
        canvas.setFont("Helvetica", 8)
        canvas.setFillColor(colors.HexColor("#52677B"))
        canvas.drawString(18 * mm, 10 * mm, "GovFlow - documento gerado a partir do Redmine")
        canvas.drawRightString(192 * mm, 10 * mm, f"Página {document.page}")
        canvas.restoreState()

    @staticmethod
    def _value(item: object, name: str) -> object | None:
        return item.get(name) if isinstance(item, dict) else getattr(item, name, None)

    def _name(self, item: object | None) -> str:
        return str(self._value(item, "name") or "Não informado")

    @staticmethod
    def _display(value: object | None) -> str:
        if value in (None, "", [], {}):
            return ""
        if isinstance(value, list):
            return ", ".join(str(item) for item in value if item not in (None, ""))
        return str(value)

    @staticmethod
    def _plain_text(value: str) -> str:
        lines = []
        for line in value.splitlines():
            clean = re.sub(r"^#{1,6}\s*", "", line.strip())
            clean = clean.replace("**", "").replace("__", "")
            if clean:
                lines.append(clean)
        return "\n".join(lines)
