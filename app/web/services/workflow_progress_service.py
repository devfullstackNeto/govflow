"""Transforma status e journals do Redmine em acompanhamento institucional."""

from dataclasses import dataclass

from app.modules.redmine.application.pds_status import canonical_status

MAIN_FLOW = (
    "Nova",
    "Em Triagem",
    "Em Análise",
    "Priorizada",
    "Planejada",
    "Em Execução",
    "Em Validação Técnica",
    "Em Homologação",
    "Pronta para Implantação",
    "Implantada",
    "Em Recebimento",
    "Encerrada",
)
EXCEPTIONAL_STATUSES = {
    "Em Complementação",
    "Em Correção",
    "Bloqueada",
    "Suspensa",
    "Rejeitada",
    "Cancelada",
    "Duplicada",
}
TRANSVERSE_STATUSES = {
    "Em Complementação",
    "Em Correção",
    "Bloqueada",
    "Suspensa",
}
TRANSVERSE_FALLBACKS = {
    "Em Complementação": "Em Triagem",
    "Em Correção": "Em Execução",
    "Bloqueada": "Em Execução",
    "Suspensa": "Em Análise",
}

NEXT_ACTION = {
    "Nova": "Realizar triagem",
    "Em Triagem": "Concluir triagem e iniciar análise",
    "Em Análise": "Concluir análise e enviar para priorização",
    "Em Complementação": "Responder à solicitação de complementação",
    "Priorizada": "Autorizar planejamento",
    "Planejada": "Iniciar execução",
    "Em Execução": "Concluir execução e enviar para validação técnica",
    "Em Validação Técnica": "Executar validação técnica",
    "Em Homologação": "Executar homologação funcional",
    "Pronta para Implantação": "Confirmar implantação",
    "Implantada": "Enviar para recebimento",
    "Em Recebimento": "Registrar recebimento",
    "Encerrada": "Ciclo concluído; consultar histórico e evidências",
    "Em Correção": "Tratar correções e devolver para validação",
    "Bloqueada": "Registrar resolução do impedimento e retomar execução",
    "Suspensa": "Registrar decisão e retomar demanda na etapa de origem",
    "Rejeitada": "Consultar justificativa e histórico",
    "Cancelada": "Consultar justificativa e histórico",
}

STAGE_EXPERIENCE = {
    "Nova": ("Registro", "Formalizar a necessidade", "Demandante", "G1"),
    "Em Triagem": ("Triagem", "Verificar completude e encaminhamento", "Analista CSTI", "G1"),
    "Em Análise": ("Análise", "Qualificar escopo e impacto", "Analista CSTI", "G2"),
    "Em Complementação": (
        "Complementação",
        "Responder às pendências registradas",
        "Demandante",
        "G1",
    ),
    "Priorizada": (
        "Priorização",
        "Confirmar valor e ordem de atendimento",
        "Gestor do Negócio",
        "G2",
    ),
    "Planejada": ("Planejamento", "Preparar a execução", "Analista CSTI", "G3"),
    "Em Execução": ("Execução", "Construir e registrar evidências", "Executor / Fábrica", "G4"),
    "Em Validação Técnica": (
        "Validação",
        "Verificar critérios e evidências técnicas",
        "Validador Técnico",
        "G5",
    ),
    "Em Homologação": (
        "Homologação",
        "Confirmar o resultado esperado",
        "Homologador",
        "G6",
    ),
    "Pronta para Implantação": (
        "Implantação",
        "Autorizar e preparar a implantação",
        "Homologador",
        "G6",
    ),
    "Implantada": ("Produção", "Acompanhar a solução implantada", "Fiscal", "G7"),
    "Em Recebimento": ("Recebimento", "Conferir entrega e medição", "Fiscal", "G8"),
    "Encerrada": ("Encerramento", "Consolidar aceite e histórico", "Governança", "G8"),
    "Em Correção": (
        "Correção",
        "Resolver não conformidades e comprovar a correção",
        "Executor / Fábrica",
        "G4",
    ),
    "Bloqueada": (
        "Bloqueada",
        "Resolver o impedimento antes da retomada",
        "Executor / Fábrica",
        "—",
    ),
    "Suspensa": (
        "Suspensa",
        "Aguardar decisão institucional",
        "Governança",
        "—",
    ),
}

EXPECTED_OWNER = {
    "Nova": "Analista CSTI",
    "Em Triagem": "Analista CSTI",
    "Em Análise": "Analista CSTI",
    "Em Complementação": "Demandante",
    "Priorizada": "Gestor do Negócio / Analista CSTI",
    "Planejada": "Executor / Fábrica",
    "Em Execução": "Executor / Fábrica",
    "Em Validação Técnica": "Validador Técnico",
    "Em Homologação": "Homologador",
    "Pronta para Implantação": "Homologador",
    "Implantada": "Fiscal",
    "Em Recebimento": "Fiscal",
    "Encerrada": "Governança",
    "Em Correção": "Executor / Fábrica",
    "Bloqueada": "Executor / Fábrica",
    "Suspensa": "Governança / CPQSI, Analista CSTI ou Gestor do Negócio",
    "Rejeitada": "Governança",
    "Cancelada": "Governança",
}


