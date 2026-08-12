from collections import Counter

from app.modules.governance.domain import (
    GateState,
    GovernanceGate,
    GovernanceSnapshot,
    Inconsistency,
    PendingItem,
    TraceabilityCoverage,
    TraceabilityRow,
)

STAGE_ROLES = {
    "Nova": ("Ana Souza", "Demandante", "Bruno Lima", "Triagem"),
    "Em Triagem": ("Bruno Lima", "Triagem", "Carla Mendes", "Análise Técnica"),
    "Em Análise": ("Carla Mendes", "Análise Técnica", "Daniel Rocha", "Priorização"),
    "Priorizada": ("Daniel Rocha", "Priorização", "Isabella Martins", "Planejamento"),
    "Planejada": ("Isabella Martins", "Planejamento", "Eduardo Alves", "Execução"),
    "Em Execução": ("Eduardo Alves", "Execução", "Fernanda Costa", "Validação"),
    "Em Validação Técnica": (
        "Fernanda Costa",
        "Validação Técnica",
        "Gabriela Santos",
        "Homologação",
    ),
    "Em Correção": ("Eduardo Alves", "Correção", "Fernanda Costa", "Validação"),
    "Em Homologação": ("Gabriela Santos", "Homologação", "Isabella Martins", "Implantação"),
    "Implantada": ("Isabella Martins", "Implantação", "Isabella Martins", "Encerramento"),
    "Encerrada": ("Isabella Martins", "Encerramento", "Não aplicável", "Ciclo concluído"),
}


