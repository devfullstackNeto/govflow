# GovFlow 1.0 — Relatório de prontidão

Data da validação: 25/08/2026  
Branch: `codex/govflow-1.0-sprint2`  
Baseline congelada: `81165cd36cd9d5ca9471db88394f37acaf142443`  
Redmine consolidado: 6.1.2 / PostgreSQL 15.17 / Agile 1.6.13

## Escopo e fonte de verdade

A Sprint 1 não foi repetida. O Redmine consolidado permaneceu como fonte operacional de
verdade; o GovFlow não criou persistência paralela. A única escrita de homologação foi a
issue controlada **#16999**, criada e conduzida pelo fluxo oficial GovFlow → Redmine.

Os totais do banco e os totais visíveis pela API não são equivalentes. O banco consolidado
possui 178 projetos e 15.173 issues; a credencial usada pelo GovFlow enxerga, por RBAC do
Redmine, 100 projetos, 214 usuários e 14.363 issues. A interface informa o catálogo visível
ao usuário e não promete acesso aos registros ocultos pelo Redmine.

## Resultado executivo

| Área | Resultado | Evidência |
|---|---|---|
| Paginação | PASS | Abstração central `RedminePaginator`; páginas, total, filtros, ordenação, deduplicação e limites testados |
| Central de Projetos | PASS | 100 projetos visíveis, paginação de 18 itens e zero consulta de issues por card |
| Project 360 | PASS | Contagens limitadas, 20 issues recentes, hierarquia, equipe, versões, categorias e detecção Agile |
| Central de Demandas | PASS | Paginação server-side, filtros combináveis, busca de assunto no servidor e filtro PDS/Legado |
| Legado SEMA | PASS | Classificação explícita e fallback seguro; sem Gates, checklists ou comandos PDS |
| PDS 2.0 | PASS | Workflow, Gates, checklists, evidências, relações e histórico preservados |
| Dashboard | PASS | Totais/open/closed/PDS/legado calculados por `total_count`; amostra de gráficos declarada |
| Meu Trabalho | PASS | Fila real por papel; `Nova` sem responsável aparece para Analista CSTI |
| Golden Path | PASS | Issue #16999 encerrada, 11 transições e 12 journals |
| G1–G8 | PASS | Cenários PASS/FAIL automatizados e todos os gates do Golden Path aprovados |
| Qualidade | PASS | Ruff limpo; 203 testes aprovados, 1 opt-in ignorado; cobertura 85% |

## P0 — Paginação e volume

`RedminePaginator` centraliza `limit`, `offset` e `total_count`. A implementação:

- preserva filtros e ordenação;
- interrompe em página vazia;
- deduplica entidades por ID;
- detecta paginação sem avanço;
- impõe limite seguro de páginas;
- propaga indisponibilidade HTTP para tratamento institucional;
- permite página única para dados operacionais e carga integral para catálogos pequenos.

Projects, users, trackers, roles, statuses, priorities, custom fields, plugins,
memberships, versions e categories usam a mesma paginação interna. Issues possuem página
server-side explícita. Journals e relações são obtidos pelo detalhe da issue com
`include=journals,relations`; a API padrão não oferece paginação independente dessas
coleções embutidas. Watchers não são consumidos pelo GovFlow atual.

## P1/P2 — Projetos e Project 360

A Central de Projetos deixou de executar o antigo N+1 que carregava todas as issues de
cada projeto. O catálogo consulta projetos uma vez, pesquisa em seu catálogo visível e
pagina 18 cards. As métricas operacionais ficam no Project 360, onde são obtidas por
consultas de contagem (`limit=1`) e uma página recente (`limit=20`).

O Project 360 apresenta total, abertas, encerradas, PDS, legado, pai, subprojetos,
memberships, versões, categorias e atividade recente. `enabled_modules` determina se a
seção Agile aparece. O board não é recriado no GovFlow.

