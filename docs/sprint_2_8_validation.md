# Sprint 2.8 — Validação integral do ciclo institucional

## Escopo e fonte da verdade

Os cenários foram executados exclusivamente no projeto local
`sema-governanca-demandas-piloto`. O Redmine permanece a fonte operacional da verdade;
o GovFlow somente cria a demanda e a consulta posteriormente.

## Matriz final

| Cenário | Demanda | Fluxo | Checklist | RBAC | Agile | GovFlow | Resultado |
|---|---:|---|---|---|---|---|---|
| DEMO-01 | #18 | Nova → Encerrada | VT e H completos | papéis autorizados | validado manualmente | detalhe e fluxo | OK |
| DEMO-02 | #19 | inclui Em Correção | VT e H completos | retorno pelo Validador | validado manualmente | retorno reconhecido | OK |
| DEMO-03 | #20 | Nova → Triagem → Rejeitada | não aplicável | Triagem autorizada | validado manualmente | status fechado | OK |
| DEMO-04 | #21 | Nova → Planejada → Cancelada | não aplicável | Gerente autorizado | validado manualmente | status fechado | OK |
| DEMO-05 | #22 | Nova preservada | pendente | Demandante bloqueado | não aplicável | detalhe disponível | OK |

O Redmine consolidou as alterações de cada cenário em um journal com detalhes de status.
O GovFlow lê esses journals em tempo real; não existe cache ou histórico fictício local.

## Evidências técnicas

- Tracker institucional `Demanda`, status inicial `Nova` e campos do Wizard confirmados na
  issue #17.
- #18: 9 mudanças de status; #19: 12, incluindo retorno para `Em Correção`.
- #20: 2 mudanças e justificativa de rejeição registrada em journal.
- #21: 5 mudanças e justificativa de cancelamento registrada em journal.
- #22: tentativa de Demandante para encerramento bloqueada pelo mecanismo oficial de workflow.
- Checklists: 10 itens técnicos e 6 itens de homologação, com responsável, data e observações.

## Gate adotado

O Redmine 6.1 padrão não bloqueia transições por obrigatoriedade de campo associada ao
status. O gate desta fase é uma revisão humana obrigatória, registrada nos checklists e
visível no detalhe do GovFlow. Não há automação de status pelo GovFlow.

## Agile

O acesso e a validação visual foram realizados manualmente por usuário autenticado, conforme
registro da Sprint 2.8A. O mapeamento explícito `status → coluna` não foi informado neste
registro; ele deve ser transcrito da evidência visual da reunião, sem inferência pelo GovFlow.

## Decisões institucionais pendentes

- Homologação, aceite, recebimento provisório, recebimento definitivo e encerramento
  contratual são etapas distintas?
- Quem tem autoridade formal para priorizar, homologar e autorizar implantação?
- Quais itens dos checklists são obrigatórios e quais admitem `Não aplicável`?
- Qual evidência documental é mandatória em validação técnica e homologação?
- O gate manual deve evoluir para plugin/hook institucional no Redmine?

## Evidências para a reunião de 13/08

1. Snapshot PostgreSQL e instrução de restauração da Sprint 2.8A.
2. Projeto piloto, tracker `Demanda`, papéis e matriz de transições no Redmine.
3. Issues #17 a #22, especialmente #18 e #19.
4. Central de Demandas e detalhes `/demands/18` e `/demands/19` no GovFlow.
5. Checklists completos nas issues #18 e #19.
6. Evidência de RBAC: Demandante bloqueado; Executor, Validador e Homologador autorizados
   apenas nas respectivas transições.
7. Evidência visual do board Agile, com o mapeamento status → coluna preenchido pela SEMA.
