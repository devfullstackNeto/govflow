# Sprint S2.13 — Diagnóstico UX e decisões

| Tela | Problema UX | Impacto | Solução S2.13 |
|---|---|---|---|
| Nova Demanda | Quatro etapas misturavam origem, classificação e contexto; área, sistema e solicitante eram livres | Retrabalho, grafias divergentes e baixa qualidade do registro | Wizard V4 em seis etapas, catálogos pesquisáveis, hints, alertas progressivos e revisão |
| Projeto SEMA | Página longa, sem foco por tarefa | Leitura executiva lenta e navegação pouco previsível | Cockpit com oito abas, cards compactos e próximas ações |
| Central de Demandas | Muitos filtros e tabela extensa | Custo visual em resoluções menores | Mantida a busca por URL e hierarquia compacta; links do cockpit abrem filtros contextualizados |
| Detalhe | Informação rica, mas a ação principal ficava dispersa | Usuário precisava interpretar workflow e gates | Card destacado de próxima ação, responsável, etapa, pendências e um botão contextual |
| Checklists | Progresso visível, mas afastado da ação correspondente | Dificuldade para ligar pendência ao trabalho esperado | Âncora contextual e gate consolidado, preservando revisão humana |
| Engenharia | Artefatos apresentados sem resumo executivo no projeto | Gestores precisavam abrir a camada técnica para entender cobertura | Aba executiva com pacote, requisitos, casos de uso, regras, RNFs e estado do provider |
| Governança | Diagnósticos completos, mas fora do contexto do projeto | Troca frequente entre telas | Aba com gates, pendências e inconsistências, mantendo links para análise detalhada |

## Catálogos

Projetos, trackers, usuários/membros, responsáveis e prioridades continuam provenientes do
Redmine. A S2.13 acrescenta categorias e versões pelos endpoints do projeto. Quando esses
endpoints não respondem, o GovFlow exibe o catálogo vazio e um aviso; não inventa opções.

Áreas, sistemas/produtos, tipos, benefícios e riscos pertencem ao catálogo GovFlow em
`configs/sema/demo/catalogs.yaml`. A relação área→sistema está declarada e pronta para
filtragem progressiva na interface.

## Limites institucionais

O wizard organiza e avalia qualidade por regras determinísticas. Ele não usa IA generativa,
não muda workflow, RBAC, status ou gates, e não executa decisões em nome do usuário.
