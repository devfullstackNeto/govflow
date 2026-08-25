# Inventário do dump Redmine SEMA

## Escopo e cadeia de custódia

Este inventário cobre exclusivamente o arquivo
`redminedb_timbore_backup_20260817.sql`, usado como fonte de leitura. O arquivo
original não foi modificado.

| Item | Valor |
| --- | --- |
| Tamanho | 303.939.325 bytes |
| SHA-256 | `3D3ECD7EC207562FFE775C6263B40D30F156E8353762DF0084318FC62C62F1F0` |
| Formato | `mysqldump` 10.13 |
| Banco declarado | MySQL 5.1.73 |
| Charset declarado | `utf8` (representado como `utf8mb3` no MariaDB moderno) |
| Collation das 51 tabelas | `utf8mb3_general_ci` |
| Banco lógico | `redminedb` |
| Período das issues | 02/03/2015 a 17/08/2026 |
| Período dos journals | 02/03/2015 a 17/08/2026 |

Senhas, hashes, tokens, e-mails, nomes de pessoas, conteúdo de issues, notas,
anexos e valores de campos personalizados não foram expostos neste relatório.

## Identificação da aplicação

O schema possui 246 migrations e termina em `20150208105930`. Essa migration é
compatível com a linha de base do Redmine 3.0.0, lançado em 19/02/2015. Assim, a
versão **provável** é Redmine 3.0.0. A versão não pode ser declarada exata sem o
código-fonte/Gemfile do ambiente original.

Não foram encontrados:

- tabelas com nomenclatura de plugin;
- configurações `plugin_*` na tabela `settings`;
- migrations de plugins separadas.

Isso significa “nenhum plugin detectável no dump”, não prova que o ambiente
original nunca tenha usado plugins sem persistência própria.

## Quantidades consolidadas

| Entidade | Quantidade | Observação |
| --- | ---: | --- |
| Projetos | 175 | 59 raízes e 116 subprojetos; profundidade máxima 4 |
| Projetos ativos | 97 | `status=1` |
| Projetos fechados | 24 | `status=5` |
| Projetos arquivados | 54 | `status=9` |
| Projetos com issues | 115 | 60 projetos sem issues |
| Usuários humanos | 303 | 205 ativos, 1 registrado, 97 bloqueados |
| Grupos | 15 | 150 vínculos usuário–grupo |
| Memberships | 7.790 | 13.679 atribuições de papel |
| Papéis | 35 | 33 institucionais e 2 internos |
| Trackers | 32 | 15.131 issues distribuídas entre eles |
| Status | 51 | 43 abertos e 8 fechados |
| Workflows | 89.738 linhas | 6.453 transições e 83.285 permissões de campo |
| Transições únicas | 6.395 | combinação tracker/papel/origem/destino |
| Custom fields | 68 | 48 de issue, 17 de projeto e 3 de versão |
| Valores personalizados | 39.459 | valores não inspecionados neste relatório |
| Prioridades | 5 | Baixa, Normal, Alta, Urgente e Imediata |
| Categorias de issue | 9 | dependentes dos projetos de origem |
| Versões | 706 | dependentes dos projetos de origem |
| Issues | 15.131 | 13.197 fechadas e 1.934 abertas |
| Journals | 56.133 | 7 privados |
| Journal details | 78.002 | alterações históricas |
| Relações entre issues | 779 | exigem preservação dos IDs |
| Attachments | 14.273 | apenas metadados no SQL |
| Watchers | 10.662 | dependem de issues e usuários |
| Time entries | 1.476 | dependem de atividade, issue, projeto e usuário |
| Documentos | 28 | 26 attachments associados |
| Wikis | 130 | 18 páginas e 18 conteúdos |
| Notícias | 9 | 4 attachments associados |
| Repositórios | 84 | caminhos/credenciais não devem ser copiados cegamente |
| Boards/mensagens | 0/0 | fóruns sem conteúdo persistido |
| Auth sources | 1 | 290 usuários vinculados a fonte externa |

O maior projeto contém 3.841 issues. Há 329 issues abertas sem responsável.

## Catálogo de status e uso

| Grupo AS-IS | Status observados | Issues | Tratamento inicial |
| --- | --- | ---: | --- |
| Entrada | Em aberto, Novo, Cadastrada | 994 | Mapear semanticamente antes de migrar trabalho ativo |
| Execução | Em execução, Em Desenvolvimento | 604 | Candidato a `Em Execução`; confirmar significado por tracker |
| Análise/aprovação | Aguardando Análise, Aguardando Aprovação, Aprovado, Aprovado para Execução | 88 | Mapear caso a caso; não são estados equivalentes |
| Homologação | Em Homologação, Homologado, Homologado com Ressalvas | 900 | Há conflito: `Homologado` está marcado como fechado |
| Financeiro/contratual | Aguardando Orçamento, Orçado, Empenho, Faturamento, Pagamento | 52 | Preservar como legado; não fundir no macrofluxo sem decisão |
| Interrupção | Paralisado, Paralisada, Aguardando Resposta Setor | 56 | Candidatos a Suspensa/Bloqueada/Complementação, com revisão |
| Fechados históricos | Resolvido, Cancelado, Finalizado, Fechado, Solicitação Atendida | 12.419 | Preservar exatamente no histórico encerrado |
| Outros | demais estados setoriais e de priorização | 18 | Preservar e revisar quando houver trabalho ativo |

