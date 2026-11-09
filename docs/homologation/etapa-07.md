# Etapa 07 · Continuidade operacional

A referência inicial é `38ae76b`. O bundle verificado preserva a Etapa 06. O checkout principal e a infraestrutura institucional foram mantidos separados do ensaio.

## Topologia suportada

```mermaid
flowchart LR
    U[Navegador] --> P[Proxy TLS e IdP]
    P --> W[FastAPI em processos no mesmo host]
    W --> R[Redmine e anexos oficiais]
    W --> E[Agent EA Windows]
    W --> S[(SQLite local)]
    W --> D[Rascunhos JSON locais]
    M[Worker monitor supervisionado] --> S
    M --> R
    M --> T[Relay SMTP]
    B[Backup verificado] --> S
    B --> D
```

| Componente | Estado e dependências | Operação |
| --- | --- | --- |
| FastAPI e proxy | Identidade e CSRF validados a cada fronteira. Sessão autenticada por segredo compartilhado. Cache de catálogo e diagnósticos em memória são locais. | Processos no mesmo host, com o mesmo diretório persistente e configuração. O proxy termina TLS. |
| Notificações SQLite | Projeção, leituras, políticas, observações, cursores, heartbeat, eventos, fila e tentativas. Índices de destinatário, episódio e vencimento. | Espera de cinco segundos em escrita. Transações curtas e reservas com token. Migração aditiva do campo de atividade serializada. |
| Operações SQLite | Reservas de criação, comandos e resultados confirmados. As duas rotas usam a mesma configuração de caminho. | Espera de dez segundos para submissões e dois para comandos. Reservas incertas persistem após reinício. |
| Rascunhos JSON | Escrita com arquivo temporário, sincronização e troca atômica. SQLite auxiliar coordena a mutação entre processos. | Inclua o JSON no backup. O banco de lock pode ser recriado. Utilize ACL do serviço sobre diretório, arquivos e temporários. |
| Worker | Scheduler embutido no comando `govflow monitor`. A fila continua fora do servidor web. | Reinício supervisionado. SIGTERM e SIGINT interrompem entre unidades de trabalho. Uma chamada externa em andamento pode consumir seu timeout. Três falhas de persistência consecutivas encerram a execução contínua com erro. |
| Integrações | Redmine guarda o estado oficial e os anexos. EA usa o Agent Windows. SMTP entrega por relay. | URLs, certificados, credenciais e contas técnicas pertencem ao ambiente. O circuito do EA permanece por processo. |

SQLite é suportado em disco local com todos os processos no mesmo host. A etapa mantém o modo de journal existente e o SQLite padrão usa rollback journal em bases novas. O backup usa a API SQLite em ambos os modos. A integridade referencial é verificada no backup e na restauração. A aplicação ainda não oferece migração de armazenamento para múltiplos hosts. Se houver necessidade de distribuição, medir contenção primeiro e planejar migração transacional de reservas, fila e rascunhos, com ensaio de equivalência e rollback.

## Falhas e recuperação

| Evento | Resposta e evidência |
| --- | --- |
| Processo vivo com configuração ou dependência indisponível | `/health/live` não lê configuração. `/health/ready` verifica os bancos institucionais em leitura e faz uma única consulta limitada ao Redmine com timeout de três segundos. |
| Worker ausente, banco indisponível ou fila atrasada | `/health/worker` expõe somente estado operacional. Retorna 503 para `not_initialized`, `stale`, `backlog` e `unavailable`. Retorna 200 para `up`, `disabled` e `not_configured`. Ajuste `GOVFLOW_MONITOR_STALE_SECONDS` e `GOVFLOW_MONITOR_BACKLOG_SECONDS` segundo o piloto. |
| Falha durante a reserva de envio | O lease anterior à transmissão pode ser recuperado. Uma interrupção após iniciar a transmissão resulta em `uncertain`, sem reenvio automático. O estado e a tentativa sobrevivem à retenção automática para conferência. |
| Responsável, política ou permissão mudou | O monitor relê o Redmine antes de transmitir. Os testes preservam bloqueio ou cancelamento por estado, atribuição, revogação ou indisponibilidade. |
| Duas mutações GovFlow ou reinício | Reservas locais persistem e impedem repetição enquanto pendentes. Alterações nativas do Redmine ainda podem ocorrer entre a releitura e o PUT. Compare journals e efeitos oficiais antes de liberar ou repetir uma ação. |
| Falha de dependência externa | Timeout e erros conhecidos passam por tratamento de contrato. GET pode ser repetido de forma limitada. Escritas de resultado incerto permanecem para conferência. |
| Backup incompleto ou adulterado | Manifesto ausente, hash divergente ou integridade inválida impedem restauração. O destino precisa ser um diretório novo. |

Os logs do portal registram nome da rota, código, duração e correlação. O worker registra inicialização, parada e falha de persistência por classe. O proxy e o supervisor devem reter logs por política aprovada, com acesso por função e rotação. URLs completas, parâmetros, payloads e cabeçalhos de autenticação ficam fora desses registros da aplicação. Configure o log de acesso do servidor e do proxy separadamente para evitar query strings sensíveis.

