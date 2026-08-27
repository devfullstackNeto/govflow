# Changelog

Todas as mudanças relevantes serão documentadas neste arquivo, seguindo
[Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/) e versionamento semântico.

## [Unreleased]

### Added

- Oito documentos institucionais do registro à homologação, com visualização web,
  impressão, PDF, anexo nativo no Redmine e versionamento sem sobrescrita.
- Formulários declarativos por etapa, decisões em journals e checklists VT01–VT10 e
  H01–H06 integrados ao fluxo já governado por RBAC e gates.
- Upload seguro de evidências externas para o Redmine, com limite de tamanho e lista
  explícita de extensões permitidas.
- Adapter HTTP opcional para Enterprise Architect, mantendo estados distintos de
  demonstração, integração real e indisponibilidade.

### Changed

- Central de Demandas mantém filtros acessíveis mesmo quando o Redmine está
  temporariamente indisponível.
- Detalhe da demanda separa documentos institucionais, versões substituídas e anexos
  externos sem criar persistência paralela.

### Validation

- Validações automatizadas de PDF, versionamento, formulários, anexos e segurança.
- Golden Path real desta rodada pendente por indisponibilidade do Redmine local,
  registrada sem evidência simulada no relatório de prontidão.

## [1.0.0] - 2026-08-25

### Added

- Paginação defensiva centralizada para coleções da API Redmine.
- Classificação declarativa e segura entre PDS 2.0 e legado SEMA.
- Filtro PDS/Legado, relações read-only e fila Meu Trabalho baseada no Redmine.
- Política declarativa de elegibilidade Agile, sem ativação automática.
- Golden Path GovFlow 1.0 real na issue controlada #16999.

### Changed

- Central de Projetos paginada e livre do N+1 de issues por projeto.
- Project 360 baseado em contagens server-side e atividade recente limitada.
- Dashboard com totais exatos via `total_count` e amostras analíticas declaradas.
- Issues legadas deixam de receber workflow, Gates, checklists ou comandos PDS.

### Validation

- G1–G8 com cenários PASS e FAIL.
- GovFlow → Redmine e Redmine → GovFlow confirmados no ambiente consolidado.
- 203 testes aprovados, 1 teste opt-in ignorado e cobertura de 85%.

### RC1 — Polimento pós-homologação

- Central de Projetos read-only baseada no catálogo real visível em
  `/projects.json`, com busca explícita e Projeto 360 por identificador.
- Projeto piloto preservado como demonstração sem limitar ou substituir o catálogo
  retornado pelo Redmine.
- Rastreabilidade reformulada com cobertura não calculada quando não existem
  requisitos, cadeia explicativa e estados vazios institucionais.
- Navegação recomposta por perfil e simulador de papéis movido para o menu do
  usuário, sem alterar as autorizações homologadas.
- Linguagem institucional refinada nas áreas comuns do Portal.

## [0.9.0-rc1] - 2026-08-15

### Added

- Golden Path institucional real e idempotente, com issue controlada `[RC1-DEMO]`.
- Dataset de seis demandas `[DEMO]` e procedimento seguro de preparação do piloto.
- Matriz de rastreabilidade PDS RC1, relatório de validação e roteiro SEMA.
- Gates G1-G8 e etapas pós-implantação até recebimento e encerramento.
- Homologação com ressalva, com justificativa obrigatória.

### Changed

- Workflow piloto reconciliado em 42 transições únicas; cinco duplicidades históricas
  de Triagem deixaram de ser contabilizadas como transições distintas.
- Segregação entre Gestor, Executor, Validador, Homologador e Fiscal alinhada no backend
  e no Redmine piloto.
- Role Simulator restrito ao modo demo, cookie endurecido e redirecionamento validado.
- Identificação de release alinhada em CLI, pacote, health check e Portal.

### Limitations

- EA real, identidade institucional, GitLab, DevSecOps e upload binário de evidências
  permanecem fora da RC1.

### Product Experience V6

- Design System V6, topbar com busca, navegação contextual e estados responsivos.
- Dashboard convertido em central de decisão com ciclo PDS de doze etapas.
- Experiência por nove papéis, Meu Trabalho orientado a ações e menu protegido por RBAC.
- Central de Demandas, detalhe, confirmação, Administração e EA Demo refinados.
- Documentação explícita das limitações de autenticação, dados demo e API Redmine.

### Added

- Cinco cenários controlados de validação ponta a ponta no piloto Redmine, incluindo fluxo
  aprovado, correção, rejeição, cancelamento e segregação de funções.
- Transição `Planejada → Cancelada` autorizada para o papel Gerente no workflow piloto.
- Checklists estruturados de Validação Técnica e Homologação no piloto Redmine, com
  indicação de pendência/conclusão no detalhe do GovFlow.
- Resolução segura do tracker institucional `Demanda` e compatibilidade com valores de
  custom fields retornados pela API do Redmine.
- Acompanhamento read-only do workflow institucional no detalhe de demandas, incluindo
  progresso visual, status atual e eventos de retorno extraídos dos journals do Redmine.
- Rota `/demo/workflow` para demonstrar Dashboard → criação → Redmine → acompanhamento.

## [0.3.0a0] - 2026-07-15

### Added

- Identidade visual corporativa e Design System CSS reutilizável para o Portal.
- Polimento UX: microinterações, estados de controles, tooltips e responsividade móvel.
- Fake AI Provider determinístico para artefatos de engenharia de software.
- Arquitetura Clean Architecture, DDD e Ports & Adapters.
- Portal V2 com Dashboard Executivo, Wizard e integração Redmine.
- Bootstrap declarativo e Runtime com CLI e HealthCheck.

### Limitations

- IA, Enterprise Architect e integrações GitHub/GitLab permanecem no roadmap.

### Added

- Preservação de dados e mensagens acessíveis por campo no retorno de validação do
  Wizard de Demandas.
- Resolução de campos personalizados por nome e fallback estruturado no Wizard.
- Página de sucesso do Wizard, resumo consolidado e retorno sanitizado para falhas de escrita.
- Camadas Application e Infrastructure para a plataforma declarativa.
- Parser YAML genérico, modelos declarativos e taxonomia de testes.
- Runtime, ConfigManager, logger, banner, HealthCheck e CLI operacional.
- Módulo Redmine read-only com cliente HTTP, modelos Pydantic e repositórios.

## [0.1.0] - 2026-07-15

### Added

- Fundação Clean Architecture, DDD e Ports & Adapters.
- Contratos para providers, installers, generators, exporters, importers e validators.
- Namespaces para plataformas externas futuras.
- Configuração por ambiente e YAML, CLI, testes, Docker e CI.
