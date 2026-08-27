# Demonstração institucional SEMA — demanda controlada #17000

## Condições de segurança

- usar o commit homologado deste incremento e ambiente local controlado;
- executar `govflow doctor`, `ruff check .`, `pytest -q` e `git diff --check`;
- não criar outra demanda e não repetir transições;
- não avançar a `#17000` além de **Pronta para Implantação**;
- manter `GOVFLOW_DEMO_MODE=true` somente no ambiente autorizado;
- nunca expor API key, `.env`, payloads ou dados pessoais desnecessários.

## Roteiro de 15 a 20 minutos

1. Abrir o Dashboard e explicar que os indicadores vêm do Redmine.
2. Abrir a Central de Demandas e localizar a `#17000`.
3. Abrir o detalhe no GovFlow e confirmar Pronta para Implantação.
4. Mostrar Origem, Necessidade, classificação e Impacto percebido `Alto`.
5. Mostrar o fluxo concluído até Homologação e Implantação como etapa atual.
6. Mostrar VT01–VT10 (10/10) e H01–H06 (6/6).
7. Na aba Documentos, mostrar os oito tipos organizados por etapa.
8. Expandir Ficha de Registro: v2 VIGENTE e v1 SUBSTITUÍDA.
9. Abrir Visualizar e Imprimir e, depois, o mesmo attachment no Redmine.
10. Expandir Evidências e anexos externos e mostrar o TXT separado dos PDFs.
11. Abrir Histórico e percorrer os journals de Triagem a Homologação.
12. Explicar que a criação está em `created_on`; não há journal retroativo fictício.
13. Mostrar que G5 foi atendido e que G6 só protege a ação futura de deploy.
14. Abrir o Redmine na mesma issue para confirmar status, anexos e journal.
15. Encerrar no diagnóstico, declarando as limitações externas com transparência.

## Mensagens institucionais

- “O Redmine é a fonte operacional de verdade.”
- “O PDS 2.0 governa o ciclo da demanda.”
- “O GovFlow organiza, valida e apresenta a trilha institucional.”
- “Documentos anteriores não são apagados; tornam-se versões substituídas.”
- “G6 não bloqueia a homologação: ele protege a implantação futura.”
- “Enterprise Architect só deve ser apresentado como real quando o health check confirmar.”

## Pontos de comprovação

| Evidência | Valor esperado |
|---|---|
| Demanda | #17000 |
| Status | Pronta para Implantação |
| Documentos do processo | 8 tipos |
| PDFs anexados | 9 arquivos (Ficha v1/v2 + sete documentos) |
| Evidência externa | 1 TXT |
| Attachments totais | 10 |
| Journals após correção transparente | 30 |
| Validação técnica | 10/10 |
| Homologação | 6/6 |
| Versionamento | v1 SUBSTITUÍDA; v2 VIGENTE |

## Plano de contingência

Se o Redmine estiver indisponível, mostrar `/environment` e interromper a parte real.
Não usar mock, screenshot antigo ou dado inventado como evidência atual. Se o EA/Agent
não estiver configurado, apresentar `NÃO CONFIGURADO` ou `INDISPONÍVEL`; nunca ocultar
essa limitação.
