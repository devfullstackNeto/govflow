"""Projeção consultiva do PDS a partir da issue oficial do Redmine."""

from __future__ import annotations

import re
from dataclasses import dataclass

from app.modules.redmine.application.gate_service import GateService, GateState
from app.web.services.acceptance_criteria_service import AcceptanceCriteriaService
from app.web.services.process_document_service import ProcessDocumentService
from app.web.services.workflow_progress_service import WorkflowProgress

STAGES = (
    ("Registro", "Registro", ("Nova",), ()),
    ("Triagem", "Triagem", ("Em Triagem",), ("Formulário de Triagem",)),
    ("Análise", "Análise", ("Em Análise",), ("Análise e Refinamento",)),
    ("Priorização", "Priorização", ("Priorizada",), ("Priorização Institucional",)),
    ("Planejamento", "Planejamento", ("Planejada",), ("Planejamento da Execução",)),
    ("Execução", "Execução", ("Em Execução",), ("Conclusão da Execução",)),
    ("Validação", "Validação Técnica", ("Em Validação Técnica",), ("Validação Técnica",)),
    ("Homologação", "Homologação", ("Em Homologação",), ("Homologação",)),
    (
        "Implantação",
        "Implantação",
        ("Pronta para Implantação",),
        ("Registro de Implantação",),
    ),
    (
        "Produção / Monitoramento",
        "Produção / Monitoramento",
        ("Implantada", "Em Produção / Monitoramento"),
        (),
    ),
    ("Recebimento", "Recebimento", ("Em Recebimento",), ("Preparação do Recebimento",)),
    ("Encerramento", "Encerramento", ("Encerrada",), ("Encerramento Institucional",)),
)


def _get(value: object, key: str, default: object = None) -> object:
    return value.get(key, default) if isinstance(value, dict) else getattr(value, key, default)


def _name(value: object) -> str | None:
    name = _get(value, "name")
    return str(name) if name else None


def _fields(notes: str) -> dict[str, str]:
    return {
        label.strip().casefold(): value.strip()
        for label, value in re.findall(
            r"\*\*([^*\n:]+):\*\*\s*(.*?)(?=\n\*\*|\Z)", notes, re.DOTALL
        )
        if value.strip()
    }


@dataclass(frozen=True)
class TraceabilityView:
    issue_id: int
    subject: str
    status: str
    stages: tuple[dict, ...]
    criteria: tuple[dict, ...]
    gates: tuple[dict, ...]
    relations: tuple[dict, ...]
    version: str | None
    parent_id: int | None
    unassigned_evidence: tuple[object, ...]
    inconsistencies: tuple[str, ...]
    ea_links: tuple[dict, ...] = ()  # Ponto de extensão; nenhum provedor EA é consultado.