## Backup, supervisão e segurança

O procedimento de backup local, restauração e conferência está em [backup e recuperação](../operations/backup_restore.md). A recuperação de SMTP incerto e o comando do supervisor estão no [manual do worker](../operations/notification-worker.md). Logs e configuração de release seguem a retenção e o backup da plataforma. O cofre é a fonte dos segredos. O banco e os anexos do Redmine, assim como o repositório do EA, têm procedimento próprio.

- Verificar volume local, permissões e espaço. Manter a topologia de um host e ensaiar restauração com configuração isolada antes de promover o backup.
- Validar TLS, proxy, sessões, CSRF, autorizações por recurso e limites de upload. Rodar a auditoria de dependências no ambiente instalado e revisar avisos antes da liberação.
- Configurar reinício em falha para web e worker. Use `/health/live` para detectar processo indisponível, `/health/ready` para tráfego e `/health/worker` para alertar sobre a fila e o worker. Evite reiniciar apenas por acúmulo de fila.
- Aprovar RPO, RTO, rotação, retenção e limites de concorrência com a SEMA. Medições sintéticas servem de referência técnica.

## Evidências de carga, recuperação e auditoria

O ensaio Windows usou um processo Uvicorn em loopback, 12 CPUs lógicas, um projeto sintético de 501 demandas e serviços externos simulados. Cada nível fez 100 GETs distribuídos entre Visão Executiva, Portfólio, Project 360, Meu Trabalho, Central, Kanban e detalhe da demanda. O critério do ensaio foi zero falhas e respostas dentro do timeout de 25 segundos. A identidade foi injetada nesse ensaio. A fronteira proxy, RBAC e revogação têm testes separados. A amostra pode ser repetida com `scripts/operations/load_smoke.py` e o servidor sintético da área de evidências.

| Usuários virtuais | p50 ms | p95 ms | p99 ms | req/s | Erros |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 10 | 845 | 7.425 | 9.619 | 5,84 | 0 |
| 25 | 2.704 | 13.674 | 16.039 | 6,12 | 0 |
| 50 | 4.693 | 14.014 | 14.234 | 6,98 | 0 |
| 100 | 7.177 | 11.680 | 11.794 | 8,39 | 0 |

O processo web acumulou 22,94 segundos de CPU durante o ensaio. O pico do conjunto de trabalho foi 110,34 MiB. A agregação separada computou 15 mil demandas em 178 projetos com 178 páginas e 1,64 s de tempo local. O ensaio HTTP não mede a latência do Redmine institucional, do proxy ou do relay. O p95 observado justifica medir capacidade antes de definir limites de tráfego para a SEMA.

O exercício Windows copiou três arquivos e restaurou o conjunto em aproximadamente 0,021 s. Validou hashes, integridade, política, tentativa SMTP incerta, reserva de comando e submissão, e acesso ao rascunho pelo proprietário. Também recusou destino existente e uma cópia adulterada. O tempo mede a operação local com arquivos sintéticos pequenos. A reabertura por dois processos e a concorrência de rascunhos foram ensaiadas separadamente.

Em 9 de novembro de 2026, o pip-audit registrou 55 avisos, incluindo entradas repetidas, em quatro pacotes da virtualenv anterior. A revisão ajustou certifi, Pillow e pytest e usou pip 26.3 na instalação isolada. A auditoria da virtualenv completa registrou zero avisos conhecidos nos pacotes consultados. O pacote GovFlow local não consta no PyPI e foi ignorado pela ferramenta. Essa consulta tem escopo de dependências Python, sem análise de CVEs do sistema, Redmine ou Agent EA. [pip-audit e fonte PyPI](https://github.com/pypa/pip-audit)

Na área de evidências, consulte `load.txt`, `load-resources.txt`, `scale.txt`, `recovery.txt`, `dependency-audit.json`, `dependency-audit-certified.json`, `browser.txt` e as capturas. Os testes de escrita no Redmine institucional permaneceram desativados.

No Ubuntu em WSL, Python 3.14.4 executou a parada SIGTERM, o reinício do monitor, os comandos de backup e restauração e a reabertura da reserva e do rascunho restaurados. O smoke retornou liveness 200, readiness 503 sem Redmine e worker 200 com a política desativada. O ensaio usa sinais diretamente. Instalação como unidade systemd, TLS institucional, relay, Agent EA e volume de produção seguem pendentes. Consulte `linux-certified.txt`.

A suíte Windows com dependências auditadas registrou 466 aprovados, zero falhas e quatro ignorados. A cobertura combinada foi 84%, ante 85% na referência anterior. Houve um aviso de depreciação do TestClient. Ruff, as 24 verificações CLI, o smoke HTTP e o Edge em loopback passaram. Consulte `pytest-release.txt` e `pytest-release.xml`.
