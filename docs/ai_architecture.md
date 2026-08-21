# Arquitetura de IA

O módulo `app.modules.ai` usa Ports & Adapters: `AiProvider` é a porta, `FakeProvider`
é o adaptador local e `AiService` orquestra sugestões a partir de `DemandSummary`.
`PromptBuilder` cria solicitações independentes de provider e os templates versionados
documentam os tipos de geração. Nesta Sprint não há rede, chaves ou API externa.

O roadmap prevê adapters explícitos para provedores externos em Sprint futura, mantendo
o mesmo contrato e a validação humana das sugestões.
