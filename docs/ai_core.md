# AI Core

O núcleo usa `AiService` para selecionar um provider registrado, montar prompts e
retornar `AiGenerationResult`. `AiProvider` é a porta abstrata e `ProviderRegistry`
começa com o `FakeProvider`. DTOs registram prompt, resumo, opções, uso, provider e
motivo de finalização. Não há HTTP, API Key ou modelo real nesta Sprint.

O roadmap prevê adapters de providers externos, tratamento de observabilidade e revisão
humana antes de qualquer sugestão ser aplicada.

## Fake AI Provider

O provider falso transforma `DemandSummary` localmente em história de usuário,
requisitos RF/RNF, critérios, testes, tarefas, riscos e resumo executivo. A saída é
determinística e não utiliza rede, chaves ou modelos externos.
