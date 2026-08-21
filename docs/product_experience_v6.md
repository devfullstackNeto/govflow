# Product Experience V6

O Product Experience V6 transforma as capacidades existentes do GovFlow em uma
experiência institucional orientada à tarefa. A integração permanece
`Web → Service → Use Case → Provider → Redmine`; nenhuma regra de escrita ou
transição foi movida para os templates.

## Experiência por papel

O `RoleExperienceService` traduz os nove papéis já reconhecidos pelo RBAC em:

- mensagem e chamada principal;
- estados que precisam de atenção;
- permissão de criação;
- visibilidade de Governança, Engenharia e Administração.

O Role Simulator continua restrito ao modo de demonstração e usa cookie temporário.
Ele não representa login, identidade federada ou autorização institucional real.

## Fluxo visual

1. O Dashboard apresenta atenção, ciclo PDS e atividade real do Redmine.
2. Meu Trabalho organiza itens por ação, acompanhamento, bloqueio e conclusão.
3. A Central apresenta somente as colunas operacionais relevantes.
4. O wizard conduz identificação, problema, resultado, impacto, evidências e revisão.
5. A confirmação explica a triagem e oferece acompanhamento imediato.
6. O detalhe reúne próxima ação, timeline, gates, checklists, Engenharia e histórico.

A timeline do detalhe representa os 12 macroestados reais da parametrização RC1.
Cada etapa abre um diálogo acessível com finalidade, papel institucional, gate e
situação atual. Homologação funcional e fiscalização/recebimento permanecem áreas
separadas; valores ausentes na API são indicados explicitamente, sem simulação.

As ações contextuais são calculadas no servidor a partir do status e do RBAC já
validado. A confirmação ocorre em diálogo e a autorização é refeita pelo endpoint
antes de qualquer atualização no Redmine.

## Design System

`design-system-v6.css` é carregado por último e funciona como camada evolutiva dos
tokens existentes. Ele padroniza topbar, navegação, indicadores, estados, abas,
filas de trabalho, sucesso, Administração e EA Demo. O portal preserva foco visível,
labels, estados textuais, navegação por teclado e redução de movimento.

## Limitações

- O Role Simulator não substitui autenticação real.
- Meu Trabalho e Governança usam o conjunto de demonstração quando não há relação
  institucional equivalente exposta pela API Redmine.
- Enterprise Architect continua explicitamente identificado como demonstração.
- Upload binário de evidências não foi simulado porque o fluxo atual não oferece uma
  porta de anexos validada.
- Filtros institucionais que não são suportados pela API Redmine não são apresentados
  como se fossem efetivos.
