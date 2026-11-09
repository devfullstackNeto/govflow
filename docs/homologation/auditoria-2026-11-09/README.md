# GovFlow 1.0 — diagnóstico institucional da baseline

**09/11/2026, America/Cuiaba. A instalação institucional ainda está bloqueada.** A baseline falha em ambiente limpo, duas rotas expuseram dados sintéticos fora do vínculo esperado e o artefato de instalação ainda não tem uma validação reproduzível com as políticas PDS.

Esta etapa inspecionou o checkout, executou as validações locais e preservou uma referência recuperável. As sondagens usaram leitores falsos e dados sintéticos. Os testes Redmine com escrita permaneceram desativados. Nenhuma alteração de aplicação, configuração operacional ou dado institucional integrou a auditoria.

- [Inventário de 53 rotas, 154 arquivos Python, 23 YAML declarativos, 36 campos de configuração e 92 arquivos de teste](inventario.md)
- [Matriz requisito → código → teste → evidência → pendência](matriz.md)
- [Evidências, reprodução e recuperação](evidencias.md)

## Baseline Git e validações

Branch `codex/govflow-1.0-sprint2`, HEAD inicial `1c6271f6df5dba18fd7dc958e96a6b9173f0ffdd` de 27/08/2026, sem tag apontando para o commit e com remoto `origin`. O índice estava vazio. Havia 85 arquivos rastreados modificados, um excluído e 118 não rastreados. O checkout declara `1.0.0` e a CLI confirmou essa versão. A metadata instalada na `.venv` ainda indicava `0.9.0rc1`.

| Verificação | Resultado |
| --- | --- |
| Python e dependências instaladas | Python 3.13.1, `pip check` sem conflitos declarados. Ambiente preexistente, com FastAPI 0.141.1, Starlette 1.6.0, Pydantic 2.13.4, HTTPX 0.28.1, pytest 8.4.2 e Ruff 0.16.3. |
| `pytest` sem configuração local | 296 aprovados, 72 falhas, 4 ignorados, 81% de cobertura e 8 avisos. |
| `pytest` com `GOVFLOW_DEMO_MODE=true` | 367 aprovados, 1 falha, 4 ignorados, 84% de cobertura e 8 avisos. |
| `ruff check . --no-cache` | Aprovado na cópia de validação. |
| `python -m app validate` | 24 verificações OK. Verifica configuração e leitura YAML. |
| `git diff --check` | Sem erros de whitespace. Git emitiu avisos de normalização LF/CRLF. |
| Empacotamento e infraestrutura | Build da imagem, instalação limpa, teste de carga e homologação externa pendentes. O acesso ao daemon Docker falhou no sandbox. |

O middleware fora de demo exige identidade válida. Vários testes web simulam o leitor Redmine sem configurar a identidade ou o modo demo, recebendo HTTP 403. A passagem em demo isolou esse acoplamento. A falha restante é `test_central_filters_counter_read_and_direct_link`. A fixture tem data fixa de 13/10/2026 e a consulta usa uma janela de sete dias calculada com o relógio atual. As duas execuções tiveram avisos de depreciação do TestClient e de conexões SQLite sem fechamento. Os quatro testes ignorados são opt-in e podem escrever no Redmine.

## Arquitetura e limites operacionais

O portal usa FastAPI, Jinja e ativos estáticos. `app/web/main.py` concentra composição, middleware e rotas, com serviços em `app/web/services`, casos de uso e adapters em `app/modules` e políticas em `configs/sema`. O Redmine mantém issues, journals, workflow, relações e binários anexados. O GovFlow grava rascunhos, reservas de criação e estado da Central localmente. Preservar essa divisão, os contratos HTTP e a interface é a base das correções propostas.

O RBAC por projeto, autoria e responsável está implementado no backend. A identidade lê um cabeçalho do proxy configurado, usa sessão HMAC e correlaciona usuário e memberships Redmine. A segurança depende de o proxy autenticar, remover cabeçalhos recebidos do cliente e impedir acesso direto ao backend. A leitura Redmine usa uma chave técnica. A escrita real pode enviar `X-Redmine-Switch-User`. Faltam homologação da identidade, verificação de autoria com contas controladas e casos negativos para issues e journals privados, além dos dois escapes já reproduzidos.

