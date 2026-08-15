# RC1 — validação Redmine piloto

Data: 2026-08-15. Ambiente: Redmine piloto local. O relatório não contém API key,
cookies, e-mails, payloads completos ou conteúdo de demandas institucionais.

## Golden path controlado

Issue criada exclusivamente para teste: **#23** (`[RC1-TEST] Golden Path Workflow Validation Updated`).

| Operação | Resultado confirmado por releitura |
| --- | --- |
| Criação | Issue #23 criada no projeto piloto, tracker `Demanda` |
| Atualização | Assunto e descrição atualizados |
| Prioridade | `Alta` |
| Responsável | membro técnico do projeto piloto |
| Campo controlado | `Área Solicitante = Validacao RC1` |
| Comentário | journal adicional confirmado |
| Transição | `Nova` → `Em Triagem` |
| Histórico | 3 journals retornados após a transição |

## Gate e operação governada

Issue **#24** confirmou G1 e a transição `Nova` → `Em Triagem` pelo serviço PDS.
Na issue **#25**, a operação de cancelamento registrou o comentário governado, mas o
Redmine manteve o status `Nova`. A partir desse achado, o serviço passou a rejeitar
qualquer transição cuja releitura não confirme o status-alvo. A transição `Cancelada`
está pendente de permissão/matriz de workflow no Redmine piloto.

## Mapeamento PDS

Os aliases reais foram registrados em `configs/sema/pds_workflow.yaml`. Permanecem
sem status correspondente: Pronta para Implantação, Em Recebimento, Em Complementação,
Bloqueada, Suspensa e Duplicada. Esses estados não são liberados pelo GovFlow.

## Gates e operações governadas

G1–G8 foram implementados como avaliação de fontes reais. A aprovação automática não
ocorre quando a fonte está ausente (`UNKNOWN`) ou sem valor (`FAIL`). Operações que
dependem de statuses ainda ausentes permanecem pendentes de parametrização piloto.
