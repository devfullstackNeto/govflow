# Etapa 06 · Integrações e consistência

A revisão parte do commit `be971ae`. O bundle inicial preserva a referência e a cópia isolada mantém o checkout de trabalho separado.

## Inventário e contratos

| Componente | Operação e contrato | Identidade e autorização | Evidência e situação |
| --- | --- | --- | --- |
| `RedmineClient`, `RedminePaginator`, `RedmineReadService` e repositórios | GET de projetos, detalhes, versões, categorias, memberships, usuários, papéis, trackers, estados, campos, prioridades e plugins opcionais. | Chave técnica em cabeçalho. Os catálogos exibidos no portal são reduzidos ao escopo quando pertinente. Grupos seguem as memberships disponíveis. O portal não mantém um diretório independente de grupos. | Testes de cliente, paginação e fronteira de identidade. Confirmar versões e extensões do ambiente piloto. |
| `ScopedRedmineReader` e indicadores | GET `/issues.json` por projeto exato, sem subprojetos implícitos. Paginação por offset, ordenação por ID e filtro de criação na origem quando aplicável. | Usuário efetivo verificado em `/users/current.json` e projeto vinculado. Cada página passa pela autorização. | Testes de tamanho, filtros e respostas inconsistentes. O navegador confirma a apresentação acima de 500 registros. |
| Detalhes e monitor | GET `/issues/{id}.json` com journals, relações e anexos. Projeção auxiliar SQLite para inatividade e fila. | O leitor do portal usa o ator autenticado. O scanner tem conta própria e verifica visibilidade do destinatário antes de publicar e antes de entregar. | Regressões de journals privados, mudança de responsável, acesso e SMTP da Etapa 04. |
| `IssueWriter`, `RedmineCommandService` e `RedmineWorkflowService` | POST de criação e relações, PUT de atributos, estados, atribuição e comentários. POST em `/uploads.json` seguido de PUT com token para anexos. | Ator confirmado, RBAC e gates PDS. A reserva no SQLite protege os comandos institucionais que passam pela rota de comandos. | Testes de autorização, gates, falhas, concorrência e releitura. Relação e atualização, assim como upload e anexação, são chamadas separadas. |
| `EngineeringRepositoryPort`, `EnterpriseArchitectRepository` e `EngineeringService` | GET de saúde e rastreabilidade. POST de contexto e artefatos no adaptador, conforme OpenAPI 1.0. | Bearer, correlação por requisição, TLS obrigatório no serviço institucional. O portal só consulta a demanda autorizada. Escrita do adaptador exercitada por contrato. | Simulador HTTP valida caminhos, identidade dos artefatos, autenticação, falhas e circuito. Agent e modelo EA reais exigem homologação. |

