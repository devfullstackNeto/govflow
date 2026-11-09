# Etapa 04 · Notificações e monitoramento de inatividade

A baseline é o commit `e9254cd` da Etapa 03. O trabalho foi feito em uma cópia isolada a partir de um bundle local verificado. A Central já persistia leitura, deduplicava eventos de workflow e revalidava visibilidade. O envio demonstrativo usava um destino fixo. A lacuna era detectar inatividade sem abrir o portal e persistir entregas institucionais fora das requisições HTTP.

A Etapa 04 reutiliza a Central e o banco de notificações. Um processo independente consulta o Redmine em leitura, registra o aviso e a saída SMTP em uma única transação e revalida o destinatário antes de entregar. Os eventos anteriores da Central continuam com a projeção existente. O worker automatiza somente os avisos de inatividade.

## Inventário preservado

| Recurso da baseline | Localização |
| --- | --- |
| Projeção de eventos de workflow | `app/web/services/notification_projection.py` e `notification_service.py` |
| Sino, contador, filtros, histórico e leitura por usuário | `app/web/main.py`, `app/web/templates/layout/navbar.html`, `app/web/templates/notifications.html` e `app/web/services/notification_store.py` |
| Revalidação de visibilidade e permissões | `app/web/services/scoped_redmine_reader.py` e `notification_projection.py` |
| Composição de mensagens e envio no fluxo demonstrativo | `app/web/services/demand_email_service.py`, `app/infrastructure/notifications/smtp_adapter.py` e configurações de demonstração existentes |

## Rastreabilidade

| Requisito | Código | Teste e evidência | Pendência institucional |
| --- | --- | --- | --- |
| Detectar inatividade sem acesso ao portal | `app/cli.py`, `app/modules/monitoring/worker.py` | Ciclo autônomo com Redmine simulado e relógio controlado em `tests/functional/test_monitor_inactivity.py`. Execução isolada do comando com política desativada. | Provisionar supervisor, validar conta de varredura e medir tempo de ciclo com volume real. |
| Calendário e movimentação material | `app/modules/monitoring/policy.py` | Feriado, fim de semana, virada de data em Cuiabá, precedência, reabertura e descarte de alterações cosméticas. | Aprovar calendário, limites por fase e IDs de campos materiais no PDS. |
| Primeiro alerta, lembrete e escalonamento | `worker.py`, `store.py`, `app/web/services/notification_store.py` | Ciclo até escalonamento, deduplicação, encerramento, mudança de responsável ou projeto e item sem responsável. Captura da Central com aviso gerado pelo worker. | Validar papéis e destinatários com dados descartáveis no piloto. |
| Entregar por SMTP com escopo | `app/modules/monitoring/mail.py`, `worker.py` | `tests/unit/test_monitor_smtp.py` cobre STARTTLS, TLS implícito, domínio, falhas e aceitação. Regressão funcional de visibilidade, destinatário e retentativa. | Executar prova com relay, certificado, remetente e caixa autorizados. |
| Persistir fila e recuperação | `app/modules/monitoring/store.py` | SQLite local com reabertura do banco, disputa por job, recuperação anterior ao envio e interrupção após início do envio. | Exercitar backup/restauração e carga com a topologia institucional. |
| Auditar e administrar com autorização | `app/web/main.py`, `app/web/templates/monitor_admin.html` | Teste de escopo, papel e prévia pelo fluxo protegido pelo middleware de CSRF. Edge com fila, prévia e Central, usando identidades sintéticas. | Homologar perfis e aprovar retenção de eventos e auditoria. |

## Regras observadas

| Situação | Tratamento |
| --- | --- |
| Criação, transição oficial de status e alteração de campo expressamente configurado | Reiniciam a referência de movimentação quando identificadas no histórico visível. |
| Comentário simples, anexo isolado, visualização, nota privada e `updated_on` genérico | Ficam fora do relógio. Sem histórico verificável, a demanda fica fora do cálculo. |
| Encerrada, cancelada, rejeitada, duplicada ou marcada como fechada pelo Redmine | Ficam fora do monitoramento. Reabertura oficial pode iniciar novo episódio. |
| Suspensa ou bloqueada | Suspensa fica excluída por padrão. Bloqueada segue o prazo aplicável enquanto permanecer elegível no PDS. |
| Sem responsável | Por padrão registra pendência sem destinatário. A política pode escolher um gestor elegível no projeto. |
| Mudança de responsável, projeto, estado ou política | Invalida a entrega pendente do episódio anterior. Para o novo episódio, o relógio usa a movimentação material ou a ativação da política, prevalecendo a data mais recente. |
| SMTP aceito | O relay aceitou a mensagem. A entrega à caixa exige confirmação independente. |

## Evidências e pendências

- A suíte final registrou 446 aprovados, zero falhas, 4 ignorados e 85% de cobertura combinada. Houve um aviso de depreciação do TestClient/Starlette. Os quatro testes de escrita no Redmine real ficaram desativados. Ruff passou, a CLI validou 24 verificações, e o smoke HTTP retornou 200 para liveness, 503 para prontidão sem provider e 403 para acesso anônimo às duas rotas protegidas.
- O conjunto local de evidências inclui `pytest-release.txt`, `pytest-release.xml`, `ruff.txt`, `validate.txt`, `worker-smoke.txt`, `http-smoke.txt`, `browser.txt` e três capturas em `evidencias/`. As capturas usam Edge em loopback com dados sintéticos e transporte simulado.
- **P0 para ativação institucional**. Confirmar escopo e credenciais distintas do Redmine, certificar permissões e visibilidade por destinatário e validar a entrega controlada no relay. Aprovar calendário, prazos, campos materiais e regra de escalonamento antes de habilitar a política.
- **P1 para operação**. Medir latência da varredura paginada e dimensionar limites, configurar supervisão, alertas operacionais e exercitar restauração em ambiente isolado.
- **P2 para avaliação posterior**. Confirmar se a operação exige recibos de entrega ou relatórios históricos além do recorte do painel. A escolha de escalonamento usa o primeiro membro elegível no papel configurado.

O procedimento de instalação, teste do relay e recuperação está no [manual do worker](../operations/notification-worker.md).
