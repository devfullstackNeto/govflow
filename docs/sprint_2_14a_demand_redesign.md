# Sprint S2.14A — Redesign Premium da Nova Demanda

## Telas alteradas

- Nova Demanda: jornada em cabeçalho, stepper, área principal temática, diagnóstico e coach lateral.
- Projeto SEMA: hero executivo com situação, sprint, responsável e atualização.

## Decisões UX/UI

- Desktop usa conteúdo principal e painel lateral sticky; abaixo de 980 px o painel passa para o fluxo.
- Campos extensos ocupam a largura; metadados e catálogos usam grids de duas colunas.
- Diagnóstico deixou de ser lista simples e passou a cards semafóricos explicados.
- A ajuda reage ao foco sem utilizar IA e sem alterar dados automaticamente.
- Exemplos secundários ficam em accordion para reduzir verticalidade.
- Barra de ações oferece anterior, próximo, rascunho local, revisão e envio ao Redmine.

## Componentes e comportamento

- journey-header: identifica etapa e resumo da jornada.
- quality-overview: diagnóstico determinístico em cards.
- thematic-card: agrupamento semântico dos campos.
- wizard-coach: objetivo, checklist, exemplos, erros e impacto no processo.
- Exemplo preenchido altera somente campos da etapa Problema e permanece revisável.
- Rascunho usa armazenamento local do navegador; não cria demanda nem altera Redmine.

## Limitações

- O rascunho é local e não sincroniza entre navegadores.
- Evidências continuam como referências textuais, pois upload Redmine não faz parte desta sprint.
- O painel reage aos campos principais; campos puramente classificatórios usam orientação da etapa.
