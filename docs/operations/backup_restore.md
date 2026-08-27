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
