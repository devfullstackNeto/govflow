# Sprint 1 — Redmine SEMA consolidado

## Resultado executivo

Em 25/08/2026, o banco operacional atual foi consolidado sobre o ambiente já
homologado, sem substituição do Redmine alvo e sem reconstrução do PDS 2.0.
O resultado permanece em Redmine 6.1.2.stable, PostgreSQL 15.17 e Redmine Agile
1.6.13.

**Classificação: PASS COM RESSALVA.**

A consolidação de banco, o boot do Redmine, a API e a leitura pelo GovFlow foram
aprovados. As ressalvas não impedem a demonstração institucional: os 14.273
binários de attachments não foram fornecidos; a inspeção automatizada em
navegador real não pôde ser concluída porque o controlador de navegador do
ambiente de execução não inicializou; LDAP, SCM e filtros salvos legados seguem
deliberadamente fora da carga operacional.

## Ambiente final

| Componente | Resultado |
| --- | --- |
| Redmine | 6.1.2.stable |
| PostgreSQL | 15.17 |
| Redmine Agile | 1.6.13, carregado pelo Rails |
| GovFlow | API disponível em `http://localhost:8080` |
| Fonte operacional | banco PostgreSQL atual consolidado |
| Fonte histórica | dump SEMA preservado, sem alteração |

## Arquitetura da migração

```text
dump SEMA imutável (Redmine 3.0 / MySQL)
  → staging isolado e upgrades sequenciais
  → PostgreSQL 15 staging
  → transformação sanitizada e mapa de IDs
  → importador de convergência por lotes
  → Redmine alvo existente 6.1.2 / PostgreSQL 15
  → validação Rails + API + GovFlow
```

O staging nunca foi promovido nem conectado como fonte operacional. O destino
continuou sendo o banco atual, com PDS 2.0, RC1 e plugin Agile já existentes.

## Backup e recuperação

Antes da primeira escrita foram gerados, em
`.local-backups/20260825_153530/`, os seguintes artefatos:

| Artefato | SHA-256 | Resultado |
| --- | --- | --- |
| `govflow_target_before.dump` | `3EE30A3457AFD16D56527850B7739207B9F82F0881600C4D1C4C0A27D2DD8A6B` | válido |
| `rc1_demo_dataset.dump` | `314D79C89A4BE67BE8C42792009301749040079C2F76E14EC8C447C61AC8AF8E` | válido |
| `pds_catalog_snapshot.dump` | `003F2783A104B4B0AC45D85ABFDECC86E2562AF5604742ECDFF1AF4DC7C9C197` | válido |
| `redmine_files_plugins_themes.tar.gz` | `5B1FA3BD8EBBF454D08B6B3FC6310F13529ED129F078EA79FFD1D516FEFB6B71` | válido |

O backup completo foi restaurado em ambiente descartável. A restauração
reproduziu 3 projetos, 42 issues, 93 journals, 25 status, 5 trackers, 10 papéis,
49 custom fields e 58 registros de workflow, além dos volumes atuais.

- **BACKUP: PASS**
- **RESTORE: PASS**

## Staging e upgrade da origem

O dump original, com 303.939.325 bytes e SHA-256
`3D3ECD...`, permaneceu intacto. A origem foi restaurada isoladamente e evoluída
com checkpoints entre as versões:

```text
Redmine 3.0 / MySQL
  → Redmine 3.4
  → Redmine 4.2
  → Redmine 5.1
  → Redmine 6.1.3 / MySQL
  → Redmine 6.1.3 / PostgreSQL 15 staging
```

Em todos os estágios permaneceram 175 projetos, 15.131 issues e 56.133
journals, sem órfãos críticos. Os checkpoints `sema_stage0` a `sema_stage5`
ficaram no diretório local de backup. O PostgreSQL staging foi usado somente
como fonte de convergência; não substituiu o alvo.

## Estratégia de convergência

- IDs históricos SEMA de projetos, issues, journals, attachments, relações e
  versões foram preservados.
- Os 3 projetos e 42 issues RC1 foram remapeados para uma faixa acima dos
  maiores IDs históricos, junto com suas referências.
- Os IDs dos catálogos PDS existentes foram preservados.
- Os 51 status, 32 trackers e papéis legados coexistem com os catálogos atuais;
  colisões de nome recebem identificação explícita de legado quando necessário.