Os arquivos locais são `.govflow/notifications.sqlite3`, `.govflow/operations.sqlite3` e `.govflow/demand-drafts.json` por padrão. O SQLite das notificações deduplica por evento e destinatário. O ledger conserva a reserva em resultados de criação incertos, o que exige procedimento de reconciliação. O rascunho usa escrita por substituição e lock em memória do processo. A implantação precisa de volume persistente, proteção de acesso, retenção e restore ensaiado. A concorrência entre processos e réplicas precisa de validação antes de definir a topologia.

Os clientes Redmine têm paginação e limites. A Visão Executiva e o Portfólio usam até 500 issues e identificam limites da amostra. Em contrapartida, o middleware assíncrono resolve identidade com chamadas síncronas de catálogo de usuários e memberships, e a atualização das notificações pode consultar detalhes de até 15 issues por projeto e repetir catálogos e memberships. O custo cresce com projetos, usuários e workers. As medições da Sprint 2 pertencem àquela versão. Esta auditoria não mediu latência em carga.

O `Dockerfile` usa uma tag flutuante de Python, copia `app/` e instala faixas de dependência. `configs/` fica fora da imagem e do escopo de pacotes declarado para a wheel, enquanto serviços carregam YAML por caminhos relativos. O comando padrão exibe ajuda e `govflow web` usa loopback. O runbook precisa explicitar distribuição dos YAML, diretório de trabalho, entrada da aplicação, usuário de execução, proxy, volume e sondas. `/health/ready` verifica uma leitura Redmine pela chave técnica. A identidade, a persistência e os canais de notificação exigem verificações próprias.

## PDS e evidências das Sprints

Os YAML atuais contêm 19 estados (12 macroetapas e sete auxiliares), 40 pares dirigidos em `pds_transitions.yaml` e oito gates, com todos os destinos declarados. O relatório histórico da Sprint 2 menciona 42 transições. A contagem de pares no GovFlow e as transições por perfil/tracker no Redmine precisam de reconciliação semântica antes de tratar a diferença como defeito. O PDS oficial versionado e aprovado pela SEMA não foi identificado entre as fontes auditadas. A comparação se apoia na parametrização, na matriz de migração, nos relatórios das Sprints e nos artefatos da OS. [Matriz da RC1](../../../artifacts/rc1/pds_rc1_traceability_matrix.md) · [PDS AS-IS](../../migration/pds_mapping_matrix.md) · [Sprint 4](../../sprint4/README.md)

As evidências de jornadas Redmine, suspensão, anexos e notificações são históricas. O checkout atual conserva os componentes e possui regressões locais correspondentes. O modo consultivo de gates e o EA demo continuam simulados. O adapter EA HTTP foi testado com transporte falso. A integração com Agent, modelo EA e infraestrutura institucional continua pendente de teste de ponta a ponta. [Ciclo completo](../sema_full_cycle_readiness.md) · [Suspensão e retomada](../suspension_resume_govflow_sema.md) · [Sprint 23D](../sprint23d_notifications.md) · [EA](../../integrations/enterprise_architect.md)

## Notificações, SMTP e inatividade