## P3/P4/P5 — Demandas, PDS e legado

Os filtros texto, projeto, status, tracker, prioridade, responsável, situação e origem
podem ser combinados e permanecem na URL/paginação. A busca usa o filtro `subject=~texto`
confirmado no Redmine local, sem varrer 15 mil issues em memória.

A política declarativa `configs/sema/issue_classification.yaml` combina IDs controlados,
nomes de tracker/status e campos PDS. IDs a partir de 10.000 ou marcador `[LEGADO]` são
legado. Na ausência de evidência positiva, o fallback é **LEGADO SEMA**, evitando aplicar
governança por engano.

No detalhe legado são mostrados dados, custom fields, journals e até 50 relações diretas.
Não são mostrados workflow, Gates, checklists, ações institucionais ou EA. O serviço de
workflow também rejeita o legado antes de qualquer `PUT`.

## P6/P7 — Dashboard e Meu Trabalho

Os cards total, abertas, encerradas, PDS e legado usam `total_count` do Redmine. Atividade
recente usa 10 registros. Os gráficos usam uma amostra explicitamente identificada das
100 issues PDS mais recentes; portanto não são apresentados como total institucional.

Meu Trabalho consulta estados relevantes ao papel e limita a fila a 50 itens. Para o
Analista CSTI a consulta inclui Nova, Em Triagem, Em Análise e Bloqueada, sem exigir
`assigned_to_id`; assim uma demanda nova ainda não atribuída aparece como “Realizar
triagem”.

## P8/P9 — RBAC e nova demanda

O backend preserva autorização de comandos por ação/papel, valida novamente Gates e
mantém Administração restrita ao Administrador. O Role Simulator permanece condicionado
a `GOVFLOW_DEMO_MODE`; fora dele não representa autenticação e não pode ser usado como
SSO. A autenticação institucional/LDAP continua fora do escopo.

O Wizard mantém validação server-side de projeto, tracker, prioridade, responsável e
data, opções dinâmicas por projeto, fallback de custom fields na descrição e somente
`POST /issues.json` para criação.

## P10 — Golden Path real

Issue controlada: **#16999**  
Projeto: `sema-governanca-demandas-piloto`  
Assunto: `[GOVFLOW-1.0] Golden Path controlado da Sprint 2`

| Estado anterior | Ação | Papel | HTTP | Estado posterior | Journal |
|---|---|---|---:|---|---:|
| Nova | triage | Analista CSTI | 204 | Em Triagem | +1 |
| Em Triagem | analyze | Analista CSTI | 204 | Em Análise | +1 |
| Em Análise | prioritize | Gestor do Negócio | 204 | Priorizada | +1 |
| Priorizada | plan | Gestor do Negócio | 204 | Planejada | +1 |
| Planejada | start_execution | Executor/Fábrica | 204 | Em Execução | +1 |
| Em Execução | send_to_validation | Executor/Fábrica | 204 | Em Validação Técnica | +1 |
| Em Validação Técnica | technical_validate | Validador Técnico | 204 | Em Homologação | +1 |
| Em Homologação | homologate_with_reservation | Homologador | 204 | Pronta para Implantação | +1 |
| Pronta para Implantação | deploy | Homologador | 204 | Implantada | +1 |
| Implantada | send_to_receipt | Fiscal | 204 | Em Recebimento | +1 |
| Em Recebimento | record_receipt | Fiscal | 204 | Encerrada | +1 |

Criação: HTTP 201. Estado final relido: Encerrada. Journals: 12. Depois do encerramento,
uma alteração controlada de prioridade foi feita diretamente no Redmine e relida pelo
GovFlow, comprovando Redmine → GovFlow sem persistência fictícia.

## P11 — Gates G1–G8

