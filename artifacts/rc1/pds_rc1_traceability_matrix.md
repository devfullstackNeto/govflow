# Matriz de rastreabilidade PDS — GovFlow RC1

Validação em 15/08/2026 no Redmine piloto local. Evidência principal: issue real
`#41`, `[RC1-DEMO] Demanda Institucional de Demonstração`, encerrada com 12 journals.

| Etapa | Status Redmine | Tela GovFlow | Papel | Gate | Evidência | Implementação |
|---|---|---|---|---|---|---|
| Registro | Nova | Nova Demanda / Detalhe | Demandante | G1 | Issue #41 e campos de origem | PASS |
| Triagem | Em Triagem | Detalhe / Meu Trabalho | Analista CSTI | G1 | Journal de triagem | PASS |
| Análise | Em Análise | Detalhe | Analista CSTI | G2 | Descrição e prioridade | PASS |
| Priorização | Priorizada | Detalhe / Governança | Gestor | G2 | Journal e prioridade | PASS |
| Planejamento | Planejada | Detalhe | Gestor | G3 | Responsável e critérios | PASS |
| Execução | Em Execução | Detalhe / Meu Trabalho | Executor | G4 | Journal controlado | PASS |
| Validação | Em Validação Técnica | Detalhe / Gate | Validador Técnico | G5 | Campo VT04 | PASS |
| Homologação | Em Homologação | Detalhe | Homologador | G6 | Aceite com ressalva e observação | PASS |
| Implantação | Pronta para Implantação | Detalhe | Homologador | G6 | Evidência de homologação | PASS |
| Produção | Implantada | Detalhe | Homologador | G7 | Evidência de implantação | PASS |
| Recebimento | Em Recebimento | Detalhe | Fiscal | G7 | Evidência de recebimento | PASS |
| Encerramento | Encerrada | Detalhe / Timeline | Fiscal | G8 | Parecer fiscal e journal final | PASS |

## Gates

| Gate | Resultado no cenário #41 | Fonte |
|---|---|---|
| G1 | PASS | origem, descrição e escopo |
| G2 | PASS | análise e prioridade |
| G3 | PASS | responsável e critérios de aceite |
| G4 | PASS | journal/evidência de execução |
| G5 | PASS | checklist/evidência de validação técnica |
| G6 | PASS | decisão e evidência de homologação |
| G7 | PASS | evidências de implantação e recebimento |
| G8 | PASS | parecer fiscal e encerramento |

Upload binário não foi usado como fonte de gate: **NOT_APPLICABLE na RC1** e previsto
para RC2. Nenhum PASS foi inferido desse mecanismo futuro.
