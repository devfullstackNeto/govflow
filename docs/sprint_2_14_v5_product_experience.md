# Sprint S2.14 — Product Experience V5

## Decisões

- Preferências de filtros, recentes, favoritos e onboarding ficam no `localStorage`; não ampliam RBAC.
- Meu Trabalho, atividades e notificações são visões somente leitura derivadas do cenário e da governança disponíveis.
- A busca global indexa demanda, projeto, sistema, requisito, pessoa e tarefa sem inventar entidades.
- A API preserva erros JSON; páginas humanas recebem recuperação visual contextual.
- Workflow, checklists, criação Redmine, Agile, provider EA e semântica de status não foram alterados.

## Performance

- Configuração demo carregada com cache em memória de uma entrada.
- Catálogos gerais do formulário consultados uma vez por request.
- Command palette possui debounce de 180 ms, limite de resultados e skeleton durante a busca.
- Filtros continuam paginados na fonte; tabelas largas permanecem em contêiner próprio.
- Assets locais são pequenos e separados por responsabilidade; nenhuma biblioteca adicional foi introduzida.

## Acessibilidade

- Drawer e command palette possuem papel de diálogo, nome acessível, fechamento por Escape e foco inicial.
- Command palette abre com Ctrl+K e suporta setas e Enter.
- Tour permite pular, adiar, concluir e refazer.
- Inputs possuem labels; mensagens dinâmicas usam regiões de status.
- Foco visível, redução de movimento e layouts responsivos são centralizados no Design System.

## Limitações

- Identidade/autenticação real ainda é responsabilidade da infraestrutura existente; a home por papel é uma visualização preparada e não altera permissões.
- Notificações são internas e derivadas; não há envio externo.
- Recentes, favoritos e filtros salvos são locais ao navegador, sem sincronização entre dispositivos.
