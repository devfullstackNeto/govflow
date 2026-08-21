# RC1 Incremento 4A — Polimento pós-homologação

Este incremento preserva a release `0.9.0rc1` homologada no commit `a6dc869`.
Não altera o cliente Redmine, o workflow PDS 2.0, gates, transições, operações de
escrita, Golden Path ou regras de autorização já validadas.

## Central de Projetos

A rota `GET /projects` consulta o catálogo visível ao usuário atual pela leitura
existente de `GET /projects.json`. Nenhum projeto configurado ou selecionado
substitui esse catálogo. O projeto piloto continua disponível em `/projects/sema`
como recurso de demonstração isolado.

Cada projeto real apresenta métricas calculadas exclusivamente a partir das
demandas retornadas pelo Redmine. A busca `GET /projects?q=texto` é um filtro
explícito sobre o catálogo consultado. Ao selecionar um projeto, a rota read-only
`GET /projects/{identifier}` abre o Projeto 360 com suas demandas visíveis e links
para o GovFlow e para o Redmine.

Limitações conhecidas:

- as métricas exigem uma consulta paginada de demandas por projeto;
- nomes como “Em Execução”, “Bloqueada” e “Em Homologação” são comparados com os
  estados reais do Redmine piloto, sem inventar equivalências;
- falha parcial ao consultar demandas mantém o projeto no catálogo e sinaliza que
  suas métricas estão indisponíveis;
- o GovFlow não cria catálogo próprio nem persiste cópia dos projetos.

## Rastreabilidade

A página de rastreabilidade agora apresenta requisitos, tarefas, evidências e
cobertura em linguagem institucional. Quando não há requisitos, a cobertura é
exibida como “Não calculada”; percentuais só aparecem quando existe denominador.
A matriz possui estado vazio explicativo e a ajuda contextual descreve a cadeia:

`Demanda → Requisito → Tarefa → Evidência → Entrega`

## Experiência por perfil

O menu é derivado das permissões já existentes:

- Demandante: Visão Geral, Minhas Demandas e Nova Demanda;
- Analista CSTI: trabalho, projetos, governança, indicadores, engenharia e processo;
- Administrador: navegação completa, integrações, workflow, gates, catálogos e
  diagnóstico.

O simulador de perfil permanece restrito ao modo demonstração e foi movido para o
menu compacto do usuário. A troca preserva a rota atual. O incremento não concede
ao Analista a validação técnica reservada ao papel Validador no RBAC homologado.

## Segurança e compatibilidade

- Todas as novas consultas são read-only.
- Nenhuma credencial é enviada aos templates.
- Nenhuma transição, gate ou operação administrativa foi adicionada.
- A ajuda e o tour ficam no menu do usuário, sem competir com ações do produto.

