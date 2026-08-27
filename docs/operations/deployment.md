# Implantação do GovFlow

## Pré-requisitos

- Python 3.13 ou imagem imutável equivalente;
- Redmine 6.1.2 acessível por HTTPS;
- secret store para chaves/tokens;
- proxy reverso com TLS e logs sanitizados;
- PostgreSQL e volumes Redmine administrados fora do processo GovFlow.

## Configuração mínima de produção

```dotenv
GOVFLOW_DEMO_MODE=false
GOVFLOW_PRESENTATION_MODE=false
GOVFLOW_REDMINE_URL=https://redmine.institucional
GOVFLOW_REDMINE_API_KEY=<secret-store>
GOVFLOW_ENGINEERING_PROVIDER=disabled
```

Para EA real, consultar `docs/integrations/enterprise_architect.md`. Nunca definir o provider
`demo` como integração institucional.

## Procedimento

1. Fixar commit/tag homologada e construir artefato reproduzível.
2. Injetar variáveis via secret store; não copiar `.env` para a imagem.
3. Executar `govflow validate`, `govflow doctor`, Ruff e pytest no pipeline.
4. Subir uma instância sem tráfego e validar `/environment`.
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
