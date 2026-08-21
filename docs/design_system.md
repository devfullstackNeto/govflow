# Design System GovFlow

O Portal usa uma identidade corporativa baseada em azul institucional, superfícies
neutras e estados semânticos de sucesso, atenção e erro. As variáveis em `theme.css`
centralizam cores, espaçamentos, raios e sombras; `layout.css` compõe a estrutura e
`components.css` padroniza cards, botões, formulários, tabelas, alerts e stepper.

Use `.button`, `.card`, `.success`, `.error`, `.empty` e `.cards` como componentes
reutilizáveis. O foco visível, os estados `aria-invalid` e `prefers-reduced-motion`
fazem parte do padrão. Variáveis para `[data-theme="dark"]` já estão disponíveis, mas
o seletor de tema ainda não é exposto na interface.

## Princípios de UX

O portal prioriza feedback discreto, foco visível, redução de movimento respeitada e
estados claros para formulários, botões, tabelas e vazios. `animations.css` concentra
microinterações e `ux.css` concentra tooltips, scrollbar, stepper e estados de input.