| Gate | PASS | FAIL | Fonte principal |
|---|---|---|---|
| G1 | Validado | Validado | descrição e área solicitante |
| G2 | Validado | Validado | prioridade, urgência e escopo |
| G3 | Validado | Validado | responsável e critérios de aceite |
| G4 | Validado | Validado | journal/evidência de implementação |
| G5 | Validado | Validado | evidências técnica e de homologação |
| G6 | Validado | Validado | evidência de implantação |
| G7 | Validado | Validado | evidência de recebimento |
| G8 | Validado | Validado | parecer fiscal/encerramento |

O bloqueio continua gerando mensagem com Gate e requisitos. Exceções exigem Governança ou
Administrador e todos os campos de justificativa, risco, impacto, controle, responsáveis,
prazo e evidência.

## P12/P13 — Histórico e relações

Journals são exibidos em ordem retornada pelo Redmine com data, autor, mudanças e nota.
Relações reais são lidas por `include=relations`, limitadas a 50 no detalhe e nunca
percorridas recursivamente. A issue controlada #16999 não possui relações; o comportamento
com relação foi validado por MockTransport/fixture.

## P14 — Agile

A política declarativa `configs/sema/agile_eligibility.yaml` define:

- A — Desenvolvimento de Software: elegível;
- B — Sustentação/Evolução: avaliar;
- C — Gestão/Administrativo: não recomendado;
- D — Histórico/Arquivado: não recomendado;
- E — Outro: avaliar.

Nenhum módulo foi ativado em massa. Os projetos confirmados permanecem `pds`,
`projeto-sema` e `sema-governanca-demandas-piloto`. A classificação institucional requer
decisão humana; o GovFlow não infere finalidade apenas pelo nome do projeto.

## P15/P16 — Engenharia e Administração

Enterprise Architect permanece explicitamente em **MODO DEMONSTRAÇÃO** via
`EngineeringRepositoryPort`. Administração continua mostrando catálogos, as 42 transições
PDS, G1–G8, integrações e diagnóstico sem misturar o workflow legado na visão PDS.

## P17/P18 — Performance e erros

Medições read-only com `TestClient` e Redmine local:

| Página | HTTP | Tempo | Payload |
|---|---:|---:|---:|
| Dashboard | 200 | 1.615 ms | 22.641 bytes |
| Projetos | 200 | 681 ms | 23.183 bytes |
| Project 360 piloto | 200 | 1.001 ms | 12.990 bytes |
| Demandas | 200 | 875 ms | 45.357 bytes |
| Demandas PDS | 200 | 885 ms | 43.931 bytes |
| Demanda #16999 | 200 | 897 ms | 27.512 bytes |
| Meu Trabalho | 200 | 721 ms | 8.374 bytes |

Falhas HTTP conhecidas são transformadas em estados institucionais. Dashboard, Demandas,
Projetos, Project 360 e Meu Trabalho não expõem segredo, payload, traceback, JSON ou HTML
bruto. Logs registram apenas tipo/status sanitizado.

## P19/P20 — Simulador e UX

As nove personas permanecem disponíveis em modo demo. O redesign existente foi
preservado; as mudanças desta Sprint limitaram-se a paginação, badges PDS/Legado,
hierarquia, estados vazios, mensagens e seções necessárias à leitura institucional.

## Checklist de homologação visual humana

1. Abrir o Redmine e confirmar a issue #16999 como Encerrada.
2. Abrir `/` e conferir os totais, atividade recente e aviso de escopo dos gráficos.
3. Abrir `/projects`; pesquisar `sema` e navegar entre páginas.
4. Abrir `/projects/sema-governanca-demandas-piloto`.
5. Confirmar métricas PDS/legado, equipe, versões e “Agile habilitado”.
6. Abrir `/demands`; combinar projeto, status e prioridade.
7. Filtrar `classification=LEGADO SEMA` e abrir uma issue legada.
8. Confirmar que a issue legada não exibe Gates, comandos ou checklists PDS.
9. Abrir `/demands/16999` e conferir badge PDS, fluxo, campos e 12 journals.
10. Confirmar relações em uma issue que possua relação real.
11. Abrir `/demands/new` e revisar as quatro etapas sem enviar nova issue.
12. Ativar Role Simulator em ambiente demo.
13. Selecionar Analista CSTI e abrir `/my-work`.
14. Conferir Gates/Pendências e mensagens de bloqueio.
15. Selecionar Administrador e abrir `/admin/infrastructure`.
16. Abrir Engenharia e confirmar “EA — MODO DEMONSTRAÇÃO”.
17. Retornar ao Project 360 piloto e abrir o board Agile no Redmine.

