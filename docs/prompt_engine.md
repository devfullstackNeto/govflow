# Prompt Engine

O fluxo é `PromptContext → PromptRegistry → PromptBuilder → PromptResult`. O contexto
deriva variáveis de `DemandSummary`; o registry mantém templates versionados e o render
substitui apenas placeholders `{{variavel}}`, sem Jinja ou dependências externas.

Os templates iniciais cobrem user story, requisitos, aceitação, tarefas, testes, riscos
e resumo. A estimativa de tokens é aproximada por caracteres. Providers e chamadas HTTP
continuam fora do escopo; uma integração futura consumirá `PromptResult`.
