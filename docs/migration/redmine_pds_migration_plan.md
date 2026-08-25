# Plano de migração por convergência Redmine SEMA + PDS 2.0

> Documento de planejamento pré-execução. A execução definitiva da Sprint 1 e
> suas evidências estão registradas em
> `docs/homologation/sprint1_redmine_consolidated.md`.

## Objetivo e limite desta versão

O produto final continuará sendo o Redmine atual do projeto, em PostgreSQL, com a
parametrização PDS 2.0 preservada. Este documento é um plano; nenhuma migração
definitiva foi executada.

```text
Redmine atual 6.1.2 + PDS 2.0
        + dados/estruturas SEMA validados
        = Redmine SEMA consolidado
```

## Princípios de execução

1. Nunca restaurar o dump diretamente no banco-alvo.
2. Nunca copiar integralmente `settings`, `tokens`, `auth_sources` ou secrets.
3. Preservar IDs históricos SEMA quando tecnicamente possível.
4. Remapear primeiro dados demo do alvo, não o histórico SEMA.
5. Manter status/trackers legados para leitura histórica.
6. Aplicar PDS 2.0 integralmente apenas às novas demandas após o cutover.
7. Exigir decisão humana para trabalho ativo ambíguo.
8. Registrar cada lote, mapa de IDs, contagens, erros e rollback.
9. Fazer toda escrita por scripts versionados e idempotentes, preferencialmente via
   modelos Rails; SQL direto apenas para operações em massa justificadas.

## Arquitetura de migração

```text
Dump MySQL 5.1 intacto
  -> restore temporário isolado
  -> upgrades Redmine sequenciais
  -> staging Redmine 6.1 compatível
  -> staging PostgreSQL
  -> transformações e mapas aprovados
  -> importador de convergência
  -> banco-alvo PostgreSQL atual
  -> releitura pelo Redmine
  -> validação pelo GovFlow
```

O staging nunca será fonte operacional e nunca receberá tráfego permanente do
GovFlow.

## Pré-requisitos bloqueantes

- aprovação desta análise e da matriz de mapeamento;
- backup lógico e físico do alvo, incluindo volumes `files` e plugins;
- diretório `files` do Redmine SEMA correspondente ao dump;
- inventário/backup dos 84 repositórios;
- janela de migração e data de corte;
- decisão sobre LDAP/AD, usuários bloqueados e contas locais;
- decisão sobre o campo `Login/Senha Teste`;
- confirmação dos dados demo a remover/remapear;
- ambiente staging com capacidade para banco, arquivos e índices;
- responsáveis SEMA para validar status, papéis e trabalho ativo.

Sem o diretório `files`, attachments podem ser inventariados, mas a migração não
pode ser declarada completa.

## Política de IDs

### Regra principal

Preservar IDs de projetos, issues, journals, attachments e relações da origem SEMA.
Isso mantém links, referências externas, histórico e rastreabilidade.

### Colisões atuais

O alvo usa IDs baixos para dados piloto. Antes da carga:

1. classificar cada registro do alvo como estrutural, técnico, demo ou real;
2. exportar e arquivar os registros demo;
3. se precisarem continuar, recriá-los em faixa reservada acima do máximo SEMA;
4. atualizar referências desses registros demo em transação controlada;
5. liberar a faixa histórica somente após validação referencial;
6. ajustar sequences PostgreSQL depois da migração.

Catálogos globais (status, trackers, roles, fields) usarão mapa origem→destino e não
preservarão ID automaticamente, pois o significado institucional é mais importante
que o identificador técnico. O mapa ficará persistido em tabela/artefato de auditoria.

## Política de objetos

| Objeto | Política |
| --- | --- |
| Projetos/subprojetos | preservar ID, identifier, hierarquia e status; resolver colisões do piloto |
| Usuários | preservar autoria por mapa; não copiar tokens/senhas externas; manter bloqueados bloqueados |
| Grupos | criar por nome estável e migrar vínculos após usuários |
| Papéis | mapear por decisão; manter papéis legados quando necessários ao histórico |
| Memberships | importar depois de projetos, usuários e papéis |
| Trackers/status | manter catálogos legados + PDS; não duplicar equivalentes aprovados |
| Workflows | preservar legado para projetos legados; PDS 42 transições para novas demandas |
| Custom fields | mesclar por chave semântica; quarentenar campos sensíveis |
| Prioridades | mapear por tabela aprovada; preservar valor original em auditoria |
| Categorias/versões | preservar escopo por projeto e IDs quando possível |
| Issues | preservar ID, timestamps, autor, responsável, relações e estado histórico |
| Journals/details | importar imutáveis após issues e usuários |
| Attachments | importar metadata + arquivo; validar tamanho/digest/existência |
| Watchers | importar após usuários/issues, removendo apenas duplicidade exata |
| Time entries | preservar data, horas, usuário, projeto, issue e atividade |
| Wiki/documentos/notícias | preservar hierarquia, versões e attachments |
| Repositórios | importar somente após validar caminho, tipo e acesso; nunca segredos |
| Settings/tokens | não migrar em bloco |

## Ordem de execução proposta

### Etapa 0 — Congelamento e backups

1. Definir cutover e congelar escrita no legado.
2. Recalcular hash do dump final e copiar o diretório `files`.
3. Gerar backup PostgreSQL do alvo e backup dos volumes.
4. Gerar snapshot lógico sanitizado dos catálogos PDS.
5. Provar restore dos dois backups em ambientes descartáveis.

### Etapa 1 — Upgrade da origem em staging

