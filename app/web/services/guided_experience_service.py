"""Conteúdo institucional reutilizável para orientação contextual."""

from dataclasses import dataclass


@dataclass(frozen=True)
class PageGuide:
    title: str
    purpose: str
    steps: tuple[str, ...]
    observe: tuple[str, ...]
    practices: tuple[str, ...]
    mistakes: tuple[str, ...]
    terms: tuple[str, ...]


GLOSSARY = {
    "Demanda": "Necessidade institucional registrada para análise e atendimento.",
    "Projeto": "Contexto que organiza demandas, equipe, planejamento e resultados.",
    "Tarefa": "Unidade de trabalho executável derivada de uma demanda.",
    "Backlog": "Conjunto ordenado de itens ainda não concluídos.",
    "Sprint": "Período de planejamento e execução de um conjunto de itens.",
    "Tipo de registro": "Classifica uma demanda ou outro registro do processo.",
    "Workflow": "Sequência institucional de estados e responsabilidades.",
    "Gate": "Ponto de decisão que exige critérios e decisão humana.",
    "Checklist": "Lista verificável de critérios obrigatórios ou recomendados.",
    "Validação Técnica": "Verificação técnica anterior à homologação do resultado.",
    "Homologação": "Aceite funcional realizado pelo papel institucional responsável.",
    "Implantação": "Disponibilização controlada da solução no ambiente previsto.",
    "Evidência": "Registro que sustenta uma necessidade, execução ou decisão.",
    "Requisito": "Condição ou capacidade necessária para atender a demanda.",
    "Requisito Funcional": "Comportamento que a solução deve oferecer.",
    "Requisito não funcional": (
        "Condição de qualidade, como segurança, desempenho ou disponibilidade."
    ),
    "Caso de Uso": "Descrição da interação entre um ator e a solução.",
    "Regra de Negócio": "Regra institucional que condiciona decisões ou comportamento.",
    "Rastreabilidade": "Relação verificável entre demanda, requisitos, tarefas e evidências.",
    "Segregação de Funções": "Separação de responsabilidades para reduzir conflito e risco.",
    "Enterprise Architect": "Ferramenta de modelagem integrada pela camada de Engenharia.",
}


def _guide(title: str, purpose: str, steps: tuple[str, ...], terms: tuple[str, ...]) -> PageGuide:
    return PageGuide(
        title=title,
        purpose=purpose,
        steps=steps,
        observe=(
            "Confirme o estado atual e a próxima ação.",
            "Use dados e responsáveis identificáveis.",
        ),
        practices=(
            "Registre evidências objetivas.",
            "Mantenha a informação atualizada no Redmine.",
        ),
        mistakes=("Não antecipe aprovações.", "Não use campos livres quando houver catálogo."),
        terms=terms,
    )


GUIDES = {
    "dashboard": _guide(
        "Dashboard",
        "Oferece leitura executiva do ciclo e dos pontos que exigem atenção.",
        (
            "Leia os indicadores.",
            "Observe bloqueios e itens sem responsável.",
            "Abra a fila que exige atuação.",
        ),
        ("Demanda", "Workflow", "Gate"),
    ),
    "demands": _guide(
        "Central de Demandas",
        "Localiza e acompanha demandas oficiais do Redmine.",
        (
            "Combine filtros.",
            "Confira status, prioridade e responsável.",
            "Abra o detalhe para atuar.",
        ),
        ("Demanda", "Tipo de registro", "Workflow"),
    ),
    "new_demand": _guide(
        "Assistente de Demanda",
        "Ajuda a registrar o problema, o resultado esperado e as evidências com qualidade.",
        (
            "Identifique origem e pessoas.",
            "Explique o problema antes da solução.",
            "Revise alertas antes do envio.",
        ),
        ("Demanda", "Evidência", "Requisito"),
    ),
    "project": _guide(
        "Cockpit do Projeto",
        "Consolida operação, planejamento, governança e Engenharia do projeto.",
        ("Comece pela visão geral.", "Consulte próximas ações.", "Use as abas para aprofundar."),
        ("Projeto", "Backlog", "Sprint", "Rastreabilidade"),
    ),
    "demand_detail": _guide(
        "Detalhe da Demanda",
        "Mostra contexto, estado, pendências e a ação pertinente ao momento atual.",
        (
            "Confira a próxima ação.",
            "Revise workflow e checklists.",
            "Consulte evidências e histórico.",
        ),
        ("Workflow", "Checklist", "Validação Técnica", "Homologação"),
    ),
    "governance": _guide(
        "Governança",
        "Expõe gates, pendências, inconsistências e decisões aguardando atuação humana.",
        (
            "Priorize bloqueios.",
            "Confira o responsável esperado.",
            "Registre a decisão na fonte oficial.",
        ),
        ("Gate", "Checklist", "Segregação de Funções"),
    ),
    "engineering": _guide(
        "Engenharia",
        "Relaciona demandas aos artefatos técnicos e à rastreabilidade do provider EA.",
        (
            "Selecione a demanda.",
            "Confira pacote e artefatos.",
            "Diferencie provider demo de EA real.",
        ),
        (
            "Enterprise Architect",
            "Caso de Uso",
            "Regra de Negócio",
            "Requisito não funcional",
        ),
    ),
    "traceability": _guide(
        "Rastreabilidade",
        "Mostra como a necessidade se conecta aos requisitos, tarefas, evidências e entregas.",
        (
            "Confira o resumo de vínculos.",
            "Percorra a cadeia da demanda até a entrega.",
            "Use a matriz para identificar relações pendentes.",
        ),
        ("Rastreabilidade", "Requisito", "Tarefa", "Evidência"),
    ),
    "admin": _guide(
        "Administração",
        "Apresenta diagnóstico e parâmetros técnicos que exigem cuidado administrativo.",
        (
            "Confirme o ambiente.",
            "Avalie impacto antes de configurar.",
            "Restrinja alterações a administradores.",
        ),
        ("Tipo de registro", "Workflow", "Enterprise Architect"),
    ),
}


class GuidedExperienceService:
    def guide_for(self, page: str | None) -> PageGuide | None:
        return GUIDES.get(page or "")

    def glossary(self) -> dict[str, str]:
        return GLOSSARY.copy()