- As cinco prioridades SEMA foram preservadas. O catálogo final também contém a
  prioridade `Média` preexistente no PDS, totalizando seis opções.
- Issues históricas não receberam journals artificiais nem conversão retroativa
  para o PDS.
- As 13.197 issues fechadas da origem mantêm o histórico legado.
- As 1.934 issues abertas da origem permanecem como legado ativo; a classificação
  de apresentação será concluída no GovFlow 1.0, na Sprint 2.

O importador versionado oferece `--plan` e `--apply`, exige confirmação explícita
e cria checkpoint após cada lote. A execução real usou os lotes `remap_rc1`,
`catalogs`, `identities`, `projects`, `project_content`, `issues`, `history`,
`ancillary`, `validate` e `cleanup`.

## Contagens finais

| Indicador | Resultado |
| --- | ---: |
| Projetos | 178 |
| Subprojetos | 116 |
| Usuários totais | 330 |
| Usuários humanos da origem | 303 |
| Grupos | 17 (15 SEMA + 2 preexistentes) |
| Memberships | 7.799 |
| Issues | 15.173 |
| Issues encerradas | 13.208 (13.197 SEMA + 11 RC1) |
| Issues abertas | 1.965 (1.934 SEMA + 31 RC1) |
| Journals | 56.226 |
| Journal details | 78.180 |
| Relações | 779 |
| Trackers | 37 |
| Status legados SEMA | 51 |
| Status PDS | 19 |
| Status auxiliares/baseline adicionais | 6 |
| Papéis | 43 |
| Custom fields | 116 (49 atuais + 67 legados seguros) |
| Versões | 707 |
| Attachment metadata | 14.273 |
| Repositórios SCM inventariados | 84 |
| Workflows | 91.627 registros após coexistência PDS + legado |
| Agile data | 6 |
| Checklists | 7 |

## Integridade e segurança

As validações pós-carga retornaram zero para:

- issues sem projeto;
- issues sem status;
- issues sem tracker;
- journals sem issue;
- journal details sem journal;
- valores do campo `Login/Senha Teste`;
- credenciais LDAP importadas;
- login/senha de repositórios importados;
- credenciais embutidas nas URLs de repositório.

O ID 49 existente no alvo é o campo institucional `Medição`; ele não corresponde
ao campo sensível legado. O campo `Login/Senha Teste`, seus valores, vínculos e
histórico foram excluídos da convergência. Tokens legados não foram importados.

Durante a auditoria pós-carga foi constatado que 84 registros de repositório
tinham os campos técnicos `login` e `password` preenchidos. Nenhum valor foi
exibido ou registrado. A transformação foi corrigida e os campos foram
sanitizados no banco final. Um novo checkpoint pós-sanitização foi criado com
SHA-256
`79DF3AA53DFAF2884FD223585636FD0580A5FC002B1D10FAFD2B0C8CE99598EC`.

## PDS 2.0 e legado

O snapshot original e o dry-run integral comprovaram que os IDs e os conteúdos
dos status, trackers, papéis, custom fields, prioridades e workflows PDS não
foram alterados. Permanecem disponíveis:

- 12 macroestados;
- 7 estados auxiliares;
- 19 estados PDS;
- 42 transições institucionais do tracker `Demanda`;
- G1–G8;
- campos, checklists e estruturas Agile preexistentes.

A validação final pelos modelos Rails confirmou 19/19 estados PDS, o tracker
`Demanda`, 42 transições distintas, oito papéis institucionais, cinco trackers
PDS e os 49 custom fields preexistentes. O `govflow doctor` confirmou G1–G8 e a
configuração declarativa consumida pelo GovFlow.

Os workflows legados não foram reduzidos às 42 transições PDS. PDS e legado
coexistem, e novas demandas continuam usando o tracker e o fluxo institucionais.

## Redmine e API

Após a consolidação:

- o container `redmine_app` iniciou normalmente;
- a raiz HTTP respondeu 200;
- o Rails reconheceu Redmine 6.1.2.stable e o plugin `redmine_agile` 1.6.13;
- o Rails leu 178 projetos, 15.173 issues e 56.226 journals;
- a API autenticada leu 100 projetos visíveis, 214 usuários visíveis, 1.940
  issues abertas visíveis, 37 trackers, 76 status, 6 prioridades e 116 custom
  fields;