A API oficial do Redmine documenta filtros, paginação, autenticação e as condições de impersonação. O contrato local do EA está em `configs/integrations/ea_agent_openapi.yaml`. [Issues REST](https://www.redmine.org/projects/redmine/wiki/Rest_Issues) · [API REST](https://www.redmine.org/projects/redmine/wiki/Rest_api/)

## Completude e limites

Cada projeto é percorrido uma vez, em páginas de até 100, com reutilização da conexão do leitor. O cálculo recebe todos os registros consultados antes dos filtros locais. Projeto, tracker, prioridade, responsável e limite inferior do período são enviados ao servidor quando aplicáveis. O filtro de criação mantém o calendário civil de Cuiabá na aplicação. A projeção de inatividade usa lotes SQLite de até 500 IDs por consulta na mesma transação de leitura. A exibição continua limitada onde existe uma lista de navegação curta.

O orçamento é de 50 mil registros e 45 segundos de varredura, verificados entre chamadas. Uma chamada em andamento pode consumir seu próprio timeout. Se houver total variável, ID duplicado, página vazia prematura, offset divergente ou orçamento excedido, o painel suprime os totais e sinaliza consulta incompleta. Uma falha de API sinaliza indisponibilidade. A API por offset não oferece snapshot transacional entre requisições. Alterações simultâneas que preservem o total e não repitam IDs ainda podem alterar a composição consultada.

| Demandas sintéticas | Projetos | Chamadas de issues | Total calculado | Tempo local |
| ---: | ---: | ---: | ---: | ---: |
| 500 | 178 | 178 | 500 | 0,038 s |
| 1.000 | 178 | 178 | 1.000 | 0,085 s |
| 5.000 | 178 | 178 | 5.000 | 0,459 s |
| 15.000 | 178 | 178 | 15.000 | 1,453 s |

O provedor sintético distribui as demandas uniformemente. Em 15 mil registros, a Etapa 05 fazia 178 chamadas para selecionar 500 IDs. A Etapa 06 fez o mesmo número de chamadas para calcular o total, os vencimentos e a série de entradas. O pico de alocações Python medido durante a agregação foi de 2,51 MB, com a base já carregada. Essa medição exclui latência, desserialização HTTP e memória do processo. Um teste independente confirmou uma observação no último lote SQLite de 15 mil IDs. O aceite do ensaio exige total correto, ausência de chamadas repetidas por página e descarte explícito de recortes inconsistentes.

Somente GET recebe uma segunda tentativa para 429, 502, 503 ou 504, respeitando `Retry-After` numérico de até dois segundos. Valores superiores ou data HTTP deixam a recuperação para a próxima consulta. As mutações não têm reenvio automático.

## Concorrência e recuperação

Os processos GovFlow no mesmo host devem compartilhar `GOVFLOW_OPERATION_STORE_PATH` em disco local, com permissões restritas. A reserva por demanda antecede o comando. O fluxo compara versão e status antes de escrever e relê a demanda oficial após escrever. Uma falha após envio, confirmação indisponível ou conflito no estado relido mantém a reserva. Um segundo processo recebe conflito. Reinícios preservam a reserva.

O Redmine REST usado pelo GovFlow não oferece ao fluxo um compare-and-swap atômico documentado. Uma gravação nativa pode ocorrer entre a verificação e a escrita. A proteção entre processos cobre a rota de comandos no mesmo SQLite. Criação continua usando a reserva por submissão do navegador. A rota de anexos e gravações nativas não participam da reserva por demanda. A relação de duplicidade pode existir mesmo se a mudança de status falhar. Uma nova tentativa deve observar o vínculo já existente.

Para reconciliar uma reserva, interrompa todos os processos que a utilizam, preserve uma cópia consistente do banco e inspecione a demanda oficial, journals, alterações e relações. Registre a decisão, data e responsável. Após confirmar que a operação anterior terminou, remova somente a linha correspondente da tabela `issue_commands`, por ID, e retome os processos. Se o estado oficial continuar ambíguo, mantenha a reserva. O procedimento altera somente o banco local de operações.

## Checklist institucional

- Provisionar HTTPS, confiança da CA e firewall de saída para Redmine, relay e Agent. Habilitar a REST API e confirmar limites do proxy e do RedmineUP.
- Configurar URL, contas técnicas, proxy e IdP com segredos externos. Confirmar impersonação, escopo piloto, visibilidade privada, trackers, campos, papéis, memberships e gates. Validar que as contas técnicas não ampliam o acesso final.
- Definir os caminhos persistentes de operações e notificações. Incluir ambos em backup e restauração. Centralizar logs sanitizados e monitorar liveness, readiness, filas e reservas em conferência.
- Configurar `GOVFLOW_ENGINEERING_PROVIDER=enterprise_architect`, `GOVFLOW_ENTERPRISE_ARCHITECT_ENDPOINT` e `GOVFLOW_ENTERPRISE_ARCHITECT_TOKEN`. Usar TLS verificado, rede restrita e conta Windows dedicada. Confirmar versão do EA, licença, bitness, modelo, permissões, recuperação e contexto de sessão.
- Ensaiar o Agent em sessão interativa com modelo descartável. Validar abertura do modelo, leitura, criação controlada por ID estável, chamadas concorrentes e reinício. Repetir sob o supervisor pretendido com a mesma identidade. Confirmar a execução COM antes de aprovar o modo serviço.

## Evidências e pendências

- O Redmine em Docker respondeu em loopback. O adaptador GovFlow leu duas páginas públicas com offsets 0 e 1 e metadados consistentes. A rota de usuário atual retornou 401 sem credenciais. Essa prova cobre leitura pública real. Identidade autenticada, alterações, extensões e permissões por projeto exigem laboratório autorizado.
- O EA foi validado com transporte HTTP simulado. O registro local consultado não mostrou a classe `EA.Repository`. Agent Windows, COM, licença e acesso a modelo real permanecem pendentes. A chave estável e os testes de resposta divergente não demonstram idempotência do Agent real.
- A comparação de versão e a reserva compartilhada reduzem colisões entre comandos GovFlow. Implantação em vários hosts, mudanças nativas concorrentes e confirmação de escrita precisam de ensaio institucional. A reserva local não constitui uma transação distribuída com o Redmine.
- Os arquivos de evidência ficam ao lado do checkout isolado. `contract-final.txt` contém os testes de contrato e o benchmark. `benchmark-extra.txt` registra memória, lote SQLite e 429. `redmine-local.txt` e `laboratorio.txt` registram os testes de leitura local. `browser.txt` e `evidencias/` registram o Edge e o smoke HTTP.
- A suíte final registrou 460 aprovados, zero falhas, quatro testes de escrita institucional desativados, 85% de cobertura e um aviso de depreciação do TestClient. Consulte `pytest-certified.txt` e `pytest-certified.xml`. Ruff passou e a CLI concluiu 24 verificações. No Edge, a consulta íntegra exibiu 501 demandas e a consulta inconsistente omitiu as contagens.