1. Restaurar MySQL 5.1 em ambiente isolado compatível.
2. Executar Redmine 3.0.0 e confirmar contagens.
3. Migrar sequencialmente por versões suportadas até 4.2, 5.1 e 6.1.
4. Em cada salto: backup, migrations, teste de modelo, contagens e rollback.
5. Resolver encoding e colisões de nomes sem alterar conteúdo histórico.

### Etapa 2 — Conversão para PostgreSQL staging

1. Criar Redmine 6.1.2 staging limpo em PostgreSQL 15.
2. Converter a origem já migrada usando ferramenta testada em cópia.
3. Comparar tabelas, colunas, counts, máximos de IDs e relações.
4. Executar `db:migrate` e validações do Redmine 6.1.2.
5. Não promover esse banco a alvo.

### Etapa 3 — Preparação do alvo

1. Colocar GovFlow e Redmine alvo em modo manutenção na janela aprovada.
2. Fazer novo backup consistente.
3. Arquivar/remapear somente dados demo autorizados.
4. Reconciliar catálogos PDS por nome/chave, comprovando idempotência.
5. Criar tabelas temporárias de mapa e auditoria em schema de migração.

### Etapa 4 — Catálogos e identidade

1. Importar/mapear usuários sem tokens, hashes desnecessários ou segredo LDAP.
2. Importar grupos.
3. Criar/mapear papéis legados e institucionais.
4. Importar projetos e hierarquia.
5. Importar memberships e member roles.
6. Reconciliar prioridades, trackers, status e custom fields.
7. Importar associações projeto–tracker/campo e regras de visibilidade.

### Etapa 5 — Dados operacionais

1. Categorias e versões.
2. Issues em lotes determinísticos por ID.
3. Relações pai/filho e issue relations.
4. Journals e journal details.
5. Watchers e queries autorizadas.
6. Time entries e atividades.
7. Wiki, documentos e notícias.
8. Attachments metadata e arquivos, validando digest/tamanho.
9. Repositórios somente após decisão específica.

### Etapa 6 — Workflow e política histórica

1. Manter issues encerradas no status legado original.
2. Manter issues abertas como legado até decisão/mapeamento aprovado.
3. Aplicar o PDS 2.0 a novas demandas a partir do cutover.
4. Aplicar mapeamentos ativos aprovados em lote explícito, com journal de migração
   somente quando exigido pela governança.
5. Nunca criar journal retroativo simulando decisão que não ocorreu.

### Etapa 7 — Validação

1. Recalcular todas as contagens e órfãos.
2. Validar amostras estratificadas por projeto, tracker, status e período.
3. Confirmar attachments e relações.
4. Rodar Redmine e consultar pela API.
5. Validar GovFlow em leitura: projetos, Central, detalhe, journals e paginação.
6. Só depois testar criação e comandos em issue controlada.
7. Validar G1–G8 e o Golden Path em demanda nova, não em histórico migrado.

## Idempotência

Cada importador deve:

- possuir chave natural e mapa de ID explícito;
- registrar `source_system`, `source_table`, `source_id`, `target_id`, checksum e lote;
- usar `find_or_initialize`/upsert somente quando a equivalência for aprovada;
- rejeitar conflito sem decisão em vez de sobrescrever;
- produzir plano (`--plan`) e aplicação (`--apply`) separados;
- permitir reexecução sem duplicação;
- validar counts antes de confirmar o lote.

## Rollback

### Antes do cutover

Descartar staging e restaurar apenas os ambientes temporários. O alvo permanece
inalterado.

### Durante a janela

1. Interromper o importador no primeiro erro não previsto.
2. Manter Redmine/GovFlow em manutenção.
3. Reverter o lote transacional quando possível.
4. Se qualquer catálogo global ou ID tiver sido promovido, restaurar integralmente
   o backup PostgreSQL e os volumes pré-cutover.
5. Confirmar hash/contagens do restore.
6. Reabrir o alvo somente após smoke test.

Não haverá rollback por “SQL corretivo” sobre histórico parcialmente migrado.

## Critérios de aceite da migração futura

- 175 projetos e 116 subprojetos reconciliados;
- 303 usuários e 15 grupos mapeados sem segredos expostos;
- 15.131 issues e 56.133 journals conciliados;
- 779 relações preservadas;
- 14.273 attachments conciliados com arquivos físicos;
- 13.197 issues fechadas imutáveis;
- 1.934 issues abertas classificadas ou explicitamente mantidas como legado;
- nenhuma chave órfã crítica;
- PDS 2.0 com 12 macroestados, 7 auxiliares, 42 transições e G1–G8 preservado;
- scripts idempotentes em duas execuções consecutivas;
- Redmine e GovFlow validados funcionalmente com dados reais;
- rollback ensaiado.

## Decisões requeridas antes de executar

| ID | Decisão | Responsável sugerido |
| --- | --- | --- |
| D01 | mapa final dos 51 status | SEMA/CSTI/Governança |
| D02 | tratamento das 1.934 issues abertas | donos dos projetos |
| D03 | mapa dos 35 papéis e segregação | SEMA/segurança |
| D04 | estratégia LDAP/AD e usuários bloqueados | infraestrutura/segurança |
| D05 | tratamento de Urgente/Imediata | governança PDS |
| D06 | quarentena de credenciais em custom fields | segurança/LGPD |
| D07 | classificação dos repositórios | CSTI |
| D08 | entrega do diretório `files` | operação Redmine SEMA |
| D09 | confirmação dos 42 itens demo do alvo | equipe GovFlow |
| D10 | data de corte e janela | gestão do projeto |

## STOP

As Fases 1–6 terminam neste plano. Nenhuma carga, alteração de catálogo, remoção de
demo ou migração definitiva está autorizada por este documento.