- **Central interna, implementada com cobertura parcial.** Projeta eventos de issues PDS relidas, incluindo journals, atribuição, gates e prazos. Usa destinatário `user:<id Redmine>` no modo real e `demo:<perfil>` na simulação. O sino conta pendências ativas e não lidas. A Central oferece histórico, filtros, marcação de leitura e abertura da demanda. A projeção usa idempotência e escopo de projeto/destinatário. A fixture temporal é a falha local remanescente. [Projeção](../../../app/web/services/notification_projection.py) · [Persistência](../../../app/web/services/notification_store.py) · [Teste](../../../tests/functional/test_notifications.py)
- **Coleta sob demanda, com lacunas.** Escritas pelo GovFlow podem projetar eventos após releitura. Alterações externas entram por `refresh_recent`, chamado na interface, com intervalo de 90 segundos em memória por usuário e caminho do banco. A coleta examina a primeira página ordenada por atualização, com 15 issues por projeto em modo real e 50 no demo. Sem visita ao portal ou fora da janela de registros recentes, um evento pode ficar sem projeção. Não foi encontrado scheduler, worker, webhook, cursor durável nem rotina de recuperação de atraso. [Contexto web](../../../app/web/main.py#L445) · [Coleta](../../../app/web/services/notification_service.py#L57)
- **SMTP, transporte preparado.** O registro de nova demanda pode enviar um e-mail síncrono após releitura no status `Nova`. O adapter usa SMTP autenticado e STARTTLS quando habilitado. O destinatário é fixo por configuração de demonstração. O disparo no handler não exige `demo_mode`, de modo que configurar esse destinatário em ambiente real pode encaminhar título, projeto e solicitante ao endereço de teste. Falhas de entrega são registradas sem reverter a criação. A Central não alimenta SMTP e não há fila, retry durável ou confirmação de entrega institucional. [Disparo](../../../app/web/main.py#L376) · [Adapter](../../../app/infrastructure/notifications/smtp_adapter.py) · [Testes com SMTP falso](../../../tests/unit/test_demand_email_service.py)
- **Prazo difere de inatividade.** A projeção usa `due_date` para prazo próximo em até três dias e atraso após o vencimento, com dia de Cuiabá quando o fuso está disponível. A Visão Executiva usa `updated_on` e 30 dias como indicador gerencial. O detalhe calcula permanência em estados específicos e prazos a partir dos registros disponíveis. Não há evento de inatividade por etapa. A Sprint 23D registra ausência de SLA confiável para todas as etapas. A SEMA precisa definir evento que reinicia a contagem, calendário, pausa, limiar, destinatário e escalonamento. [Prazo](../../../app/web/services/notification_projection.py#L332) · [Indicador](../../../app/web/services/management_dashboard_service.py#L708) · [Saúde](../../../app/web/services/demand_health_service.py) · [Sprint 23D](../sprint23d_notifications.md)

## Plano incremental sujeito a autorização por etapa

| Prioridade | Frente | Critério de saída |
| --- | --- | --- |
| **P0** | Fechar autorização de leitura. Autorizar antes da renderização, negar em erro e aplicar escopo no acesso direto ao Project 360. Revisar leitores que usam conta técnica, inclusive acesso a issues e journals privados. | Testes de regressão com usuários de projetos distintos, dados privados, ID direto e falha transitória. Exercitar buscas, listas, detalhes, anexos, rastreabilidade e notificações. Preservar páginas e ações autorizadas. |
| **P0** | Tornar a baseline independente de configuração local. Configurar explicitamente identidade ou demo por cenário, congelar o relógio no teste do filtro e manter checks de segurança em modo real. | Ruff e pytest verdes em clone limpo sem `.env`. Escritas Redmine continuam opt-in. |
| **P0** | Preparar instalação reproduzível. Alinhar versão instalada, fixar dependências e imagem base, distribuir políticas PDS, alinhar comando de produção, proteger configuração local e documentar persistência e recuperação. | Instalar artefato limpo com checksum, ler YAML no ambiente final, executar smoke de health/RBAC e testar reinício e restore em ambiente isolado. Homologar proxy, TLS e conta técnica antes da exposição. |
| **P1** | Completar confiabilidade das notificações com base na projeção existente. Definir reprocessamento por cursor, janela de atraso, backoff, métricas e deduplicação durável. | Capturar mudanças feitas diretamente no Redmine sem visita ao portal, incluindo volume superior à primeira página, reinício e duplicidade. Validar fuso e fronteiras de prazo. |
| **P1** | Isolar destinatário SMTP de teste. Definir destinatários autorizados, TLS, segredo, latência, deduplicação e trilha. Implementar inatividade somente após aprovar política e escopo. | Testes com transporte falso e homologação em sandbox SMTP. Cenários de mudança de responsável, pausa, calendário, retomada e escalonamento aprovados pela SEMA. |
| **P1** | Reconciliar políticas PDS e Redmine. Exercitar jornadas, G1–G8, suspensão e retomada, autorização por papel, Agile e EA no ambiente piloto controlado. | Matriz validada pelo dono do processo, evidência de ponta a ponta em massa descartável autorizada, parecer de EA/Agent e decisão sobre anexos legados. |
| **P2** | Medir desempenho e ajustar consultas em pontos comprovados. Rever atualização síncrona de identidade, reuso de catálogos e custo das projeções. Alinhar documentação e rotulagem de demo. | Contagem de consultas e p95 por rota em volume representativo, sem perda de escopo ou regressão de UX. Atualizar runbooks e evidências de acessibilidade e navegação. |

A etapa de correção começa após autorização explícita. A ordem proposta é fechar os escapes de autorização e estabilizar os testes limpos em mudanças pequenas, seguidas pelo empacotamento e pelas homologações dependentes de infraestrutura.
