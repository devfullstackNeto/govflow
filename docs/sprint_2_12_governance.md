# Sprint 2.12 — Orquestração, Gates e Rastreabilidade

## Componentes

`app/modules/governance` concentra modelos imutáveis e cálculos sem escrita:

- `GovernanceSnapshot`: estado consolidado, responsabilidades, tarefas, evidências e próxima ação;
- `GovernanceGate`: `Liberado`, `Pendente`, `Bloqueado` ou `Requer decisão humana`;
- `PendingItem` e `Inconsistency`: diagnósticos com gravidade e ação recomendada;
- `TraceabilityCoverage`: percentual calculado como relações existentes/total, sem estimativas.

O GovFlow não altera status nem substitui decisões humanas. Journals do Redmine continuam
sendo o histórico oficial; a timeline GovFlow é complementar.

## Telas

- `/governance`: cockpit, indicadores e filtros por ID/assunto, gate, checklist e requisito;
- `/governance/gates`: gates com filtro preservado na URL;
- `/governance/inconsistencies`: inconsistências e gravidade;
- `/governance/traceability/DEM-SGLA-001`: matriz e cobertura explicada;
- `/reports/demands/DEM-SGLA-001/print`: HTML imprimível, explicitamente não oficial;
- `/demo/sema/full-cycle`: roteiro navegacional de 16 passos;
- `/projects/sema`: cockpit 360º do projeto.

## Indicadores e tempos

Os indicadores usam exclusivamente os perfis e vínculos declarados no Golden Path. Tempos
são rotulados como **Tempo observado**, nunca como SLA. Metas formais, regras de bloqueio e
transições automáticas dependem de decisão institucional futura da SEMA.

## Modos

`GOVFLOW_PRESENTATION_MODE=true` oculta Administração e IA experimental da navegação,
destaca o modo apresentação e não altera dados. Combine com `GOVFLOW_DEMO_MODE=true`.

## Limitações

A demonstração de governança usa o manifesto reproduzível da Sprint 2.11. A execução do
seed e a conferência dos dados persistidos exigem Redmine/Docker ativos. EA continua sendo um
provider de demonstração, sem comunicação com repositório Enterprise Architect real.
