# Backup, restore e rollback

## Escopo e propriedade

| Ativo | Backup | Responsável a definir |
|---|---|---|
| PostgreSQL Redmine | `pg_dump` consistente e backup físico da plataforma | DBA SEMA |
| Volumes Redmine | `files/`, plugins aprovados, temas e configuração | Operação SEMA |
| GovFlow | imagem, tag Git e YAML versionado sem segredos | Equipe GovFlow |
| Secrets | cofre institucional, exportação conforme política | Segurança/Operação |
| EA | repositório e configuração do Agent | Administração EA |

Backups, dumps, `.env` e chaves nunca são armazenados neste repositório Git.

## Política mínima proposta

- PostgreSQL: diário incremental/plataforma e semanal completo; retenção conforme política SEMA.
- `files/`: sincronizado com o ponto de consistência do banco.
- GovFlow/config: por release e antes de mudança.
- EA: conforme tecnologia do repositório e janela aprovada.
- Teste de restore: trimestral e antes de mudança estrutural relevante.

A periodicidade e retenção definitivas dependem de decisão formal da SEMA.

## Restore ensaiado

1. Isolar ambiente de restauração.
2. Restaurar PostgreSQL 15 compatível.
3. Restaurar `files/` no mesmo ponto temporal; reconciliar metadata/binários.
4. Restaurar plugins/versões compatíveis e executar migrations oficiais.
5. Implantar GovFlow pela tag e injetar secrets novos.
6. Restaurar repositório EA e validar Agent separadamente.
7. Executar health, contagens, amostras históricas e Golden Path controlado.
8. Registrar RPO/RTO observado e aprovação.

## Estado atual

O banco consolidado possui metadata de 14.273 anexos, mas os binários `files/` não foram
entregues. `METADATA: PASS`; `BINÁRIOS: PENDÊNCIA EXTERNA`. Não fabricar arquivos. Os 84
repositórios SCM inventariados permanecem sanitizados e não devem ser reconectados com
credenciais do legado.

## Estado local do GovFlow

1. Registre o commit da release e a revisão da configuração institucional. Guarde a configuração em repositório protegido e as referências ao cofre. O comando local inclui os dois bancos e os rascunhos, quando presentes.
2. Pare os processos web e o worker para estabelecer um ponto comum entre os arquivos. Use um diretório pai restrito, com `umask 077` no Linux ou ACL equivalente no Windows. Confirme os caminhos `GOVFLOW_NOTIFICATION_STORE_PATH`, `GOVFLOW_OPERATION_STORE_PATH` e `GOVFLOW_DRAFT_STORE_PATH`.
3. Execute `govflow backup-local /backups/govflow-07 --writers-stopped`. O destino deve ser novo. Cada SQLite é copiado pela API de backup e verificado com `integrity_check` e `foreign_key_check`. O manifesto registra versão, horário UTC e hashes. Restrinja acesso, cifre o armazenamento de backup e preserve o manifesto junto com os arquivos. [API de backup do SQLite](https://www.sqlite.org/backup.html)
4. Execute `govflow restore-local /backups/govflow-07 /restore/govflow-07` em destino novo. Aponte as três variáveis para os arquivos restaurados. Use a configuração da mesma release e injete segredos a partir do cofre.
5. Comece com o worker parado e a entrega SMTP desligada. Valide autorização, contagens, política, histórico, fila e reservas. Antes de retomar o worker, compare as entregas e comandos posteriores ao backup com o relay e o Redmine. O backup pode conter uma mensagem enfileirada que o relay já aceitou após o ponto restaurado.
6. Confirme liveness e readiness, depois reabilite a entrega conforme a decisão da operação. Registre o tempo observado de restauração, a idade do ponto recuperado e as diferenças reconciliadas.

Um diretório incompleto ou com hash divergente deve ser preservado para análise. Faça nova tentativa em outro destino. Os hashes detectam alteração quando o manifesto é confiável. Proteja o conjunto com os controles de backup da instituição.