- a issue histórica 42 foi relida com 16 journals;
- metadata de attachments foi preservada;
- a ausência de binário retornou HTTP 404, nunca erro 500;
- `govflow doctor` confirmou configuração, Python 3.13.1, Docker, Git, API,
  PDS 12/12, auxiliares 7/7 e Gates 8/8.

As contagens da API representam os recursos visíveis ao usuário da chave atual,
não o total administrativo do banco.

Também foram validadas, sem alteração de dados:

- página de login e página inicial em HTTP 200;
- projeto raiz visível e subprojeto visível em HTTP 200;
- memberships do subprojeto em HTTP 200;
- projeto piloto, categorias, versões e memberships em HTTP 200;
- issue fechada histórica ID 2 e issue aberta legada ID 1974 em HTTP 200;
- issue RC1 recente ID 16998 em HTTP 200;
- endpoints de usuários, papéis, trackers, status, prioridades e custom fields
  em HTTP 200.

Alguns projetos históricos devolvem 403 para a chave atual, conforme as
permissões do próprio Redmine. Isso comprova RBAC real e não perda de dados: os
mesmos registros foram lidos pelo Rails e estão íntegros no banco.

### Amostras legadas

As amostras foram registradas somente por IDs técnicos, sem subject, descrição,
nome de usuário ou valores de campos:

| Amostra | Evidência |
| --- | --- |
| Issue fechada histórica 2 | projeto/tracker/status/autor/responsável/timestamps presentes; 7 journals; custom value preservado |
| Issue aberta legada 1974 | projeto/tracker/status/autor/responsável/timestamps presentes; 7 journals; 6 custom values |
| Issue relacionada 60 | atributos centrais presentes; 29 journals; 4 custom values; 3 relações |
| Projeto raiz 1196 | `parent_id` vazio e leitura API 200 |
| Subprojeto 72 | pai presente e leitura API 200 |

Nenhum registro de amostra foi modificado.

## Redmine Agile

- Plugin: Redmine Agile 1.6.13, carregado pelo Rails.
- Rotas do board: carregadas, inclusive
  `/projects/:project_id/agile/board`.
- Projetos com módulo Agile: 3.
- Projetos sem módulo Agile: 175.
- Habilitados: `pds`, `projeto-sema` e
  `sema-governanca-demandas-piloto`.
- Acesso ao board sem sessão web redireciona para login (HTTP 302); não há 404 ou
  500. A conferência visual autenticada integra o checklist humano abaixo.

Recomendação de ativação seletiva para Sprint 2/3:

| Classe | Recomendação |
| --- | --- |
| A — desenvolvimento/software | candidato prioritário, após validar backlog, tracker e responsável do projeto |
| B — sustentação | habilitar apenas quando houver gestão visual contínua; preferir Kanban quando não houver sprint |
| C — administrativo | manter desabilitado salvo processo operacional explicitamente aprovado |
| D — histórico/arquivado | manter desabilitado |
| E — outros | decisão do dono do projeto com CSTI/Governança |

Não houve ativação em massa nesta rodada.

## Checklist de validação visual humana

Executar com um usuário autorizado, sem modificar issues históricas:

1. abrir `/login` e autenticar;
2. confirmar página inicial e seletor de projetos;
3. abrir um projeto raiz e navegar até um subprojeto;
4. consultar as issues 2, 1974 e 60;
5. conferir histórico/journals, relações e custom fields das amostras;
6. consultar membros, versões e categorias do projeto piloto;
7. abrir Administração e conferir usuários, grupos, papéis, trackers, status,
   prioridades e custom fields;
8. abrir o board Agile dos três projetos habilitados;
9. tentar um attachment sem binário e confirmar página 404 controlada;
10. não salvar nem alterar nenhum registro durante a conferência.

## Qualidade do repositório

| Validação | Resultado |
| --- | --- |
| `ruff check .` | PASS — zero erros |
| `pytest -q` | PASS — 187 passed, 1 skipped |
| Cobertura | 84% |
| `git diff --check` | PASS |
| Testes do importador | 5 passed |

O único teste ignorado é a integração opt-in que cria uma issue real; ele não foi
executado porque a Sprint 1 não exige nova escrita funcional no Redmine.

