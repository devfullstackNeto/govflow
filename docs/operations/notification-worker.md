# Operação do worker de inatividade

Instale o GovFlow com as dependências do projeto, incluindo `tzdata` em plataformas sem base IANA. Execute o portal e o worker a partir da raiz da instalação. Use o mesmo caminho absoluto de SQLite local para ambos e mantenha o arquivo e o diretório graváveis apenas pelas contas de serviço e de backup autorizadas. Use um único host para esse banco.

| Variável | Valor esperado |
| --- | --- |
| `GOVFLOW_NOTIFICATION_STORE_PATH` | Caminho persistente compartilhado. O padrão relativo é `.govflow/notifications.sqlite3`. |
| `GOVFLOW_REDMINE_URL` | URL HTTPS do Redmine autorizado. |
| `GOVFLOW_MONITOR_PROJECT_IDS` | IDs positivos e explícitos dos projetos, separados por vírgula. |
| `GOVFLOW_MONITOR_SCAN_KEY` | Segredo da conta técnica de leitura nos projetos do piloto. |
| `GOVFLOW_REDMINE_API_KEY` | Segredo distinto para diretório, membros e verificação de visibilidade. A operação de troca de usuário via API do Redmine exige conta administradora. Restrinja o acesso à credencial e valide o fluxo em homologação. |
| `GOVFLOW_DEMO_MODE`, `GOVFLOW_PRESENTATION_MODE` | Ambos desativados para o worker institucional. |
| `GOVFLOW_PUBLIC_ORIGIN` | Origem pública HTTPS do portal autenticado, sem caminho. |
| `GOVFLOW_MONITOR_MAIL_ENABLED`, `GOVFLOW_SMTP_ENABLED` | O primeiro é desativado por padrão. Ambos precisam estar ativos para o SMTP institucional. |
| `GOVFLOW_MONITOR_MAIL_DOMAINS` | Domínios exatos das caixas institucionais, separados por vírgula. |
| `GOVFLOW_SMTP_HOST`, `GOVFLOW_SMTP_PORT`, `GOVFLOW_SMTP_FROM`, `GOVFLOW_SMTP_TIMEOUT` | Relay, porta, remetente aprovado e timeout de até 30 segundos. |
| `GOVFLOW_MONITOR_SMTP_MODE` | `starttls` por padrão ou `tls` para TLS implícito. O certificado é verificado com a cadeia de confiança do host. |
| `GOVFLOW_SMTP_USER`, `GOVFLOW_SMTP_PASSWORD` | Par de autenticação do relay, quando exigido. |