@dataclass(frozen=True)
class WorkflowStep:
    name: str
    label: str
    state: str
    purpose: str
    owner: str
    gate: str


@dataclass(frozen=True)
class WorkflowEvent:
    old_status: str
    new_status: str
    created_at: str
    user: str


@dataclass(frozen=True)
class WorkflowProgress:
    current_status: str
    current_stage: str
    current_macro_status: str
    operational_state: str | None
    operational_since: str | None
    next_action: str
    expected_owner: str
    steps: list[WorkflowStep]
    events: list[WorkflowEvent]
    recognized: bool


class WorkflowProgressService:
    """Serviço puro, sem FastAPI ou acesso direto ao Redmine."""

    def build(self, issue: object, statuses: list[object]) -> WorkflowProgress:
        current_status = self._name(self._value(issue, "status"))
        canonical = canonical_status(current_status)
        names_by_id = {
            str(self._value(status, "id")): self._value(status, "name") for status in statuses
        }
        events = self._events(self._value(issue, "journals") or [], names_by_id)
        flow_status = self.macro_status(current_status, events)
        current_index = MAIN_FLOW.index(flow_status) if flow_status in MAIN_FLOW else None
        steps = [
            WorkflowStep(
                name=name,
                label=STAGE_EXPERIENCE[name][0],
                state="completed"
                if current_index is not None and index < current_index
                else "current"
                if index == current_index
                else "future",
                purpose=STAGE_EXPERIENCE[name][1],
                owner=STAGE_EXPERIENCE[name][2],
                gate=STAGE_EXPERIENCE[name][3],
            )
            for index, name in enumerate(MAIN_FLOW)
        ]
        return WorkflowProgress(
            current_status=current_status,
            current_stage=STAGE_EXPERIENCE.get(
                flow_status,
                (current_status, "Consultar o histórico", "Governança", "—"),
            )[0],
            current_macro_status=flow_status,
            operational_state=(
                current_status if current_status in TRANSVERSE_STATUSES else None
            ),
            operational_since=self._operational_since(current_status, events),
            next_action=NEXT_ACTION.get(canonical, "Consultar o status no Redmine"),
            expected_owner=EXPECTED_OWNER.get(canonical, "Responsável não definido"),
            steps=steps,
            events=events,
            recognized=canonical in MAIN_FLOW or canonical in EXCEPTIONAL_STATUSES,
        )

    @staticmethod
    def macro_status(current_status: str, events: list[WorkflowEvent]) -> str:
        """Resolve a macroetapa sem transformar estados transversais em etapas."""

        current_status = canonical_status(current_status)
        if current_status in MAIN_FLOW:
            return current_status
        if current_status not in TRANSVERSE_STATUSES:
            return current_status
        cursor = current_status
        for event in reversed(events):
            if canonical_status(event.new_status) != cursor:
                continue
            cursor = canonical_status(event.old_status)
            if cursor in MAIN_FLOW:
                return cursor
        return TRANSVERSE_FALLBACKS[current_status]

    @staticmethod
    def macro_stage_label(status: str) -> str:
        macro_status = WorkflowProgressService.macro_status(status, [])
        return STAGE_EXPERIENCE.get(
            macro_status,
            (macro_status, "Consultar o histórico", "Governança", "—"),
        )[0]

    @staticmethod
    def _operational_since(
        current_status: str,
        events: list[WorkflowEvent],
    ) -> str | None:
        if current_status not in TRANSVERSE_STATUSES:
            return None
        return next(
            (
                event.created_at
                for event in reversed(events)
                if event.new_status == current_status
            ),
            None,
        )

    def _events(
        self,
        journals: list[object],
        names_by_id: dict[str, object | None],
    ) -> list[WorkflowEvent]:
        events: list[WorkflowEvent] = []
        for journal in journals:
            for detail in self._value(journal, "details") or []:
                is_status_change = (
                    self._value(detail, "property") == "attr"
                    and self._value(detail, "name") == "status_id"
                )
                if not is_status_change:
                    continue
                old_status = self._status_name(self._value(detail, "old_value"), names_by_id)
                new_status = self._status_name(self._value(detail, "new_value"), names_by_id)
                events.append(
                    WorkflowEvent(
                        old_status=old_status,
                        new_status=new_status,
                        created_at=str(self._value(journal, "created_on") or "Indisponível"),
                        user=self._name(self._value(journal, "user")),
                    )
                )
        return events

    @staticmethod
    def _status_name(value: object | None, names_by_id: dict[str, object | None]) -> str:
        return str(names_by_id.get(str(value)) or "Status não informado")

    @staticmethod
    def _value(item: object, name: str) -> object | None:
        return item.get(name) if isinstance(item, dict) else getattr(item, name, None)

    def _name(self, item: object | None) -> str:
        return str(self._value(item, "name") or "Não informado")