Os nomes `Em Desenvolvimento` e `EM DESENVOLVIMENTO` colidem sob a collation
case-insensitive. Essa duplicidade deve ser tratada explicitamente antes de criar
catálogos no PostgreSQL.

## Trackers e uso

| Família | Trackers AS-IS | Issues | Projetos |
| --- | --- | ---: | ---: |
| Tarefas | Tarefa operacional | 8.934 | 93 |
| Scripts | Implantar Script de Banco | 1.719 | 29 |
| Homologação | Tarefa Homologação, Verificação de Funcionalidade | 1.029 | até 14 |
| Engenharia | Elaboração de Artefato, Fase | 961 | até 34 |
| Defeitos/manutenção | BUG, Manutenção Preventiva, Manutenção Corretiva | 611 | até 32 |
| Demandas | Demanda Funcional, Demanda Não Funcional, Demanda por OS | 676 | até 48 |
| Ordens de serviço | trackers `OS - *` | 489 | até 29 |
| Sustentação | Tarefa Sustentação | 523 | 19 |
| Outros | 14 trackers especializados | 189 | uso variável |

Nenhum tracker será automaticamente substituído apenas por semelhança de nome.

## Papéis e memberships

Os papéis mais utilizados são `Analista CSTI` (6.830 atribuições), `Analista
CPQSI` (1.404), `Fiscal de Contrato` (919) e `Gerente de Sistemas` (583). Existem
papéis setoriais, de fornecedores, de contratos, visualização e coordenação.

O mapeamento para os nove papéis institucionais do GovFlow deve considerar:

- permissões efetivas do papel;
- projetos nos quais é utilizado;
- transições de workflow associadas;
- vínculo com grupos e fornecedores;
- segregação de funções.

## Custom fields

Distribuição:

- 48 campos de issue;
- 17 campos de projeto;
- 3 campos de versão;
- 2.912 associações campo–projeto;
- 134 associações campo–tracker;
- 4 associações campo–papel.

Convergências candidatas incluem `Setor` → `Área Solicitante`, `Demandante` →
`Solicitante`, `Data Prevista` → data prevista e `Objetivos Estratégicos` como
fonte complementar de `Objetivo`. Essas equivalências ainda precisam de validação
funcional.

Risco crítico: há um campo de projeto chamado `Login/Senha Teste`. Seus valores
não devem ser migrados, exportados para relatório ou exibidos pelo GovFlow sem
decisão formal de segurança e saneamento.

## Relacionamentos e dependências

| Entidade | Dependências principais |
| --- | --- |
| Projeto | hierarquia, módulos, trackers, membros, versões, categorias, wiki |
| Usuário/grupo | auth source, memberships, autoria, journals, watchers |
| Issue | projeto, tracker, status, prioridade, autor, responsável, versão, categoria |
| Journal | issue, autor e journal details |
| Attachment | container polimórfico, autor e arquivo físico no diretório `files` |
| Workflow | tracker, papel, status origem/destino e regras de campo |
| Custom value | campo personalizado e entidade customizada |
| Time entry | projeto, usuário, issue e atividade |
| Relação | issue origem e issue destino |

## Integridade e inconsistências detectadas

As verificações agregadas não encontraram órfãos em issues, journals, members ou
custom values para as chaves avaliadas. Foram identificados:

1. colisão de nomes de status por capitalização;
2. 1.934 issues abertas no fluxo legado;
3. 329 issues abertas sem responsável;
4. 281 attachments sem container associado;
5. 290 usuários dependentes de autenticação externa;
6. 84 repositórios cujos caminhos externos não estão contidos no dump;
7. 14.273 metadados de attachments, somando 5.547.218.839 bytes, sem os binários;
8. provável salto de Redmine 3.0.0/MySQL 5.1 para Redmine 6.1/PostgreSQL 15;
9. grande matriz de workflow legado, inadequada para mesclagem automática.

## Limitações do inventário

- O SQL não inclui o diretório físico de attachments.
- O SQL não inclui repositórios SCM.
- O código e a lista de gems do Redmine original não foram fornecidos.
- Valores sensíveis e dados pessoais não foram amostrados.
- A versão Redmine foi inferida por schema/migrations.
