# Relatório de restauração temporária e compatibilidade

> Registro da análise inicial. O upgrade, a conversão e a consolidação concluídos
> posteriormente estão documentados em
> `docs/homologation/sprint1_redmine_consolidated.md`.

## Resultado

O dump foi restaurado com sucesso em um container temporário
`govflow-sema-inspect`, usando MariaDB 10.11.19, sem rede e sem porta publicada.
O arquivo foi montado somente para leitura. O container `redmine_app` e o banco
`redmine_postgres` não participaram da restauração.

Após a inspeção, o ambiente temporário foi descartado. O GovFlow não foi conectado
a ele.

## Evidências de compatibilidade

| Camada | Origem SEMA | Alvo atual | Avaliação |
| --- | --- | --- | --- |
| Banco | MySQL 5.1.73 | PostgreSQL 15.17 | Incompatível para restore direto |
| Charset | utf8/utf8mb3 | UTF-8 PostgreSQL | Requer validação de conversão |
| Redmine | provável 3.0.0 | 6.1.2.stable | Salto de três gerações principais |
| Ruby | provável 2.0–2.2 | 3.4.9 | Requer ambiente intermediário |
| Rails | provável 4.2 inicial | 7.2.3 | Migrations devem ser executadas em cadeia |
| Schema | 51 tabelas/246 migrations | 64 tabelas/337 migrations | Não compatível para merge bruto |
| Plugins | nenhum detectável | Agile 1.6.13 | Não migrar tabelas/settings de plugin cegamente |

A importação no MariaDB moderno prova apenas que o SQL é sintaticamente
restaurável. Ela não prova que Redmine 6.1 consegue operar diretamente sobre esse
schema.

## Diferenças estruturais relevantes

O alvo contém estruturas ausentes no dump, entre elas:

- `custom_field_enumerations`;
- `imports` e `import_items`;
- `roles_managed_roles`;
- `reactions`;
- OAuth/Doorkeeper;
- tabelas Agile;
- metadados internos do Rails atual.

O dump possui estruturas antigas de OpenID e colunas/formatações que sofreram
migrations posteriores. O merge antes de migrar o schema produziria perda de
campos ou registros inválidos.

## Estratégia de compatibilidade recomendada

1. Restaurar nova cópia temporária do dump e confirmar o hash.
2. Associar o schema ao código Redmine 3.0.0 em ambiente isolado.
3. Executar `db:migrate` por saltos suportados e com backup entre versões,
   validando primeiro a passagem para uma versão intermediária 4.2.
4. Prosseguir para 5.1 e 6.1 somente após testes de cada estágio.
5. Converter a cópia já atualizada para PostgreSQL em staging.
6. Comparar o schema convertido com um Redmine 6.1.2 limpo.
7. Usar o staging apenas como fonte do importador de convergência; nunca como
   substituto do banco-alvo.

O guia oficial do Redmine exige backup, cópia dos arquivos e execução das
migrations da aplicação e plugins em cada upgrade:
<https://www.redmine.org/projects/redmine/wiki/RedmineUpgrade>.

## Pré-requisitos ausentes

- diretório `files` correspondente aos 14.273 attachments;
- cópia ou inventário dos 84 repositórios SCM;
- configuração não secreta da fonte de autenticação externa;
- código/Gemfile/plugins do Redmine original;
- validação de encoding com amostras autorizadas;
- decisão sobre usuários LDAP/AD e hashes locais;
- autorização para criar os ambientes intermediários de upgrade.

## Riscos de migrations

| Risco | Severidade | Controle |
| --- | --- | --- |
| Migration não suportada em salto direto | Crítica | upgrades sequenciais e backups por estágio |
| Conversão MySQL → PostgreSQL | Alta | staging, contagens e checksums lógicos |
| Collation case-insensitive | Alta | detectar colisões antes da carga |
| Campos e plugins obsoletos | Alta | lista permitida; nunca copiar `settings` integralmente |
| Encoding legado | Alta | conversão UTF-8 validada e relatório de substituições |
| Attachment sem arquivo | Crítica | bloquear fechamento da migração até receber `files` |
| Autenticação externa antiga | Crítica | não migrar segredo; redesenhar vínculo institucional |

## Conclusão

RESTORE TEMPORÁRIO: **PASS**.

COMPATIBILIDADE DIRETA COM O ALVO: **FAIL**.

COMPATIBILIDADE MEDIANTE UPGRADE E ETL CONTROLADO: **VIÁVEL COM RESSALVAS**.