class GovernanceService:
    """Calcula governança sem escrever no Redmine ou tomar decisões humanas."""

    def __init__(self, spec: dict[str, object]) -> None:
        self.spec = spec
        self.demands = {item["key"]: item for item in spec.get("demands", [])}
        self.profiles = spec.get("governance", {}).get("profiles", {})

    def snapshots(self) -> list[GovernanceSnapshot]:
        return [self.snapshot(key) for key in self.demands]

    def snapshot(self, key: str) -> GovernanceSnapshot:
        demand = self.demands[key]
        profile = self.profiles.get(key, {})
        stage = demand["status"]
        owner, role, next_owner, next_role = STAGE_ROLES.get(
            stage, ("Não definido", "Não definido", "Não definido", "Não definido")
        )
        pending = tuple(self._pending(key, demand, profile))
        traceability, coverage = self._traceability(key, profile)
        gates = tuple(self._gates(stage, profile, pending))
        next_action = gates[0].required_action if gates else "Revisar estado da demanda"
        return GovernanceSnapshot(
            key,
            demand["subject"],
            stage,
            owner,
            role,
            next_owner,
            next_role,
            next_action,
            pending,
            gates,
            tuple(traceability),
            coverage,
            int(profile.get("open_tasks", 0)),
            int(profile.get("completed_tasks", 0)),
            len(self.spec.get("engineering", {}).get("artifacts", []))
            if key == "DEM-SGLA-001"
            else 0,
            int(profile.get("evidences", 0)),
            dict(profile.get("observed_times", {})),
            tuple(self._timeline(key, stage, profile)),
        )

    def inconsistencies(self) -> list[Inconsistency]:
        result: list[Inconsistency] = []
        for snapshot in self.snapshots():
            profile = self.profiles.get(snapshot.demand_key, {})
            if snapshot.stage == "Encerrada" and snapshot.open_tasks:
                result.append(
                    Inconsistency(
                        "Tarefa aberta",
                        snapshot.demand_key,
                        "Crítica",
                        "Demanda encerrada possui tarefa aberta.",
                        "Concluir ou reabrir formalmente a demanda.",
                    )
                )
            if not profile.get("assignee", True):
                result.append(
                    Inconsistency(
                        "Responsável ausente",
                        snapshot.demand_key,
                        "Alta",
                        "Demanda sem responsável definido.",
                        "Atribuir responsável compatível com a etapa.",
                    )
                )
            if snapshot.stage == "Em Correção" and not profile.get("correction_task", False):
                result.append(
                    Inconsistency(
                        "Correção sem tarefa",
                        snapshot.demand_key,
                        "Alta",
                        "Demanda em correção sem tarefa correspondente.",
                        "Registrar e atribuir tarefa de correção.",
                    )
                )
            if profile.get("homologation_complete") and not profile.get(
                "homologation_checklist_complete"
            ):
                result.append(
                    Inconsistency(
                        "Homologação inconsistente",
                        snapshot.demand_key,
                        "Crítica",
                        "Homologação concluída com checklist incompleto.",
                        "Revisar o aceite humano e completar o checklist.",
                    )
                )
            if profile.get("requirement_without_task"):
                result.append(
                    Inconsistency(
                        "Requisito sem tarefa",
                        snapshot.demand_key,
                        "Média",
                        "Existe requisito sem tarefa relacionada.",
                        "Relacionar uma tarefa real ao requisito.",
                    )
                )
        return result

    def indicators(self) -> dict[str, object]:
        snapshots = self.snapshots()
        profiles = [self.profiles.get(item.demand_key, {}) for item in snapshots]
        checklist_total = len(profiles)
        checklist_complete = sum(bool(p.get("technical_checklist_complete")) for p in profiles)
        return {
            "by_stage": dict(Counter(item.stage for item in snapshots)),
            "by_priority": dict(
                Counter(self.demands[item.demand_key]["priority"] for item in snapshots)
            ),
            "by_owner": dict(Counter(item.current_owner for item in snapshots)),
            "blocked": sum(
                any(g.state == GateState.BLOCKED for g in item.gates) for item in snapshots
            ),
            "checklists_complete": TraceabilityCoverage(checklist_total, checklist_complete),
            "requirements_linked": self.snapshot("DEM-SGLA-001").coverage,
            "with_engineering": sum(item.engineering_artifacts > 0 for item in snapshots),
        }

    def _pending(self, key: str, demand: dict, profile: dict) -> list[PendingItem]:
        items = []
        if not profile.get("assignee", True):
            items.append(
                PendingItem(
                    "responsável",
                    "Alta",
                    "Responsável não definido.",
                    "Gestor do Projeto",
                    "Atribuir responsável.",
                )
            )
        if profile.get("open_tasks", 0):
            items.append(
                PendingItem(
                    "tarefa",
                    "Média",
                    f"{profile['open_tasks']} tarefa(s) aberta(s).",
                    demand.get("assignee", "Equipe"),
                    "Concluir ou replanejar tarefas.",
                )
            )
        if not profile.get("technical_checklist_complete", False) and demand["status"] in {
            "Em Validação Técnica",
            "Em Homologação",
            "Implantada",
            "Encerrada",
        }:
            items.append(
                PendingItem(
                    "checklist",
                    "Alta",
                    "Checklist técnico incompleto.",
                    "Fernanda Costa",
                    "Concluir validação técnica.",
                )
            )
        if profile.get("evidences", 0) == 0:
            items.append(
                PendingItem(
                    "evidência",
                    "Média",
                    "Evidência ausente.",
                    demand.get("assignee", "Equipe"),
                    "Registrar evidência de demonstração.",
                )
            )
        if profile.get("requirement_without_task"):
            items.append(
                PendingItem(
                    "rastreabilidade",
                    "Média",
                    "Requisito sem tarefa relacionada.",
                    "Analista Técnico",
                    "Relacionar requisito e tarefa.",
                )
            )
        return items

    def _gates(self, stage: str, profile: dict, pending: tuple[PendingItem, ...]):
        technical_ok = (
            bool(profile.get("technical_checklist_complete"))
            and not profile.get("open_tasks", 0)
            and profile.get("evidences", 0) > 0
        )
        homologation_ok = technical_ok and bool(profile.get("homologation_checklist_complete"))
        closing_ok = (
            homologation_ok
            and bool(profile.get("deployment_registered"))
            and not any(item.severity == "Crítica" for item in pending)
        )
        yield GovernanceGate(
            "Validação Técnica",
            GateState.RELEASED if technical_ok else GateState.BLOCKED,
            pending if not technical_ok else (),
            "Fernanda Costa",
            "Revisar e decidir sobre a validação técnica"
            if technical_ok
            else "Sanar pendências técnicas",
        )
        yield GovernanceGate(
            "Homologação",
            GateState.RELEASED
            if homologation_ok
            else (GateState.HUMAN_DECISION if technical_ok else GateState.PENDING),
            (),
            "Gabriela Santos",
            "Registrar decisão humana de homologação"
            if technical_ok
            else "Aguardar liberação técnica",
        )
        yield GovernanceGate(
            "Encerramento",
            GateState.RELEASED if closing_ok else GateState.PENDING,
            (),
            "Isabella Martins",
            "Confirmar encerramento" if closing_ok else "Concluir homologação e implantação",
        )

    def _traceability(self, key: str, profile: dict):
        if key != "DEM-SGLA-001":
            return [], TraceabilityCoverage(0, 0)
        artifacts = self.spec.get("engineering", {}).get("artifacts", [])
        requirements = [
            a for a in artifacts if a["kind"] in {"Requirement", "NonFunctionalRequirement"}
        ]
        rows = [TraceabilityRow("Demanda", "possui", a["id"], "OK") for a in artifacts]
        linked = 0
        for artifact in requirements:
            task = artifact.get("task")
            if task:
                linked += 1
            rows.append(
                TraceabilityRow(
                    artifact["id"],
                    "implementado/validado por",
                    task or "Sem tarefa",
                    "OK" if task else "Pendente",
                )
            )
        rows.extend(
            (
                TraceabilityRow(
                    "Demanda",
                    "validada por",
                    "Checklist VT",
                    "Completo" if profile.get("technical_checklist_complete") else "Pendente",
                ),
                TraceabilityRow(
                    "Demanda",
                    "homologada por",
                    "Checklist H",
                    "Completo" if profile.get("homologation_checklist_complete") else "Pendente",
                ),
            )
        )
        return rows, TraceabilityCoverage(len(requirements), linked)

    def _timeline(self, key: str, stage: str, profile: dict) -> list[str]:
        if key != "DEM-SGLA-001":
            return [f"Workflow Redmine: etapa observada — {stage}"]
        return [
            "Workflow Redmine: Nova → Triagem → Análise → Planejamento",
            f"Tarefas: {profile.get('completed_tasks', 0)} concluídas",
            "Engenharia: pacote DEM-SGLA-001 e artefatos vinculados",
            "Validação: checklist técnico e evidências registrados",
            "Correção: persistência do filtro por unidade resolvida",
            "Homologação: aceite humano demonstrativo registrado",
            "Implantação e encerramento registrados no workflow",
        ]