Injete os segredos pelo mecanismo de serviço da instituição. O SMTP institucional obtém o endereço do perfil Redmine ativo, após validar domínio, vínculo, papel e visibilidade. A Central preserva as verificações de escopo já existentes. Consulte a [API oficial do Redmine](https://www.redmine.org/projects/redmine/wiki/Rest_api/).

## Configurar e iniciar

1. Valide a configuração do GovFlow com `govflow validate` e faça backup do SQLite. Em **Administração → Monitor de inatividade**, entre com um perfil que administre todo o escopo configurado. Abra **Prévia** para validar a edição. Salvar cria uma versão auditada, encerra os episódios anteriores e recalcula os prazos a partir da ativação para evitar alertas retroativos. O painel limita o histórico exibido e revalida a visibilidade do operador.
2. Homologue o canal interno primeiro. No editor, preserve o JSON existente e ajuste os campos aprovados. Exemplo de política para um piloto com envio desligado:

   ```json
   {
     "enabled": true,
     "first_days": 3,
     "repeat_days": 2,
     "timezone": "America/Cuiaba",
     "business_days": true,
     "holidays": [],
     "schedule_after": "08:00:00",
     "interval_minutes": 30,
     "internal": true,
     "email": false
   }
   ```

   Preencha os feriados aprovados em formato ISO e os IDs de campos materiais em `relevant_field_ids`. Os limites padrão são 100 demandas por varredura, 20 avisos por ciclo, 3 por destinatário ao dia, 4 por episódio e 180 dias de retenção do monitor. A precedência é global, fase/estado, projeto e projeto combinado com fase/estado. `escalation_after` habilita o escalonamento após o número definido de ocorrências com o responsável. A opção `unassigned=manager` permite encaminhar demandas sem responsável para um gestor elegível.
3. Execute `govflow monitor --once` para um ciclo respeitando a política. Para execução contínua, configure o supervisor institucional com `govflow monitor --poll-seconds 30`, reinício em falha, diretório de trabalho na raiz e saída de serviço coletada. O intervalo da política regula a varredura no fuso local. O worker também processa a fila existente a cada ciclo quando habilitado.
4. Em `GOVFLOW_ENVIRONMENT=homologation`, fora de demo, teste o relay com `govflow smtp-probe --recipient caixa-de-teste@dominio-aprovado`, usando exclusivamente a caixa autorizada. Verifique resposta do relay e recebimento na caixa. Depois de homologar, ative `email` na política do piloto e acompanhe os primeiros eventos com demandas descartáveis.

## Recuperar e auditar

- `queued` aguarda tentativa, `leased` foi reservado para validação e `sending` marca o início da fase de envio. Falhas transitórias com rejeição conhecida voltam à fila com atraso e limite de tentativas.
- `blocked` indica que faltam condições de entrega. `cancelled` indica que o episódio, a política ou a visibilidade deixaram de autorizar a entrega. `dead` encerra a entrega após falha definitiva ou esgotamento das tentativas.
- `accepted` significa aceitação SMTP. `uncertain` indica que o processo perdeu a confirmação após iniciar o envio. Consulte o relay e a caixa autorizada para reconciliar a ocorrência. O worker evita reenviar automaticamente resultados incertos. [RFC 5321](https://www.rfc-editor.org/rfc/rfc5321)
- Use a API de backup online do SQLite ou pare portal e worker para obter uma cópia consistente. Valide a cópia isolada antes de qualquer restauração. A restauração retorna também a fila e o histórico ao ponto do backup. Antes de retomar o SMTP, reconcilie com o relay as entregas posteriores a esse ponto. [API de backup do SQLite](https://www.sqlite.org/backup.html)

## Supervisão e conferência

Configure o supervisor para iniciar o worker na raiz da instalação com os mesmos caminhos persistentes da web. Um serviço systemd pode usar `Type=simple`, `ExecStart=/opt/govflow/venv/bin/govflow monitor --poll-seconds 15`, `Restart=on-failure` e `RestartSec=10s`. Use uma conta sem privilégios administrativos. Envie SIGTERM e reserve tempo para a chamada em andamento terminar. O ajuste de `TimeoutStopSec` depende dos timeouts efetivos do Redmine e do SMTP. O ensaio Linux exercita o sinal diretamente.

Para o processo web no mesmo host do proxy, use `ExecStart=/opt/govflow/venv/bin/govflow web`. Esse comando abre `127.0.0.1:8000`, configura o logger da aplicação e desativa o log bruto de acesso do Uvicorn. Defina `WorkingDirectory` na raiz da instalação e injete a configuração por ambiente, incluindo `GOVFLOW_CONFIG_FILE` quando aplicável. A política institucional deve determinar rotação, retenção e acesso aos logs.

Use `/health/worker` para alertar sobre heartbeat e atraso de fila. A política desativada é um estado esperado. Um atraso pode refletir falha externa ou retentativa planejada. Consulte a visão administrativa e os logs antes de reiniciar.

Com `GOVFLOW_MONITOR_MAIL_ENABLED=false`, o worker pode continuar observando demandas e deixa a fila SMTP pendente. Mantenha o processo parado durante a conferência de uma restauração para evitar alterações na projeção até a revisão dos dados.

Para conferir um resultado incerto, registre o ID do evento, horário, tentativas e resposta no relay. Use a chave do evento para localizar o identificador da mensagem. Se o relay confirmar aceitação, registre a conclusão operacional e preserve a evidência. Se o relay confirmar rejeição, faça um novo envio apenas por procedimento autorizado, após confirmar destinatário e permissão atuais. Mantenha a ocorrência incerta quando o relay não confirmar o resultado. O worker conserva a ocorrência e suas tentativas além da retenção normal.
