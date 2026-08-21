# RC1 Incremento 3A — Evidências de parametrização PDS 2.0

Data da execução: 15/08/2026  
Ambiente: Redmine local de homologação, container `redmine_app`  
Projeto piloto: `sema-governanca-demandas-piloto` (ID 3)

## Escopo e segurança

- A configuração foi aplicada somente ao ambiente e projeto piloto acima.
- Nenhuma API key, senha ou credencial foi alterada ou registrada.
- O snapshot lógico prévio está em `redmine_before_pds20.json`; ele não contém segredos.
- A aplicação é idempotente: a mesma especificação reconcilia os objetos por nome e não remove estados, trackers ou campos existentes.
- A única remoção controlada é de transições do tracker primário (`Demanda`) para os papéis declarados, antes de recriar a matriz declarada.

## Mecanismo utilizado

Fonte declarativa: `configs/sema/pilot/pds20_parametrization.yaml`.

Aplicação controlada: `scripts/apply_redmine_pds20_pilot.rb`, executada por Rails Runner no container alvo. O script criou ou reconciliou estados, trackers, campos e transições; não alterou autenticação, plugins, usuários ou credenciais.

## Resultado de configuração

| Recurso | Antes | Depois |
| --- | ---: | ---: |
| Estados globais | 19 | 25 |
| Trackers do projeto piloto | 2 | 5 |
| Campos personalizados globais | 37 | 45 |
| Transições do tracker Demanda | 23 | 47 |

Trackers associados ao projeto: `Demanda`, `Requisito`, `História de Usuário`, `Tarefa` e `Defeito`.

O diagnóstico GovFlow identificou 12/12 macroestados e 7/7 estados auxiliares mapeados na configuração institucional. Os gates declarados continuam 8/8 reconhecidos pelo diagnóstico; esta métrica não substitui evidência humana de aprovação para cada gate.

## Matriz de workflow materializada

Os papéis institucionais foram mapeados para os papéis Redmine existentes:

| Papel institucional | Papel Redmine aplicado |
| --- | --- |
| Demandante | Demandante |
| Gestor do Negócio | Gerente |
| Analista CSTI | Analista Técnico |
| Executor / Fábrica | Executor e Fábrica |
| Validador Técnico | Validador Técnico |
| Homologador | Homologador |
| Fiscal | Fiscal |
| Governança | Gerente |

O administrador é uma permissão global do Redmine, não um papel de projeto adicionado à matriz de transições.

## Evidências de fluxo real

Todas as issues abaixo foram criadas exclusivamente para teste, com prefixo `[RC1-TEST]`, no projeto piloto. Após cada `PUT /issues/{id}.json`, a issue foi reconsultada pela API Redmine para confirmar o status persistido.

| Cenário | Issue | Resultado confirmado |
| --- | ---: | --- |
| Caminho dourado | #26 | Nova → Em Triagem → Em Análise → Priorizada → Planejada → Em Execução → Em Validação Técnica → Em Homologação → Pronta para Implantação → Implantada → Em Recebimento → Encerrada |
| Complementação | #27 | Nova → Em Complementação → Em Triagem |
| Cancelamento | #30 | Nova → Cancelada |
| Duplicação | #31 | Nova → Em Triagem → Duplicada |
| Reabertura | #32 | Nova → Encerrada → Em Triagem |
| Correção | #33 | Nova → Em Triagem → Em Análise → Priorizada → Planejada → Em Execução → Em Correção → Em Execução |
| Bloqueio | #34 | Nova → Em Triagem → Em Análise → Priorizada → Planejada → Em Execução → Bloqueada → Em Execução |

As tentativas iniciais #28 e #29 de saltar diretamente de Nova para Execução foram rejeitadas pelo workflow, comportamento esperado. Elas foram mantidas como evidência de que o fluxo não aceita saltos não declarados.

## Limitações e pendências honestas

- Os fluxos foram exercitados com a credencial configurada existente. A segregação efetiva por persona requer execução complementar com contas distintas, sem alteração de credenciais pelo GovFlow.
- O script não oferece rollback automático para estados, trackers e campos globais, pois removê-los poderia afetar dados existentes. O rollback de workflow é possível pela restauração controlada da matriz anterior a partir do snapshot e requer aprovação operacional.
- `config plan`/`config apply` ainda não estão expostos como comandos públicos da CLI; nesta execução, a especificação YAML e o Rails Runner constituem o plano e a aplicação controlada do piloto.
