# Integração Enterprise Architect

## Estado

O GovFlow 1.0 possui um adapter HTTP real e testado para um **EA Integration Agent**,
mantendo `EngineeringRepositoryPort` como fronteira. O Agent e o repositório EA não estão
disponíveis neste ambiente; a conexão real é, portanto, **PENDÊNCIA EXTERNA**.

O provider ativo é definido por `GOVFLOW_ENGINEERING_PROVIDER`:

- `disabled`: produção sem infraestrutura EA; estado **NÃO CONFIGURADO**;
- `demo`: dados determinísticos identificados como **EA DEMONSTRAÇÃO**;
- `enterprise_architect`: adapter HTTP identificado como **EA REAL**.

O modo `demo` não deve ser usado em produção.

## Arquitetura

```text
GovFlow (Linux/Docker)
  EngineeringRepositoryPort
    EnterpriseArchitectRepository (HTTPS, JSON v1)
      EA Integration Agent (Windows)
        COM/Automation local
          Enterprise Architect Professional
            Repositório EA
```

COM/Automation nunca é publicado na rede e não existe dentro do container Linux. O Agent
é o único componente autorizado a conhecer a API Automation do EA.

## Contrato

O contrato versionado está em `configs/integrations/ea_agent_openapi.yaml`. A implementação
GovFlow usa:

- `GET /health`;
- `GET /demands/{redmine_issue_id}/engineering`;
- `POST /demands/{redmine_issue_id}/engineering/context`;
- `POST /requirements`;
- `POST /use-cases`;
- `POST /business-rules`;
- `POST /non-functional-requirements`.

Os endpoints de projeto, pacote e elemento estão formalizados para consulta pelo Agent, mas
o GovFlow não os chama sem caso de uso. IDs externos devem ser estáveis. Toda chamada envia
`X-Correlation-ID` e `Accept: application/vnd.govflow.ea.v1+json`.

## Segurança e auditoria

- TLS validado por padrão; desabilitar verificação é proibido em produção.
- Token Bearer vem apenas de `GOVFLOW_ENTERPRISE_ARCHITECT_TOKEN`.
- O token é excluído de serializações de `Settings` e nunca é logado.
- O Agent deve autorizar operações por escopo, registrar correlação, ator técnico, operação,
  objeto, resultado e duração, sem conteúdo sensível integral.
- A conta Windows do Agent deve ter permissão mínima no repositório EA.
- Idempotência é obrigatória para criação de contexto e artefatos com IDs fornecidos.

## Resiliência

Timeout padrão: 15 segundos. Três falhas consecutivas abrem o circuito por 30 segundos.
Falhas HTTP, autenticação, payload inválido e indisponibilidade são sanitizadas. A interface
continua funcionando e mostra “Engenharia temporariamente indisponível”. Não há retry cego
de POST: idempotência deve ser comprovada antes de qualquer política de repetição.

## Rastreabilidade e fonte de verdade

Redmine é a fonte da demanda. EA é a fonte dos artefatos de engenharia. GovFlow guarda e
apresenta somente referências/correlações; não duplica integralmente o modelo EA no Redmine.

## Ativação na infraestrutura SEMA

1. Disponibilizar VM Windows gerenciada e EA Professional licenciado.
2. Instalar/configurar o Agent como serviço com conta técnica dedicada.
3. Configurar certificado HTTPS institucional e firewall apenas GovFlow → Agent.
4. Selecionar e validar o repositório EA em ambiente de homologação.
5. Configurar endpoint/token por secret store, nunca no Git.
6. Executar contrato, health, leitura, idempotência, auditoria e recuperação de falha.
7. Somente então definir `GOVFLOW_ENGINEERING_PROVIDER=enterprise_architect`.

Sem esses passos, `EA REAL: NÃO CONFIGURADO`; isso não é mascarado pelo provider demo.
