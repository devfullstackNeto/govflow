# Centro Inteligente de Registro de Demandas

O núcleo do Centro de Demandas usa DTOs para origem, necessidade, classificação e
resumo. `DemandWizardService` consolida as etapas em Markdown estruturado e o converte
para o `DemandInput` já aceito pelo caso de uso de criação.

Os DTOs de IA, requisitos, critérios de aceitação e tarefas são somente pontos de
extensão. Esta etapa não aciona IA, nem introduz integração externa adicional.

## Retorno por erro de validação

Quando o servidor rejeita identificadores ou a data, o formulário preserva os dados
submetidos. Um alerta acessível informa a correção necessária e cada campo inválido
recebe mensagem próxima, `aria-invalid` e `aria-describedby`. Com JavaScript, o wizard
abre a primeira etapa com erro e posiciona o foco no campo correspondente; sem
JavaScript, todas as etapas continuam disponíveis no HTML.

## Campos personalizados

Campos de issue são resolvidos por nome normalizado, sem IDs fixos. São suportados
`string`, `text` e listas com valor permitido. Dados sem campo compatível permanecem no
fallback estruturado da descrição; uma falha na consulta read-only não bloqueia a issue.

## Conclusão do fluxo

Após o POST bem-sucedido, o portal usa o `DemandSummary` já consolidado para exibir a
issue, a classificação e o link seguro para o Redmine. Falhas de escrita retornam uma
página amigável sem revelar payload, chaves ou detalhes internos.