class DemandTraceabilityService:
    """Não persiste nem infere vínculos entre artefatos sem referência explícita."""

    def build(self, issue: object, workflow: WorkflowProgress) -> TraceabilityView:
        issue_id = int(_get(issue, "id") or 0)
        documents = ProcessDocumentService().catalog(issue)
        attachments = list(_get(issue, "attachments") or [])
        document_ids = {
            attachment_id
            for doc in documents
            for attachment_id in (
                [doc.attachment_id] + [version.attachment_id for version in doc.previous_versions]
            )
            if attachment_id
        }
        journals = list(_get(issue, "journals") or [])
        priority_decisions = self._priority_decisions(journals)
        stage_rows = []
        for key, title, statuses, markers in STAGES:
            events = [event for event in workflow.events if event.new_status in statuses]
            journal_rows = []
            for journal in journals:
                notes = str(_get(journal, "notes") or "")
                if any(
                    re.search(rf"(?im)^\s*##\s*{re.escape(marker)}\b", notes) for marker in markers
                ):
                    fields = _fields(notes)
                    journal_rows.append(
                        {
                            "date": _get(journal, "created_on"),
                            "actor": _name(_get(journal, "user")),
                            "decision": next(
                                (
                                    v
                                    for k, v in fields.items()
                                    if k
                                    in {
                                        "decisão",
                                        "resultado",
                                        "parecer de recebimento",
                                        "aceite da entrega",
                                    }
                                ),
                                None,
                            ),
                            "version": next(
                                (
                                    v
                                    for k, v in fields.items()
                                    if "versão" in k or "release" in k or "build" in k
                                ),
                                None,
                            ),
                            "references": tuple(
                                (k, v)
                                for k, v in fields.items()
                                if "evidên" in k or "critério" in k
                            ),
                        }
                    )
            stage_docs = tuple(
                doc for doc in documents if doc.definition.stage == key and doc.attachment_id
            )
            stage_evidence = tuple(
                item
                for item in attachments
                if _get(item, "id") not in document_ids
                and self._origin_stage(str(_get(item, "description") or "")) == key
            )
            stage_rows.append(
                {
                    "key": key,
                    "title": title,
                    "events": tuple(events),
                    "journals": tuple(journal_rows),
                    "priority_decisions": priority_decisions if key == "Priorização" else (),
                    "documents": stage_docs,
                    "evidence": stage_evidence,
                    "current": any(
                        step.name in statuses and step.state == "current" for step in workflow.steps
                    ),
                    "completed": any(
                        step.name in statuses and step.state == "completed"
                        for step in workflow.steps
                    ),
                    "responsible": _name(_get(issue, "assigned_to"))
                    if any(
                        step.name in statuses and step.state == "current" for step in workflow.steps
                    )
                    else None,
                }
            )

        fields = {
            str(_get(field, "name") or "").casefold(): str(_get(field, "value") or "")
            for field in _get(issue, "custom_fields") or []
        }
        description = str(_get(issue, "description") or "")
        raw_criteria = fields.get("critérios de aceite") or self._description_field(
            description, "Critérios de Aceite"
        )
        criteria = []
        for criterion in AcceptanceCriteriaService().parse(raw_criteria):
            # Só associa registros que citam o texto do critério explicitamente.
            mentions = []
            for stage in stage_rows:
                for row in stage["journals"]:
                    if any(
                        criterion.description.casefold() in value.casefold()
                        for _, value in row["references"]
                    ):
                        mentions.append({"stage": stage["title"], **row})
            evidence = tuple(
                item
                for item in attachments
                if _get(item, "id") not in document_ids
                and criterion.description.casefold()
                in str(_get(item, "description") or "").casefold()
            )
            decisions = [mention for mention in mentions if mention["decision"]]
            criteria.append(
                {
                    "criterion": criterion,
                    "mentions": tuple(mentions),
                    "evidence": evidence,
                    "situation": "Decisão individual registrada"
                    if decisions
                    else "Referenciado"
                    if mentions
                    else "Sem comprovação individual",
                    "validation_stage": decisions[-1]["stage"] if decisions else None,
                    "final_decision": decisions[-1]["decision"] if decisions else None,
                }
            )

        gate_service = GateService()
        gates = []
        for index in range(1, 9):
            evaluation = gate_service.evaluate(f"G{index}", issue)
            evidence_stages = {
                1: ("Registro", "Triagem"),
                2: ("Análise", "Priorização"),
                3: ("Planejamento",),
                4: ("Execução",),
                5: ("Validação",),
                6: ("Homologação", "Implantação"),
                7: ("Implantação",),
                8: ("Recebimento", "Encerramento"),
            }[index]
            gates.append(
                {
                    "code": evaluation.gate,
                    "name": evaluation.name,
                    "state": "Atendido"
                    if evaluation.passed
                    else "Bloqueado"
                    if any(r.state == GateState.FAIL for r in evaluation.requirements)
                    else "Indeterminado",
                    "requirements": evaluation.requirements,
                    "evidence": tuple(
                        item
                        for stage in stage_rows
                        if stage["key"] in evidence_stages
                        for item in stage["evidence"]
                    ),
                    # A avaliação é atual; o serviço não registra data histórica.
                    "date": None,
                }
            )

        relations = []
        for relation in _get(issue, "relations") or []:
            first, second = _get(relation, "issue_id"), _get(relation, "issue_to_id")
            related = second if str(first) == str(issue_id) else first
            if related:
                relations.append(
                    {"id": related, "type": _get(relation, "relation_type") or "relacionada"}
                )

        inconsistencies = []
        for doc in documents:
            if (
                doc.current
                and doc.status == "PENDENTE"
                and any(
                    stage["key"] == doc.definition.stage and stage["completed"]
                    for stage in stage_rows
                )
            ):
                inconsistencies.append(f"Documento esperado ausente: {doc.definition.title}.")
        for stage in stage_rows:
            if (
                stage["completed"]
                and stage["events"]
                and all(event.user == "Não informado" for event in stage["events"])
                and not any(row["actor"] for row in stage["journals"])
            ):
                inconsistencies.append(
                    f"Etapa concluída sem autoria identificada: {stage['title']}."
                )
        evidence_conditions = {
            "G4": ("implementation_evidence", "Execução"),
            "G5": ("technical_evidence", "Validação"),
            "G6": ("deployment_evidence", "Homologação"),
            "G7": ("receipt_evidence", "Implantação"),
            "G8": ("closing_evidence", "Recebimento"),
        }
        for gate in gates:
            condition = evidence_conditions.get(gate["code"])
            if condition and any(
                stage["key"] == condition[1] and stage["completed"] for stage in stage_rows
            ) and any(
                requirement.name == condition[0] and requirement.state == GateState.FAIL
                for requirement in gate["requirements"]
            ):
                inconsistencies.append(
                    f"{gate['code']} sem evidência exigida pelo GateService."
                )
        if (
            any(stage["key"] == "Homologação" and stage["completed"] for stage in stage_rows)
            and not criteria
        ):
            inconsistencies.append("Homologação concluída sem critérios de aceite registrados.")
        for row in criteria:
            if (
                row["criterion"].required
                and any(
                    mention["decision"]
                    and not any("evidên" in label for label, _ in mention["references"])
                    for mention in row["mentions"]
                )
                and not row["evidence"]
            ):
                inconsistencies.append(
                    "Critério obrigatório com decisão individual sem evidência vinculada: "
                    f"{row['criterion'].description}."
                )
        parent = _get(issue, "parent")
        unassigned = tuple(
            item
            for item in attachments
            if _get(item, "id") not in document_ids
            and not self._origin_stage(str(_get(item, "description") or ""))
        )
        return TraceabilityView(
            issue_id,
            str(_get(issue, "subject") or ""),
            _name(_get(issue, "status")) or "",
            tuple(stage_rows),
            tuple(criteria),
            tuple(gates),
            tuple(relations),
            _name(_get(issue, "fixed_version")),
            int(_get(parent, "id")) if _get(parent, "id") else None,
            unassigned,
            tuple(inconsistencies),
        )

    @staticmethod
    def _priority_decisions(journals: list[object]) -> tuple[dict, ...]:
        """Projeta apenas os campos da decisão, preservando o journal na etapa original."""

        labels = (
            ("indicador wsjf adaptado", "Indicador WSJF adaptado"),
            ("faixa indicativa", "Faixa indicativa"),
            ("recomendação da análise", "Recomendação da análise"),
            ("justificativa da recomendação", "Justificativa da recomendação"),
            ("prioridade final", "Prioridade final"),
            ("justificativa da decisão de prioridade", "Justificativa da decisão de prioridade"),
            ("responsável pela decisão de prioridade", "Responsável pela decisão de prioridade"),
        )
        rows = []
        for journal in journals:
            notes = str(_get(journal, "notes") or "")
            if not re.search(
                r"(?im)^\s*##\s*(?:Análise e Refinamento|Priorização Institucional)\b", notes
            ):
                continue
            fields = _fields(notes)
            values = tuple((title, fields[key]) for key, title in labels if key in fields)
            if values and any(
                label in fields for label in ("prioridade final", "recomendação da análise")
            ):
                rows.append(
                    {
                        "date": _get(journal, "created_on"),
                        "actor": _name(_get(journal, "user")),
                        "values": values,
                    }
                )
        return tuple(rows)

    @staticmethod
    def _description_field(description: str, label: str) -> str:
        match = re.search(rf"(?im)^\s*{re.escape(label)}:\s*(.+)$", description)
        return match.group(1).strip() if match else ""

    @staticmethod
    def _origin_stage(description: str) -> str | None:
        match = re.match(r"GovFlow Evidence \| origin=(.+)", description)
        if not match:
            return None
        origin = match.group(1).split(";", 1)[0].strip().casefold()
        if origin.startswith("etapa "):
            origin = origin.removeprefix("etapa ")
        for key, _, statuses, markers in STAGES:
            if origin in {key.casefold(), *(status.casefold() for status in statuses)}:
                return key
            if key.casefold() in origin or any(marker.casefold() in origin for marker in markers):
                return key
        return None
