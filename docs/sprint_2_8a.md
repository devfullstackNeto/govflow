# Sprint 2.8A — Fechamento dos gaps pré-validação

## Backup e rollback

O snapshot local foi criado fora do versionamento em `.local-backups/`, contendo estado do
worktree, arquivos não rastreados, inspeção dos containers, hash SHA-256 e dump PostgreSQL
em formato custom. O dump foi validado com `pg_restore -l`.

Restauração local, quando autorizada:

```powershell
docker cp .local-backups/<snapshot>/redmine-postgres.dump redmine_postgres:/tmp/restore.dump
docker exec redmine_postgres pg_restore -U redmine -d redmine --clean --if-exists /tmp/restore.dump
```

Use somente no ambiente local e com o container Redmine parado ou em janela de manutenção.

## Correções realizadas

- O runtime agora resolve o tracker pelo nome institucional `Demanda`; uma configuração que
  aponta para `Tarefa` não é aceita como fallback silencioso.
- O `.env` local foi alinhado ao tracker `Demanda` descoberto no ambiente piloto.
- O modelo de `CustomField` passou a aceitar a representação `{value, label}` retornada pela
  API do Redmine para valores de lista.
- Os campos institucionais do Wizard foram confirmados na issue controlada `#17`.

## Checklists

Foram materializados 22 campos estruturados, todos restritos ao projeto e tracker piloto:

- 10 itens e 3 metadados para Validação Técnica (`VT`).
- 6 itens e 3 metadados para Homologação (`H`).

Cada item possui `Pendente`, `Conforme`, `Não conforme` ou `Não aplicável`. O detalhe do
GovFlow mostra `Checklist completo` ou `Checklist pendente` conforme os valores retornados.

## Gate

O Redmine padrão não oferece obrigatoriedade de campo por transição de status. Assim, o gate
adotado nesta Sprint é **revisão humana obrigatória**, exibida no GovFlow e registrada nos
campos. Nenhuma automação de mudança de status foi criada.

## RBAC e Agile

Consultas ao mecanismo oficial do Redmine confirmaram: Demandante não encerra; Executor não
homologa e pode encaminhar para validação; Validador pode devolver para correção; Homologador
pode implantar. O plugin Redmine Agile 1.6.13 e os módulos do projeto estão ativos. A
validação visual do board depende de login humano na interface local e permanece pendente.
