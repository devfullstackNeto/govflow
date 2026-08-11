# Piloto de Governança de Demandas — Sprint 2.6

## Escopo e ambiente

Configuração aplicada exclusivamente no Redmine local de homologação, no projeto
`SEMA – Governança de Demandas – Piloto` (`sema-governanca-demandas-piloto`).
Nenhum projeto, tracker, status ou campo legado foi removido.

## AS-IS resumido

- Redmine 6.1.2.stable e plugin `redmine_agile` 1.6.13.
- Projetos existentes: `Projeto SEMA` e `PDS Corporativo`.
- Tracker existente: `Tarefa`; papel institucional disponível: `Gerente`.
- Seis status legados, três prioridades e um campo personalizado genérico.
- Sem versões, categorias ou grupos de negócio disponíveis inicialmente.

## TO-BE aplicado

- Projeto piloto privado, com `issue_tracking`, `agile`, `boards`, `calendar` e `gantt`.
- Tracker exclusivo `Demanda`, com status inicial `Nova`.
- Sprint/versão `Sprint Piloto – Agosto/2026`.
- Papéis locais por membership: Demandante, Triagem e Atendimento, Analista Técnico,
  Gerente (reutilizado como Gestor e Priorizador), Executor e Fábrica, Validador Técnico,
  Homologador e Fiscal. O administrador global permanece administrativo, sem substituir
  decisões institucionais.

## Matriz de status

Fluxo principal:

`Nova → Em Triagem → Em Análise → Priorizada → Planejada → Em Execução → Em Validação Técnica → Em Homologação → Implantada → Encerrada`

Retornos controlados:

- Triagem: `Em Triagem → Nova`.
- Análise: `Em Análise → Em Triagem`.
- Validação: `Em Validação Técnica → Em Correção`.
- Execução: `Em Correção → Em Execução`.
- Homologação: `Em Homologação → Em Correção`.
- Rejeição e cancelamento são permitidos somente nos pontos definidos no YAML.

`Encerrada`, `Rejeitada` e `Cancelada` são estados fechados. As 22 transições foram
criadas exclusivamente para o tracker `Demanda`; não há transição livre entre status.

## Matriz resumida de papéis

| Papel | Permissões | Transições principais |
|---|---|---|
| Demandante | visualizar, registrar, comentar | sem mudança de status |
| Triagem e Atendimento | visualizar, editar, comentar | Nova ↔ Triagem; Triagem → Análise/Rejeitada/Cancelada |
| Analista Técnico | visualizar, editar, comentar | Triagem ↔ Análise; Análise → Priorizada/Rejeitada/Cancelada |
| Gerente | reutilizado como Gestor/Priorizador | Análise → Priorizada; Priorizada → Planejada; Implantada → Encerrada |
| Executor e Fábrica | visualizar, editar, comentar | Planejada → Execução; Execução → Validação/Cancelada; Correção → Execução |
| Validador Técnico | visualizar, editar, comentar | Validação → Homologação/Correção |
| Homologador | visualizar, editar, comentar | Homologação → Implantada/Correção |
| Fiscal | visualizar, comentar | sem mudança de status |

## Campos institucionais

Os campos são visíveis apenas para o projeto e tracker piloto. A obrigatoriedade por etapa
é registrada no YAML com o papel responsável; o Redmine padrão não oferece obrigatoriedade
nativa por status sem extensão adicional.

- Registro: Área Solicitante, Solicitante, Sistema, Benefício Esperado, Objetivo,
  Data Desejada e Urgência Declarada.
- Triagem: Tipo da Demanda, Justificativa e Criticidade.
- Análise: Critérios de Aceite.
- Planejamento: Contrato e Ordem de Serviço.
- Homologação: Evidência de Homologação.
- Prioridade e responsável usam os campos nativos do Redmine.

## Evidências

- Issue `#12`: criação inicial e percurso consolidado até `Encerrada`.
- Issue `#13`: percurso completo até `Encerrada`, incluindo
  `Em Validação Técnica → Em Correção → Em Execução`.
- A tentativa `Nova → Em Execução` pelo usuário técnico Executor foi bloqueada pela matriz.
- O GovFlow criou uma demanda real no projeto piloto pelo fluxo Web → Service → Use Case →
  IssueWriter → Redmine, com resposta HTTP 200 e link de acompanhamento.

## Acompanhamento no GovFlow

A Sprint 2.7 adiciona acompanhamento exclusivamente em leitura pela Central de Demandas,
detalhe da issue e rota `/demo/workflow`. O status, campos institucionais e journals são
consultados novamente no Redmine a cada acesso; o GovFlow não muda status nem mantém uma
fonte de dados paralela. Consulte `docs/workflow_demo.md` para o roteiro demonstrável.

## Reprodução

1. Copie os arquivos para o container local `redmine_app`.
2. Execute `bundle exec rails runner /tmp/setup_redmine_governance_pilot.rb -- /tmp/governance_pilot.yaml`.
3. Execute `bundle exec rails runner /tmp/run_redmine_governance_pilot_evidence.rb` em uma
   instância recém-configurada.
4. Verifique o piloto pelo `govflow doctor` e pelo portal do GovFlow.

## Limitações e validações institucionais pendentes

- Papéis, status e trackers são cadastros globais no Redmine; a aplicação foi limitada ao
  piloto por memberships, associação de tracker e associação de campos.
- O plugin Agile está instalado, mas a edição comunitária não expõe endpoint JSON de boards;
  a demonstração usa versão/Sprint e módulos habilitados.
- O Redmine consolidou as mudanças do cenário em um único journal, embora os detalhes do
  journal contenham todas as transições. A timeline por evento individual deve ser validada
  na interface nativa ou com autenticação por usuários técnicos.
- A confirmação institucional ainda é necessária para nomes finais de papéis, campos,
  prazos de obrigatoriedade e regras de cancelamento/rejeição.
