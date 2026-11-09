# Implantação do GovFlow

## Pré-requisitos

- Python 3.13 ou imagem imutável equivalente;
- Redmine 6.1.2 acessível por HTTPS;
- secret store para chaves/tokens;
- proxy reverso com TLS e logs sanitizados;
- PostgreSQL e volumes Redmine administrados fora do processo GovFlow.

## Configuração mínima de produção

```dotenv
GOVFLOW_ENVIRONMENT=production
GOVFLOW_PUBLIC_ORIGIN=https://govflow.institucional
GOVFLOW_DEMO_MODE=false
GOVFLOW_PRESENTATION_MODE=false
GOVFLOW_IDENTITY_PROVIDER=trusted_headers
GOVFLOW_IDENTITY_TRUSTED_PROXY=true
GOVFLOW_IDENTITY_PROXY_NETWORKS=127.0.0.1/32
GOVFLOW_IDENTITY_HEADER_LOGIN=X-Forwarded-User
GOVFLOW_IDENTITY_PROXY_SECRET=<secret-store-do-proxy>
GOVFLOW_IDENTITY_SESSION_SECRET=<secret-store-distinto-da-prova>
GOVFLOW_REDMINE_URL=https://redmine.institucional
GOVFLOW_REDMINE_API_KEY=<secret-store>
GOVFLOW_ENGINEERING_PROVIDER=disabled
```

A lista acima pressupõe proxy e aplicação no mesmo host. Configure somente os endereços
dos proxies efetivos. O backend GovFlow usa o peer da conexão, portanto desative a
reescrita ASGI de endereço por cabeçalhos encaminhados. `govflow web` já usa loopback
e desativa proxy headers e access log. Para processo próprio, use `uvicorn --no-proxy-headers
--no-access-log app.web.main:app` atrás da fronteira de rede e TLS apropriada.
Consulte o [checklist de identidade](../integrations/identity.md#checklist-para-sema).

Para EA real, consultar `docs/integrations/enterprise_architect.md`. Nunca definir o provider
`demo` como integração institucional.

## Procedimento

1. Fixar commit/tag homologada e construir artefato reproduzível.
2. Injetar variáveis via secret store; não copiar `.env` para a imagem.
3. Executar `govflow validate`, `govflow doctor`, Ruff e pytest no pipeline.
4. Subir uma instância sem tráfego e validar `/health/ready` e `/environment` com um administrador.
5. Validar leitura Redmine e identidade antes de liberar tráfego.
6. Executar smoke test de Dashboard, Projetos, Demandas e detalhe.
7. Registrar versão, data, executor e resultado da mudança.

## Rollback

Reimplantar a imagem/tag anterior e restaurar somente configuração compatível. O GovFlow não
mantém banco próprio de issues; não reverta dados Redmine como parte de rollback de frontend.
Operações de escrita já confirmadas no Redmine devem ser tratadas por procedimento de negócio,
nunca por SQL ad hoc.

## Critério de produção

Sem identidade institucional configurada, TLS institucional e validação operacional humana,
o estado é **PASS COM RESSALVAS / NÃO PRONTO PARA EXPOSIÇÃO PRODUTIVA**.
