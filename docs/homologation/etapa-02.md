# GovFlow 1.0 · Etapa 02

09/11/2026 · America/Cuiaba. Continuidade em `codex/govflow-etapa-02`, com pai `ff0acf9` da Etapa 01B. O GovFlow existente mantém o Redmine como fonte oficial. Os cenários de escrita usaram memória ou transporte simulado. O aceite institucional continua pendente. [Relatório 01B](etapa-01b.md) · [Matriz PDS, etapas, gates e responsáveis](etapa-02-matriz-pds.md)

## Inventário funcional e lacunas corrigidas

| Área | Consolidação e evidência |
| --- | --- |
| Kanban PDS | Mantém layout, colunas principais e terminais, estados transversais, filtros, indicadores, prioridade, prazo e responsável. Prévia compara status e data de atualização com o cartão, valida papel, ação e gate, e abre o formulário. Um cartão que mudou de estado ou saiu do escopo na releitura não é mantido com dados divergentes. |
| Demandas 360 | O detalhe mantém histórico oficial, comentário, formulários, rastreabilidade, documentos e anexos. O formulário institucional e a mudança de estado seguem em um único PUT, após validar o gate contra os dados propostos. Uma recusa do Redmine não deixa o journal preliminar que existia no fluxo de dois PUTs. O estado apresentado é relido do Redmine. |
| Registro e complementação | O wizard e seus testes existentes foram preservados. O formulário de avanço da triagem recusa uma decisão que peça complementação. A devolução usa a ação específica com pendências, e a resposta exige conteúdo e devolve à triagem, conforme YAML. |
| Meu Trabalho | A fila real confirma autoria ou atribuição também nos itens retornados pela consulta. Uma demanda bloqueada alheia não entra apenas por estar no mesmo projeto. Aliases de validação e homologação entram nas filas correspondentes com o nome oficial preservado. |
| Project 360, Portfólio e Visão Executiva | Continuam sobre dados da mesma fonte e escopo de projetos da Etapa 01B. Status alternativos definidos no YAML compartilham a mesma macroetapa. Indicadores de encerramento reconhecem `Concluído` e `Duplicada` quando o Redmine não retorna indicador explícito de estado fechado. |
| Workflow, exceções e RBAC | Origem, destino, autorização e gate são conferidos antes de escrever. Uma reabertura em Nova não permite saltar G1 por compartilhar o destino da triagem. A operação de duplicidade valida a demanda original e o acesso às duas issues antes de criar a relação. A relação já presente pode ser reutilizada. |
| Escrita concorrente | O comando serializa leitura, validação e escrita para a issue dentro do worker. Formulários do portal enviam status e carimbo de atualização observados. Duas submissões da mesma fotografia foram exercitadas com uma gravação e HTTP 409 para a segunda. |

Arquivos centrais. [Workflow](../../app/modules/redmine/application/workflow_service.py) · [Aliases PDS](../../app/modules/redmine/application/pds_status.py) · [Comando web](../../app/web/main.py) · [Kanban](../../app/web/services/kanban_service.py) · [Meu Trabalho](../../app/web/services/my_work_service.py)

## Regressão e evidências

A jornada sintética exercita os 12 estados principais, G1–G8, bloqueio por G4, devolução com pendências e resposta do demandante. Também compara o estado oficial entre Kanban, detalhe e Project 360. A suíte existente cobre registro, campos, perfis, suspensão e retomada, histórico, formulários, documentos, anexos e respostas da API. Os casos da Etapa 01B continuam testando acesso por ID, restrição de projeto, relações e versões compartilhadas, impersonação e falha da consulta de autorização. [Jornada sintética](../../tests/functional/test_pds_operational_journey.py) · [Falhas e concorrência](../../tests/functional/test_analysis_prioritization_planning.py) · [Regressão de segurança 01B](../../tests/functional/test_project_access_scope.py)

Os logs JUnit, comandos e capturas desta etapa ficam no diretório local `.local-backups/etapa-02/`. A navegação usa Edge via Playwright em loopback, com um servidor GovFlow alimentado por uma issue sintética e chamadas HTTP externas bloqueadas. As imagens mostram dados de teste. Os scripts locais são `browser_server.py`, `browser.cjs` e `run-browser.ps1`.

| Verificação | Resultado |
| --- | --- |
| Baseline 01B | 386 aprovados, quatro opt-ins ignorados, zero falhas, 85% de cobertura. |
| Suíte completa da Etapa 02 | 396 aprovados, quatro opt-ins ignorados, zero falhas, 85% de cobertura. Aviso de depreciação do TestClient. |
| Ruff e Git | Ruff aprovado. `git diff --check` aprovado. Configuração PDS preservada. |
| CLI | Versão 1.0.0 e 24 verificações de `validate` aprovadas. |
| Edge | Arraste de Registro para Triagem, prévia, formulário, comando HTTP 200, detalhe relido, cartão em Triagem e navegação pelos painéis. |

A suíte final usou Python 3.13.1, `python -m pytest -q -rs --tb=short --cov-report=term`, sem `.env`, sem `config.yaml` e com `GOVFLOW_*` removidas antes da execução. Os cenários demo declaram o perfil nos testes. Evidências completas em `pytest-release.txt`, `pytest-release.xml`, `ruff-release.txt`, `version-final.txt`, `validate-final.txt` e `browser.txt`. Os hashes das capturas estão em `evidencias/sha256.txt`.

| Captura | Fluxo conferido |
| --- | --- |
| `01-kanban-registro.png` | Demanda #88 em Nova, na coluna Registro. |
| `02-formulario-triagem.png` | Formulário existente aberto pelo arraste. |
| `03-demanda-confirmada.png` e `04-kanban-atualizado.png` | Detalhe relido e cartão na coluna Triagem. |
| `05-project-360.png` e `06-meu-trabalho.png` | Demanda sintética no projeto e na fila do perfil. |
| `07-portfolio.png` e `08-visao-executiva.png` | Projeto e indicadores do mesmo recorte. |

## Riscos e dependências

| Situação | Limite e critério externo |
| --- | --- |
| PDS oficial e atribuições | A matriz local deve ser reconciliada com a edição oficial, os trackers e papéis do Redmine, os 40 pares locais e as 42 transições citadas no histórico. A interface sugere o próximo papel e conserva o responsável efetivo da issue. |
| Concorrência entre workers ou alterações diretas no Redmine | A proteção local e a releitura não fornecem compare-and-set entre processos ou clientes externos. Validar o contrato de concorrência da instalação antes de operar com múltiplos workers ou edições externas simultâneas. |
| Relação de duplicidade e documentos | Redmine usa chamadas separadas para relação e status e para anexação. Se uma chamada posterior falhar, reconciliar pelo ID e histórico oficial. Documentos gerados após o comando mantêm a sinalização existente de falha de anexação. |
| Operação institucional | Homologar proxy e identidade, permissões Redmine, origem dos journals, regras de visibilidade e o piloto do PDS. EA, SMTP, scheduler, inatividade e empacotamento permanecem dependências separadas. |
| Rotulagem da versão | O selo de demonstração ainda exibe `0.9.0 RC1` nas capturas. A CLI declara `1.0.0`. Conciliar a rotulagem na preparação da release. |

## Continuidade Git

O bundle inicial `.local-backups/etapa-02/inicio.bundle` foi verificado e contém o HEAD original `dc226a8` e a baseline `ff0acf9`. A Etapa 02 foi editada em cópia isolada, sem merge, reset ou troca da branch original. O commit local contém somente esta etapa e pode ser revertido na branch de continuidade. A lista de arquivos está em `git show --name-status codex/govflow-etapa-02`.
