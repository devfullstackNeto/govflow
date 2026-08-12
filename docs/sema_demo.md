# Demonstração SEMA — Golden Path

O cenário usa apenas dados fictícios marcados com `[GOVFLOW_DEMO_SEMA]` e o projeto
`sema-governanca-desenvolvimento`. Ative `GOVFLOW_DEMO_MODE=true` para exibir o badge
**Ambiente de Demonstração** no portal.

## Preparar

Copie `configs/sema/demo/golden_path.yaml` e `scripts/seed_sema_demo.rb` para o container
Redmine e execute:

```text
bundle exec rails runner scripts/seed_sema_demo.rb -- configs/sema/demo/golden_path.yaml
```

O seed usa chaves naturais para projeto, usuários, demandas, tarefas, versão e workflow;
reexecuções atualizam o cenário sem duplicá-lo. A primeira execução cria o histórico
completo da demanda principal. Acesse `/demo/sema` para o roteiro integrado.

## Reset restrito

O reset recusa projetos sem o marcador demo e exige confirmação literal:

```text
CONFIRM_SEMA_DEMO_RESET=sema-governanca-desenvolvimento bundle exec rails runner scripts/reset_sema_demo.rb
```

Ele remove somente o projeto marcado e os usuários `demo.*@demo.invalid`. Status, trackers
e papéis compartilhados não são removidos. Revise backups e execute apenas no ambiente local.

## Limites

Os artefatos de engenharia pertencem ao provider local de demonstração. Não existe
comunicação com um repositório Enterprise Architect real. O plugin Agile apresenta as
issues vinculadas à versão `Sprint Demonstração SEMA`, conforme o mapeamento suportado
pelo Redmine instalado.