## Respostas obrigatórias

SPRINT 2: concluída com ressalvas de infraestrutura futura.  
REDMINE: consolidado e operacional.  
GOVFLOW: integrado ao Redmine real, sem banco paralelo.

PAGINAÇÃO: PASS.  
PROJETOS VISÍVEIS: 100 pela credencial atual; 178 no banco.  
CENTRAL DE PROJETOS: PASS, paginada e sem N+1.  
PROJECT 360: PASS.

ISSUES: 14.363 visíveis pela credencial atual; 15.173 no banco.  
CENTRAL DE DEMANDAS: PASS.  
FILTROS: PASS.

LEGADO SEMA: PASS, consulta segura sem regras PDS.  
PDS 2.0: PASS.

DASHBOARD: PASS.  
MEU TRABALHO: PASS.  
HISTÓRICO: PASS com limite da API embutida.  
RELAÇÕES: PASS, leitura limitada e não recursiva.

NOVA DEMANDA: PASS, issue #16999.  
TRIAGEM: PASS.  
ANÁLISE: PASS.  
PRIORIZAÇÃO: PASS.  
PLANEJAMENTO: PASS.  
EXECUÇÃO: PASS.  
VALIDAÇÃO: PASS.  
HOMOLOGAÇÃO: PASS com ressalva registrada.  
IMPLANTAÇÃO: PASS.  
RECEBIMENTO: PASS.  
ENCERRAMENTO: PASS.

G1: PASS/FAIL validados.  
G2: PASS/FAIL validados.  
G3: PASS/FAIL validados.  
G4: PASS/FAIL validados.  
G5: PASS/FAIL validados.  
G6: PASS/FAIL validados.  
G7: PASS/FAIL validados.  
G8: PASS/FAIL validados.

RBAC: comandos e Administração validados no backend; identidade real permanece Sprint 3.  
ROLE SIMULATOR: PASS, somente demo.

AGILE: detectado por projeto, sem ativação automática.  
PROJETOS AGILE: pds, projeto-sema e piloto.  
POLÍTICA AGILE: declarativa e dependente de classificação humana.

ENGINEERING: preservado.  
EA DEMO: explícito; sem integração real.

PERFORMANCE: páginas críticas entre 681 e 1.615 ms no ambiente local medido.  
ERROS: sanitizados.  
UX: institucional preservada, com distinção PDS/Legado.

GOVFLOW -> REDMINE: PASS, issue #16999.  
REDMINE -> GOVFLOW: PASS por releitura após alteração direta controlada.

RUFF: PASS.  
PYTEST: 203 passed, 1 skipped.  
COVERAGE: 85%.  
GIT DIFF CHECK: PASS.

BLOQUEIOS PARA DEMONSTRAÇÃO: nenhum defeito crítico conhecido.  
RESSALVAS: gráficos são amostra declarada; visibilidade depende do RBAC Redmine; journals
embutidos não têm paginação independente; browser automatizado indisponível, exigindo o
checklist humano.  
PENDÊNCIAS SPRINT 3: LDAP/SSO, EA real, attachments binários, política Agile aprovada pela
SEMA, SCM e cutover de produção.

CLASSIFICAÇÃO FINAL: **GOVFLOW 1.0 — PASS COM RESSALVA**.
