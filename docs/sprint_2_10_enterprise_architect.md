# Sprint 2.10A — POC Enterprise Architect

## Estado da POC

O GovFlow disponibiliza rastreabilidade demonstrativa entre uma issue Redmine e um pacote
de engenharia. O provider `demo` cria idempotentemente `DEM-18` e quatro artefatos POC:
REQ, UC, BR e NFR. A UI é somente leitura e identifica os dados como demonstração.

## Arquitetura

`EngineeringRepositoryPort` não conhece COM, API ou banco do EA. `EngineeringService`
seleciona `demo`, `disabled` ou `enterprise_architect`; os dois últimos não retornam fake.
As variáveis futuras são `GOVFLOW_ENGINEERING_PROVIDER`,
`GOVFLOW_ENTERPRISE_ARCHITECT_MODEL_PATH`, endpoint e timeout.

## Limites

Não foi localizado EA, COM, Pro Cloud Server ou modelo `.qea/.eapx/.eap` local. Portanto
não ocorreu leitura ou escrita real. Para o provider real será necessário definir o
mecanismo aprovado, acesso ao modelo/servidor, credenciais por ambiente e testes isolados.

EA REAL INTEGRADO: NÃO.
