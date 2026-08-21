# Portal V2

O Portal adota o Design System GovFlow, com tokens CSS, componentes reutilizáveis,
foco visível e preparação estrutural para tema escuro.

O Dashboard Executivo organiza indicadores, situação atual, quatro gráficos, demandas,
projetos e saúde do ambiente em blocos responsivos com estados vazios acessíveis.

## Wizard e campos personalizados

O Wizard resolve campos de issue por nome. Quando um campo estiver ausente,
incompatível ou indisponível, o contexto permanece na descrição estruturada.

O Dashboard Executivo usa apenas dados read-only agregados por `DashboardService`.
Chart.js é carregado por CDN, e ausência ou falha do Redmine resulta em empty states.
