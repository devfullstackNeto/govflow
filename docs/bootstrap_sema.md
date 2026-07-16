# Bootstrap SEMA

`govflow bootstrap configs/sema --plan` consulta o Redmine e mostra ações sem escrita.
`--apply` cria somente o projeto `pds` quando ausente, gera backup lógico em `backups/`
e registra auditoria em `logs/bootstrap.jsonl`, sem credenciais.

Trackers, status, prioridades, papéis e campos personalizados são classificados como
`manual_required`: a API REST padrão documenta consulta para esses recursos, mas não a
criação administrativa. Configure-os pela Administração do Redmine ou por futuro plugin
administrativo/Rails runner; não há acesso direto ao banco, DELETE ou simulação de êxito.

Configure `GOVFLOW_REDMINE_URL` e `GOVFLOW_REDMINE_API_KEY`, rode o plano, revise-o e
então use `--apply`. O rollback do projeto requer ação manual administrativa; backups
são lógicos e não restauram automaticamente. Para demonstrar à SEMA: rode plan, apply,
doctor e `govflow web`; o portal encontra o tracker Demanda automaticamente quando ele
existe.