## Checkpoints e rollback

O diretório `.local-backups/20260825_153530/apply/` contém:

- `target_preapply_consolidation.dump`;
- checkpoints de remapeamento, catálogos, identidades, projetos, conteúdo de
  projeto, issues, histórico, entidades auxiliares e validação;
- `checkpoint_post_sanitization.dump` como estado final aprovado.

Rollback integral:

1. parar `redmine_app`;
2. restaurar `target_preapply_consolidation.dump` ou
   `govflow_target_before.dump` em banco vazio;
3. restaurar `redmine_files_plugins_themes.tar.gz` quando necessário;
4. conferir as contagens baseline 3/42/93;
5. iniciar Redmine e executar smoke test HTTP/API.

Não usar SQL corretivo parcial para rollback do histórico consolidado.

## Conflitos resolvidos

| Conflito | Quantidade | Tratamento |
| --- | ---: | --- |
| IDs de issue | 36 | dados RC1 remapeados; IDs SEMA preservados |
| IDs de projeto | 2 | projetos RC1 remapeados; IDs SEMA preservados |
| Identificadores de projeto | 0 | nenhuma colisão |
| Login real | 0 | nenhuma colisão |
| E-mail real | 0 | nenhuma colisão |
| Custom field sensível | 1 | campo e valores não migrados |
| Credenciais SCM | 84 | inventário mantido, credenciais removidas |

## Ressalvas e pendências controladas

1. **Attachments físicos:** os 14.273 metadados existem, mas os binários não
   foram fornecidos. Downloads ausentes retornam 404; a reconciliação por
   digest/tamanho pertence à Sprint 3 quando o diretório `files` chegar.
2. **Validação visual:** o acesso HTTP, o boot Rails e a API passaram. A automação
   de navegador do ambiente Codex falhou em duas tentativas antes de abrir a
   página; login, árvore, busca, filtros e board Agile devem receber a conferência
   humana breve descrita neste relatório.
3. **Filtros salvos legados:** queries serializam IDs de catálogos antigos e não
   foram importadas sem conversor semântico comprovado.
4. **SCM:** 84 repositórios foram inventariados sem credenciais; funcionamento de
   cada integração depende de decisão institucional posterior.
5. **LDAP/AD:** referências foram preservadas sem segredos; identidade real não
   bloqueia esta Sprint.
6. **Legado ativo:** as 1.934 issues abertas da origem continuam no status legado
   original. A UX `LEGADO SEMA` e a exclusão de Gates PDS serão entregues no
   GovFlow 1.0 da Sprint 2.

## Quadro obrigatório

```text
BACKUP: PASS
RESTORE: PASS
PROJETOS: 178
SUBPROJETOS: 116
USUÁRIOS: 330 totais; 303 humanos na origem
GRUPOS: 17 totais; 15 da origem
MEMBERSHIPS: 7.799
ISSUES: 15.173
ISSUES ENCERRADAS: 13.208
ISSUES ABERTAS: 1.965
JOURNALS: 56.226
RELATIONS: 779
TRACKERS: 37
STATUS LEGADOS: 51 SEMA + 6 baseline adicionais
STATUS PDS: 19
ROLES: 43
CUSTOM FIELDS: 116
VERSÕES: 707
ATTACHMENT METADATA: 14.273
PDS PRESERVADO: SIM
LEGADO PRESERVADO: SIM
ÓRFÃOS: 0 nos relacionamentos críticos validados
CONFLITOS: resolvidos por mapa; nenhum conflito não tratado
ROLLBACK: PASS — backup pré-aplicação e checkpoints por lote disponíveis
REDMINE VISUAL: PASS COM RESSALVA — HTTP/Rails aprovados; inspeção humana pendente
REDMINE API: PASS
AGILE: PASS COM RESSALVA — plugin/rotas/configuração aprovados; board visual pendente

CLASSIFICAÇÃO: PASS COM RESSALVA
```

## Próximo passo autorizado

A Sprint 1 está tecnicamente consolidada com as ressalvas registradas. Não foi
iniciada nenhuma alteração da Sprint 2 ou da Sprint 3. O próximo incremento deve
começar pela adaptação do GovFlow 1.0 aos volumes reais e pela distinção explícita
entre `LEGADO SEMA` e `PDS 2.0`.
