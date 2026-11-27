# GovFlow 1.0.0 — Sprint 6

Entrega técnica de 27/11/2026. Tag `v1.0.0`. A release identifica o commit e os
artefatos oficiais no repositório privado devfullstackNeto/govflow.

## Funcionalidades consolidadas

Portal PDS com registro, complementação, análise, priorização, execução, validação,
homologação e encerramento; Kanban, Demandas 360, Project 360, Meu Trabalho,
Visão Executiva, Portfólio, documentos e evidências. Redmine é fonte oficial;
EA possui contratos e adapter HTTP; IA demonstrativa permanece determinística.

## Evoluções da Sprint

Isolamento de leitura por ator e projeto; sessão, proxy e RBAC; verificação de
autoria; monitor autônomo e política versionada de inatividade; fila persistente
SMTP com reconciliação de resultado incerto; indicadores associados às observações;
paginação íntegra; reservas de comandos; sondas e recuperação; refinamentos de
interface e estados operacionais. Identificação visual alinhada a 1.0.0.

## Validação

479 testes aprovados e quatro testes opt-in de escrita ignorados na cópia isolada
de entrega de 27/11/2026. Nenhuma operação institucional foi executada. Os ensaios
anteriores de carga, recuperação e integrações permanecem datados e com seus
limites nos relatórios técnicos. A validação de entrega não equivale a homologação
no destino ou aceite administrativo. Consulte o registro de validação da release.

## Instalação e continuidade

Python >=3.13, Redmine autorizado, políticas externas, estado auxiliar em disco
local, proxy/IdP, TLS, cofre, supervisão e backup. Consulte
`docs/operations/sprint6-delivery.md`. A solução está disponível para implantação
controlada e sustentação junto ao PDS institucional. Configuração, teste no destino,
EA real, relay, capacidade e recuperação são critérios de liberação. Nenhuma
implantação em produção é efetuada pela publicação desta release.
