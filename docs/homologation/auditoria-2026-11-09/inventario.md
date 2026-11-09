# Inventário técnico do checkout

Referência de 09/11/2026. [Diagnóstico e baseline](README.md) e [matriz de rastreabilidade](matriz.md).

Inventário obtido por inspeção estática dos arquivos da cópia isolada. As rotas são declaradas em ordem de registro. Classes e funções listadas são pontos de entrada ou símbolos públicos dos arquivos, e sua presença não implica execução em produção.

## Web — 53 rotas declaradas

| Método | Rota | Handler |
| --- | --- | --- |
| GET | `/health/live` | [`health_live`](../../../app/web/main.py#L292) |
| GET | `/health/ready` | [`health_ready`](../../../app/web/main.py#L297) |
| POST | `/demo/role` | [`select_demo_role`](../../../app/web/main.py#L494) |
| GET | `/api/institutional-priority/wsjf` | [`institutional_priority_wsjf`](../../../app/web/main.py#L620) |
| POST | `/demands/{issue_id}/commands` | [`update_demand`](../../../app/web/main.py#L649) |
| GET | `/glossary` | [`institutional_glossary`](../../../app/web/main.py#L941) |
| GET | `/api/search` | [`global_search_api`](../../../app/web/main.py#L950) |
| GET | `/search` | [`global_search`](../../../app/web/main.py#L957) |
| GET | `/my-work` | [`my_work`](../../../app/web/main.py#L967) |
| GET | `/activities` | [`activity_center`](../../../app/web/main.py#L983) |
| GET | `/notifications` | [`notification_center`](../../../app/web/main.py#L1004) |
| POST | `/notifications/{notification_id}/read` | [`notification_mark_read`](../../../app/web/main.py#L1045) |
| POST | `/notifications/read-all` | [`notifications_mark_all_read`](../../../app/web/main.py#L1056) |
| GET | `/notifications/{notification_id}/open` | [`notification_open`](../../../app/web/main.py#L1066) |
| GET | `/` | [`dashboard`](../../../app/web/main.py#L1135) |
| GET | `/demands/new` | [`new_demand`](../../../app/web/main.py#L1170) |
| POST | `/api/demand-drafts` | [`save_demand_draft`](../../../app/web/main.py#L1257) |
| GET | `/demands/drafts/{draft_id}` | [`resume_demand_draft`](../../../app/web/main.py#L1288) |
| POST | `/demands/drafts/{draft_id}/delete` | [`delete_demand_draft`](../../../app/web/main.py#L1379) |
| GET | `/api/projects/{project_id}/demand-options` | [`project_demand_options`](../../../app/web/main.py#L1385) |
| POST | `/demands` | [`create_demand`](../../../app/web/main.py#L1406) |
| GET | `/ai` | [`ai_index`](../../../app/web/main.py#L1837) |
| GET | `/ai/suggestions` | [`ai_suggestions_form`](../../../app/web/main.py#L1846) |
| POST | `/ai/suggestions` | [`ai_suggestions`](../../../app/web/main.py#L1855) |
| GET | `/demands` | [`demands`](../../../app/web/main.py#L1900) |
| GET | `/my-demands` | [`my_demands`](../../../app/web/main.py#L1956) |
| GET | `/demands/kanban-page` | [`demands_kanban_page`](../../../app/web/main.py#L1972) |
| GET | `/demands/kanban-column` | [`demands_kanban_column`](../../../app/web/main.py#L2022) |
| GET | `/api/demands/{issue_id}/kanban-transition` | [`kanban_transition_preview`](../../../app/web/main.py#L2100) |
| GET | `/demands/{issue_id}` | [`demand_detail`](../../../app/web/main.py#L2188) |
| GET | `/demands/{issue_id}/documents/{document_key}` | [`process_document`](../../../app/web/main.py#L2580) |
| GET | `/demands/{issue_id}/documents/{document_key}/print` | [`print_process_document`](../../../app/web/main.py#L2605) |
| GET | `/demands/{issue_id}/documents/{document_key}/pdf` | [`download_process_document`](../../../app/web/main.py#L2624) |
| POST | `/demands/{issue_id}/documents/{document_key}/attach` | [`attach_process_document`](../../../app/web/main.py#L2635) |
| POST | `/demands/{issue_id}/evidence` | [`attach_external_evidence`](../../../app/web/main.py#L2705) |
| GET | `/engineering` | [`engineering`](../../../app/web/main.py#L2790) |
| GET | `/engineering/demands/{issue_id}` | [`engineering_demand`](../../../app/web/main.py#L2814) |
| GET | `/projects/sema` | [`sema_project`](../../../app/web/main.py#L2848) |
| GET | `/projects` | [`projects`](../../../app/web/main.py#L2853) |
| GET | `/portfolio` | [`portfolio`](../../../app/web/main.py#L2869) |
| GET | `/projects/{project_id}` | [`project_cockpit`](../../../app/web/main.py#L2899) |
| GET | `/demo/sema` | [`sema_demo`](../../../app/web/main.py#L2943) |
| GET | `/demo/sema/full-cycle` | [`sema_full_cycle`](../../../app/web/main.py#L2952) |
| GET | `/governance` | [`governance_dashboard`](../../../app/web/main.py#L2961) |
| GET | `/governance/gates` | [`governance_gates`](../../../app/web/main.py#L3010) |
| GET | `/governance/profiles` | [`governance_profiles`](../../../app/web/main.py#L3023) |
| GET | `/governance/inconsistencies` | [`governance_inconsistencies`](../../../app/web/main.py#L3065) |
| GET | `/governance/traceability/{demand_key}` | [`governance_traceability`](../../../app/web/main.py#L3077) |
| GET | `/demands/{issue_id}/traceability` | [`demand_traceability`](../../../app/web/main.py#L3089) |
| GET | `/reports/demands/{demand_key}/print` | [`demand_print_report`](../../../app/web/main.py#L3118) |
| GET | `/demo/workflow` | [`workflow_demo`](../../../app/web/main.py#L3134) |
| GET | `/environment` | [`environment`](../../../app/web/main.py#L3145) |
| GET | `/admin/infrastructure` | [`admin_infrastructure`](../../../app/web/main.py#L3157) |

Rotas automáticas de FastAPI: `/docs`, `/docs/oauth2-redirect`, `/redoc` e `/openapi.json`. Montagem de ativos em `/static`. Middleware central de identidade, CSRF e cabeçalhos em [`operational_headers`](../../../app/web/main.py#L136).

## CLI e operações

- `info`, `version`, `validate`, `doctor`: comandos de sistema em [`system.py`](../../../app/commands/system.py).
- `web`, `bootstrap [--plan/--apply]`, `admin doctor`, `admin validate-container`, `ai doctor/providers/demo`: composição em [`cli.py`](../../../app/cli.py). `bootstrap --apply` pode escrever no Redmine.
- Automação operacional existente. Scripts inspecionados estaticamente, sem execução nesta etapa.
  - [`scripts/apply_redmine_pds20_pilot.rb`](../../../scripts/apply_redmine_pds20_pilot.rb)
  - [`scripts/apply_redmine_suspension_resume.rb`](../../../scripts/apply_redmine_suspension_resume.rb)
  - [`scripts/prepare_rc1_demo.rb`](../../../scripts/prepare_rc1_demo.rb)
  - [`scripts/redmine_consolidation.py`](../../../scripts/redmine_consolidation.py)
  - [`scripts/reset_sema_demo.rb`](../../../scripts/reset_sema_demo.rb)
  - [`scripts/run_rc1_golden_path.py`](../../../scripts/run_rc1_golden_path.py)
  - [`scripts/run_redmine_governance_pilot_evidence.rb`](../../../scripts/run_redmine_governance_pilot_evidence.rb)
  - [`scripts/run_sprint_2_8_validation.rb`](../../../scripts/run_sprint_2_8_validation.rb)
  - [`scripts/seed_sema_demo.rb`](../../../scripts/seed_sema_demo.rb)
  - [`scripts/setup_redmine_governance_pilot.rb`](../../../scripts/setup_redmine_governance_pilot.rb)
  - [`scripts/sql/redmine_consolidation_apply.sql`](../../../scripts/sql/redmine_consolidation_apply.sql)
  - [`scripts/sql/redmine_consolidation_plan.sql`](../../../scripts/sql/redmine_consolidation_plan.sql)
  - [`scripts/sql/redmine_consolidation_source.sql`](../../../scripts/sql/redmine_consolidation_source.sql)
  - [`scripts/validate_rc1_personas.rb`](../../../scripts/validate_rc1_personas.rb)

## Módulos e serviços — 154 arquivos Python

### `app`

| Arquivo | Símbolos / responsabilidade declarada |
| --- | --- |
| [`app/__init__.py`](../../../app/__init__.py) | GovFlow: fundação empresarial para automação de processos de desenvolvimento. |
| [`app/__main__.py`](../../../app/__main__.py) | Ponto de entrada para ``python -m app``. |
| [`app/cli.py`](../../../app/cli.py) | Composição da interface de linha de comando do GovFlow. — `configure_runtime`, `bootstrap`, `web`, `admin_doctor`, `validate_container`, `ai_doctor`, `ai_providers`, `ai_demo`, `main` |

### `app/application`

| Arquivo | Símbolos / responsabilidade declarada |
| --- | --- |
| [`app/application/__init__.py`](../../../app/application/__init__.py) | Camada de aplicação: orquestra casos de uso sem detalhes de infraestrutura. |
| [`app/application/dto/__init__.py`](../../../app/application/dto/__init__.py) | Objetos de transferência de dados entre adaptadores e casos de uso. |
| [`app/application/dto/runtime.py`](../../../app/application/dto/runtime.py) | DTOs imutáveis produzidos pelo Runtime e pelos diagnósticos. — `CheckResult`, `RuntimeInfo` |
| [`app/application/use_cases/__init__.py`](../../../app/application/use_cases/__init__.py) | Casos de uso que coordenarão domínio, portas e transações. |

### `app/bootstrap`

| Arquivo | Símbolos / responsabilidade declarada |
| --- | --- |
| [`app/bootstrap/__init__.py`](../../../app/bootstrap/__init__.py) | Composição de dependências e inicialização da aplicação. |
| [`app/bootstrap/runtime.py`](../../../app/bootstrap/runtime.py) | Composição do Runtime com adaptadores técnicos e sem providers concretos. — `VersionManager`, `Runtime` |
| [`app/bootstrap/sema_bootstrap.py`](../../../app/bootstrap/sema_bootstrap.py) | Bootstrap declarativo e idempotente da configuração SEMA no Redmine. — `BootstrapAction`, `SemaBootstrap` |

### `app/commands`

| Arquivo | Símbolos / responsabilidade declarada |
| --- | --- |
| [`app/commands/__init__.py`](../../../app/commands/__init__.py) | Adaptadores de entrada, incluindo a CLI baseada em Typer. |
| [`app/commands/banner.py`](../../../app/commands/banner.py) | Apresentação visual padronizada do Runtime. — `Banner` |
| [`app/commands/system.py`](../../../app/commands/system.py) | Comandos técnicos que não dependem de integrações externas. — `register_system_commands` |

### `app/core`

| Arquivo | Símbolos / responsabilidade declarada |
| --- | --- |
| [`app/core/__init__.py`](../../../app/core/__init__.py) | Configuração e capacidades transversais. |

### `app/domain`

| Arquivo | Símbolos / responsabilidade declarada |
| --- | --- |
| [`app/domain/__init__.py`](../../../app/domain/__init__.py) | Núcleo do domínio independente de frameworks e infraestrutura. |
| [`app/domain/entities/__init__.py`](../../../app/domain/entities/__init__.py) | Entidades de domínio futuras. |
| [`app/domain/ports/__init__.py`](../../../app/domain/ports/__init__.py) | Portas que definem as dependências permitidas do domínio. |
| [`app/domain/ports/contracts.py`](../../../app/domain/ports/contracts.py) | Interfaces abstratas para adaptadores de infraestrutura. — `Provider`, `Installer`, `Generator`, `Exporter`, `Importer`, `Validator` |

### `app/exporters`

| Arquivo | Símbolos / responsabilidade declarada |
| --- | --- |
| [`app/exporters/__init__.py`](../../../app/exporters/__init__.py) | Adaptadores de exportação, ainda sem implementações. |
| [`app/exporters/base.py`](../../../app/exporters/base.py) | Compatibilidade de importação para a porta de exportação. |

### `app/generators`

| Arquivo | Símbolos / responsabilidade declarada |
| --- | --- |
| [`app/generators/__init__.py`](../../../app/generators/__init__.py) | Adaptadores de geração, ainda sem implementações. |
| [`app/generators/base.py`](../../../app/generators/base.py) | Compatibilidade de importação para a porta de geração. |

### `app/importers`

| Arquivo | Símbolos / responsabilidade declarada |
| --- | --- |
| [`app/importers/__init__.py`](../../../app/importers/__init__.py) | Adaptadores de importação, ainda sem implementações. |
| [`app/importers/base.py`](../../../app/importers/base.py) | Compatibilidade de importação para a porta de importação. |

### `app/infrastructure`

| Arquivo | Símbolos / responsabilidade declarada |
| --- | --- |
| [`app/infrastructure/__init__.py`](../../../app/infrastructure/__init__.py) | Adaptadores técnicos: configuração, parsing, persistência e clientes futuros. |
| [`app/infrastructure/configuration/__init__.py`](../../../app/infrastructure/configuration/__init__.py) | Configuração técnica da aplicação. |
| [`app/infrastructure/configuration/config_manager.py`](../../../app/infrastructure/configuration/config_manager.py) | Resolução de configuração a partir de YAML, ambiente e linha de comando. — `ConfigManager` |
| [`app/infrastructure/configuration/settings.py`](../../../app/infrastructure/configuration/settings.py) | Configuração centralizada por ambiente e arquivos declarativos YAML. — `Settings`, `load_yaml_config`, `get_settings` |
| [`app/infrastructure/health_check.py`](../../../app/infrastructure/health_check.py) | Diagnósticos locais do Runtime, sem dependência de providers concretos. — `HealthCheck` |
| [`app/infrastructure/logging.py`](../../../app/infrastructure/logging.py) | Configuração padronizada de logging para o Runtime. — `StructuredFormatter`, `configure_logger` |
| [`app/infrastructure/notifications/__init__.py`](../../../app/infrastructure/notifications/__init__.py) | Adapters de notificação externa do GovFlow. |
| [`app/infrastructure/notifications/smtp_adapter.py`](../../../app/infrastructure/notifications/smtp_adapter.py) | Adapter SMTP síncrono e opcional para mensagens transacionais simples. — `EmailDeliveryResult`, `SmtpAdapter` |
| [`app/infrastructure/parsers/__init__.py`](../../../app/infrastructure/parsers/__init__.py) | Parsers para formatos externos usados pela plataforma declarativa. |
| [`app/infrastructure/parsers/yaml_parser.py`](../../../app/infrastructure/parsers/yaml_parser.py) | Parser YAML genérico, independente do tipo de recurso declarado. — `parse_yaml_file` |

### `app/installers`

| Arquivo | Símbolos / responsabilidade declarada |
| --- | --- |
| [`app/installers/__init__.py`](../../../app/installers/__init__.py) | Adaptadores de instalação, ainda sem implementações. |
| [`app/installers/base.py`](../../../app/installers/base.py) | Compatibilidade de importação para a porta de instalação. |

### `app/modules`

| Arquivo | Símbolos / responsabilidade declarada |
| --- | --- |
| [`app/modules/__init__.py`](../../../app/modules/__init__.py) | Módulos funcionais independentes do GovFlow. |

### `app/modules/ai`

| Arquivo | Símbolos / responsabilidade declarada |
| --- | --- |
| [`app/modules/ai/__init__.py`](../../../app/modules/ai/__init__.py) | Núcleo desacoplado de IA do GovFlow sem integração externa. |
| [`app/modules/ai/application/service.py`](../../../app/modules/ai/application/service.py) | Orquestra prompts e providers sem conhecer FastAPI ou transporte. — `AiService` |
| [`app/modules/ai/domain/exceptions.py`](../../../app/modules/ai/domain/exceptions.py) | Exceções sem dependência de provider ou transporte. — `AiException`, `ProviderUnavailable`, `PromptException`, `GenerationException` |
| [`app/modules/ai/domain/models.py`](../../../app/modules/ai/domain/models.py) | Contratos tipados para gerações assistidas por IA. — `TokenUsage`, `PromptMetadata`, `AiRequest`, `AiResponse`, `GenerationOptions`, `AiSuggestion`, `AiGenerationResult` |
| [`app/modules/ai/prompts/builder.py`](../../../app/modules/ai/prompts/builder.py) | Constrói prompts estruturados sem conhecer providers. — `PromptResult`, `PromptBuilder` |
| [`app/modules/ai/prompts/context.py`](../../../app/modules/ai/prompts/context.py) | Contexto institucional independente de LLM. — `PromptContext` |
| [`app/modules/ai/prompts/registry.py`](../../../app/modules/ai/prompts/registry.py) | Catálogo local de templates institucionais. — `PromptRegistry` |
| [`app/modules/ai/prompts/render.py`](../../../app/modules/ai/prompts/render.py) | Renderização mínima de placeholders {{variavel}}, sem Jinja. — `PromptRender` |
| [`app/modules/ai/prompts/templates.py`](../../../app/modules/ai/prompts/templates.py) | Modelos de templates versionados. — `PromptTemplate` |
| [`app/modules/ai/providers/__init__.py`](../../../app/modules/ai/providers/__init__.py) | Inicialização de pacote ou espaço reservado |
| [`app/modules/ai/providers/base.py`](../../../app/modules/ai/providers/base.py) | Porta para fornecedores de IA. — `AiProvider` |
| [`app/modules/ai/providers/fake.py`](../../../app/modules/ai/providers/fake.py) | Provider local, determinístico e estruturado para engenharia de software. — `FakeProvider` |
| [`app/modules/ai/providers/registry.py`](../../../app/modules/ai/providers/registry.py) | Registro de providers de IA disponíveis localmente. — `ProviderRegistry` |

### `app/modules/engineering`

| Arquivo | Símbolos / responsabilidade declarada |
| --- | --- |
| [`app/modules/engineering/__init__.py`](../../../app/modules/engineering/__init__.py) | Domínio de rastreabilidade de engenharia. |
| [`app/modules/engineering/application.py`](../../../app/modules/engineering/application.py) | `EnsureEngineeringPackageForDemand` |
| [`app/modules/engineering/domain.py`](../../../app/modules/engineering/domain.py) | `EngineeringArtifactDTO`, `EngineeringPackageDTO`, `TraceabilityDTO`, `EngineeringHealthDTO`, `EngineeringRepositoryPort` |
| [`app/modules/engineering/enterprise_architect.py`](../../../app/modules/engineering/enterprise_architect.py) | Adapter HTTP para o Enterprise Architect Integration Agent. — `EnterpriseArchitectRepository` |
| [`app/modules/engineering/exceptions.py`](../../../app/modules/engineering/exceptions.py) | Erros sanitizados da integração de Engenharia. — `EngineeringIntegrationError`, `EngineeringUnavailableError`, `EngineeringContractError`, `EngineeringAuthenticationError` |
| [`app/modules/engineering/providers.py`](../../../app/modules/engineering/providers.py) | `DemoEnterpriseArchitectProvider` |
| [`app/modules/engineering/service.py`](../../../app/modules/engineering/service.py) | Composição declarativa da POC de engenharia. — `EnterpriseArchitectUnavailableError`, `EngineeringService` |

### `app/modules/governance`

| Arquivo | Símbolos / responsabilidade declarada |
| --- | --- |
| [`app/modules/governance/__init__.py`](../../../app/modules/governance/__init__.py) | Inicialização de pacote ou espaço reservado |
| [`app/modules/governance/domain.py`](../../../app/modules/governance/domain.py) | `GateState`, `PendingItem`, `GovernanceGate`, `TraceabilityRow`, `TraceabilityCoverage`, `GovernanceSnapshot`, `Inconsistency` |
| [`app/modules/governance/service.py`](../../../app/modules/governance/service.py) | `GovernanceService` |

### `app/modules/identity`

| Arquivo | Símbolos / responsabilidade declarada |
| --- | --- |
| [`app/modules/identity/__init__.py`](../../../app/modules/identity/__init__.py) | Identidade e autorização desacopladas do provedor institucional futuro. |
| [`app/modules/identity/authorization.py`](../../../app/modules/identity/authorization.py) | Identidade vinculada ao Redmine e política central de autorização. — `DemoRole`, `ProjectRoleAssignment`, `CurrentUser`, `AuthorizationService` |
| [`app/modules/identity/service.py`](../../../app/modules/identity/service.py) | Provider de identidade desacoplado, sessão assinada e vínculo com o Redmine. — `IdentityClaim`, `IdentityResolution`, `IdentitySessionCodec`, `TrustedHeaderIdentityProvider`, `IdentityService` |

### `app/modules/redmine`

| Arquivo | Símbolos / responsabilidade declarada |
| --- | --- |
| [`app/modules/redmine/__init__.py`](../../../app/modules/redmine/__init__.py) | Módulo read-only para consulta à API REST do Redmine. |
| [`app/modules/redmine/admin/__init__.py`](../../../app/modules/redmine/admin/__init__.py) | Infraestrutura read-only de administração do Redmine. |
| [`app/modules/redmine/admin/detector.py`](../../../app/modules/redmine/admin/detector.py) | Detecção somente-leitura de containers Redmine via Docker inspect. — `ContainerStatus`, `ContainerDetector`, `AdminDoctor` |
| [`app/modules/redmine/application/__init__.py`](../../../app/modules/redmine/application/__init__.py) | Casos de uso e modelos de aplicação do módulo Redmine. |
| [`app/modules/redmine/application/command_service.py`](../../../app/modules/redmine/application/command_service.py) | Comandos confirmados pelo Redmine, sem base local concorrente. — `RedmineCommandService` |
| [`app/modules/redmine/application/demand_service.py`](../../../app/modules/redmine/application/demand_service.py) | Caso de uso para criação controlada de uma demanda no Redmine. — `DemandInput`, `CreateDemandUseCase` |
| [`app/modules/redmine/application/demand_tracker_resolver.py`](../../../app/modules/redmine/application/demand_tracker_resolver.py) | Resolução segura do tracker institucional de demandas. — `DemandTrackerNotFoundError`, `DemandTrackerResolver` |
| [`app/modules/redmine/application/evidence_service.py`](../../../app/modules/redmine/application/evidence_service.py) | Caso de uso para anexação confirmada de evidências na issue oficial. — `EvidenceFile`, `ConfirmedEvidence`, `FailedEvidence`, `EvidenceAttachmentResult`, `AttachEvidenceUseCase` |
| [`app/modules/redmine/application/gate_service.py`](../../../app/modules/redmine/application/gate_service.py) | Avaliação central dos gates PDS contra dados confirmados pelo Redmine. — `GateState`, `GateBlockedError`, `GateException`, `GateRequirement`, `GateEvaluation`, `GateService` |
| [`app/modules/redmine/application/governed_operations_service.py`](../../../app/modules/redmine/application/governed_operations_service.py) | Operações institucionais que exigem contexto antes de alterar uma issue. — `GovernedOperationsService` |
| [`app/modules/redmine/application/issue_classification_service.py`](../../../app/modules/redmine/application/issue_classification_service.py) | Classificação segura e centralizada entre PDS 2.0 e legado SEMA. — `IssueClassification`, `IssueClassificationPolicy`, `IssueClassificationService` |
| [`app/modules/redmine/application/models.py`](../../../app/modules/redmine/application/models.py) | Modelos Pydantic para respostas read-only da API do Redmine. — `RedmineModel`, `User`, `UserMembershipRole`, `UserMembership`, `UserDetails`, `Project`, `Tracker`, `Role`, `IssueStatus`, `CustomField`, `ProjectCustomFieldReference`, `ProjectDetails`, `ProjectMember`, `ProjectMembership`, `ProjectAssignee`, `ProjectCategory`, `ProjectVersion`, `ProjectDemandCompatibility`, `ProjectDemandOptions`, `IssuePriority`, `Plugin`, `Attachment`, `Issue`, `IssuePage`, `ProjectPage`, `CreatedIssue`, `RedmineOverview` |
| [`app/modules/redmine/application/pds_diagnostic_service.py`](../../../app/modules/redmine/application/pds_diagnostic_service.py) | Diagnóstico declarativo da cobertura PDS frente aos statuses do Redmine. — `PdsWorkflowDiagnostic`, `PdsDiagnosticService` |
| [`app/modules/redmine/application/project_demand_options_service.py`](../../../app/modules/redmine/application/project_demand_options_service.py) | Consolidação read-only de opções de demanda por projeto. — `ProjectNotFoundError`, `ProjectDemandOptionsService` |
| [`app/modules/redmine/application/read_service.py`](../../../app/modules/redmine/application/read_service.py) | Caso de uso de leitura que produz o resumo do Redmine para o Runtime. — `RedmineReadService` |
| [`app/modules/redmine/application/suspension_service.py`](../../../app/modules/redmine/application/suspension_service.py) | Origem auditável do estado transversal Suspensa. — `SuspensionContext`, `SuspensionService` |
| [`app/modules/redmine/application/workflow_service.py`](../../../app/modules/redmine/application/workflow_service.py) | Transições institucionais resolvidas contra o catálogo real do Redmine. — `WorkflowTransitionError`, `TransitionResult`, `RedmineWorkflowService` |
| [`app/modules/redmine/client/__init__.py`](../../../app/modules/redmine/client/__init__.py) | Cliente HTTP exclusivamente read-only da API Redmine. |
| [`app/modules/redmine/client/pagination.py`](../../../app/modules/redmine/client/pagination.py) | Paginação centralizada e defensiva para coleções da API Redmine. — `RedminePaginationError`, `RedminePage`, `RedminePaginator` |
| [`app/modules/redmine/client/redmine_client.py`](../../../app/modules/redmine/client/redmine_client.py) | Cliente HTTP que permite exclusivamente requisições GET ao Redmine. — `RedmineClient` |
| [`app/modules/redmine/domain/__init__.py`](../../../app/modules/redmine/domain/__init__.py) | Conceitos de domínio do módulo Redmine. |
| [`app/modules/redmine/domain/exceptions.py`](../../../app/modules/redmine/domain/exceptions.py) | Exceções de domínio para operações de issue no Redmine. — `RedmineIssueCreationError`, `RedmineIssueUpdateError` |
| [`app/modules/redmine/infrastructure/__init__.py`](../../../app/modules/redmine/infrastructure/__init__.py) | Infraestrutura de diagnóstico read-only do módulo Redmine. |
| [`app/modules/redmine/infrastructure/doctor.py`](../../../app/modules/redmine/infrastructure/doctor.py) | Conversão do resumo Redmine em verificações compreensíveis pelo Runtime. — `redmine_doctor_checks` |
| [`app/modules/redmine/infrastructure/operational_diagnostics.py`](../../../app/modules/redmine/infrastructure/operational_diagnostics.py) | Telemetria mínima do processo, sem persistir cópias de issues ou segredos. — `RedmineOperationSnapshot`, `RedmineOperationalDiagnostics` |
| [`app/modules/redmine/providers/__init__.py`](../../../app/modules/redmine/providers/__init__.py) | Provider read-only que compõe os repositórios Redmine. |
| [`app/modules/redmine/providers/issue_writer.py`](../../../app/modules/redmine/providers/issue_writer.py) | Provider de escrita limitado à criação de issues. — `AttachmentUploadResult`, `IssueWriter` |
| [`app/modules/redmine/providers/redmine_provider.py`](../../../app/modules/redmine/providers/redmine_provider.py) | Composição read-only dos repositórios da integração Redmine. — `RedmineProvider` |
| [`app/modules/redmine/repositories/__init__.py`](../../../app/modules/redmine/repositories/__init__.py) | Repositórios read-only para recursos da API Redmine. |
| [`app/modules/redmine/repositories/resources.py`](../../../app/modules/redmine/repositories/resources.py) | Repositórios especializados que delegam somente consultas ao cliente Redmine. — `UsersRepository`, `ProjectsRepository`, `ProjectMembershipsRepository`, `TrackersRepository`, `RolesRepository`, `IssueStatusesRepository`, `CustomFieldsRepository`, `IssuePrioritiesRepository`, `IssuesRepository`, `PluginsRepository` |

### `app/providers`

| Arquivo | Símbolos / responsabilidade declarada |
| --- | --- |
| [`app/providers/__init__.py`](../../../app/providers/__init__.py) | Adaptadores de saída organizados por plataforma, ainda sem implementações. |
| [`app/providers/azure_devops/__init__.py`](../../../app/providers/azure_devops/__init__.py) | Namespace reservado para o adaptador Azure DevOps. |
| [`app/providers/base.py`](../../../app/providers/base.py) | Compatibilidade de importação para a porta de provedores. |
| [`app/providers/docker/__init__.py`](../../../app/providers/docker/__init__.py) | Namespace reservado para o adaptador Docker. |
| [`app/providers/enterprise_architect/__init__.py`](../../../app/providers/enterprise_architect/__init__.py) | Namespace reservado para o adaptador Enterprise Architect. |
| [`app/providers/github/__init__.py`](../../../app/providers/github/__init__.py) | Namespace reservado para o adaptador GitHub. |
| [`app/providers/gitlab/__init__.py`](../../../app/providers/gitlab/__init__.py) | Namespace reservado para o adaptador GitLab. |
| [`app/providers/jira/__init__.py`](../../../app/providers/jira/__init__.py) | Namespace reservado para o adaptador Jira. |
| [`app/providers/openproject/__init__.py`](../../../app/providers/openproject/__init__.py) | Namespace reservado para o adaptador OpenProject. |
| [`app/providers/redmine/__init__.py`](../../../app/providers/redmine/__init__.py) | Namespace reservado para o adaptador Redmine. |
| [`app/providers/sonarqube/__init__.py`](../../../app/providers/sonarqube/__init__.py) | Namespace reservado para o adaptador SonarQube. |

### `app/services`

| Arquivo | Símbolos / responsabilidade declarada |
| --- | --- |
| [`app/services/__init__.py`](../../../app/services/__init__.py) | Casos de uso da aplicação, ainda sem regras de negócio implementadas. |

### `app/templates`

| Arquivo | Símbolos / responsabilidade declarada |
| --- | --- |
| [`app/templates/__init__.py`](../../../app/templates/__init__.py) | Módulos de modelos declarativos do Processo de Desenvolvimento de Software. |
| [`app/templates/checklists/__init__.py`](../../../app/templates/checklists/__init__.py) | Modelos declarativos de checklists. |
| [`app/templates/dashboards/__init__.py`](../../../app/templates/dashboards/__init__.py) | Modelos declarativos de dashboards. |
| [`app/templates/fields/__init__.py`](../../../app/templates/fields/__init__.py) | Modelos declarativos de campos. |
| [`app/templates/projects/__init__.py`](../../../app/templates/projects/__init__.py) | Modelos declarativos de projetos. |
| [`app/templates/prompts/__init__.py`](../../../app/templates/prompts/__init__.py) | Modelos declarativos de prompts. |
| [`app/templates/roles/__init__.py`](../../../app/templates/roles/__init__.py) | Modelos declarativos de papéis. |
| [`app/templates/trackers/__init__.py`](../../../app/templates/trackers/__init__.py) | Modelos declarativos de trackers. |
| [`app/templates/workflow/__init__.py`](../../../app/templates/workflow/__init__.py) | Modelos declarativos de fluxo de trabalho. |

### `app/validators`

| Arquivo | Símbolos / responsabilidade declarada |
| --- | --- |
| [`app/validators/__init__.py`](../../../app/validators/__init__.py) | Adaptadores de validação, ainda sem implementações. |
| [`app/validators/base.py`](../../../app/validators/base.py) | Compatibilidade de importação para a porta de validação. |

### `app/web`

| Arquivo | Símbolos / responsabilidade declarada |
| --- | --- |
| [`app/web/__init__.py`](../../../app/web/__init__.py) | Adaptador web server-side do GovFlow. |
| [`app/web/main.py`](../../../app/web/main.py) | MVP FastAPI que consome casos de uso, sem acoplar templates ao cliente HTTP. — `rotas e middleware acima` |
| [`app/web/security.py`](../../../app/web/security.py) | Proteções de origem para operações web que usam identidade por cookie. — `csrf_source_allowed` |

### `app/web/dto`

| Arquivo | Símbolos / responsabilidade declarada |
| --- | --- |
| [`app/web/dto/__init__.py`](../../../app/web/dto/__init__.py) | DTOs puros usados pelos fluxos de apresentação do Portal. |
| [`app/web/dto/demand_wizard.py`](../../../app/web/dto/demand_wizard.py) | Contratos tipados do futuro Centro Inteligente de Registro de Demandas. — `DemandOrigin`, `DemandNeed`, `DemandClassification`, `DemandSummary`, `AiSuggestion`, `RequirementSuggestion`, `AcceptanceCriteriaSuggestion`, `TaskSuggestion` |

### `app/web/services`

| Arquivo | Símbolos / responsabilidade declarada |
| --- | --- |
| [`app/web/services/__init__.py`](../../../app/web/services/__init__.py) | Serviços de apresentação do Portal GovFlow. |
| [`app/web/services/acceptance_criteria_service.py`](../../../app/web/services/acceptance_criteria_service.py) | Critérios de aceite estruturados persistidos no campo Redmine já existente. — `AcceptanceCriterion`, `AcceptanceCriteriaValidationError`, `AcceptanceCriteriaService` |
| [`app/web/services/checklist_progress_service.py`](../../../app/web/services/checklist_progress_service.py) | Consolida o estado dos checklists institucionais retornados pelo Redmine. — `ChecklistProgress`, `ChecklistItem`, `ChecklistProgressService` |
| [`app/web/services/custom_field_mapping_service.py`](../../../app/web/services/custom_field_mapping_service.py) | Mapeamento puro de campos personalizados do Redmine por nome exato normalizado. — `CustomFieldMapping`, `CustomFieldResolution`, `CustomFieldMappingService` |
| [`app/web/services/dashboard_service.py`](../../../app/web/services/dashboard_service.py) | Agregação resiliente e paginada dos dados executivos do Dashboard. — `DashboardData`, `WorkflowStageData`, `DashboardService` |
| [`app/web/services/demand_center_service.py`](../../../app/web/services/demand_center_service.py) | Serviços de consulta e apresentação da Central de Demandas. — `DemandFilters`, `DemandView`, `JournalView`, `RelationView`, `AttachmentView`, `DemandDetailView`, `DemandCenterData`, `DemandDetailData`, `DemandCenterService` |
| [`app/web/services/demand_draft_service.py`](../../../app/web/services/demand_draft_service.py) | `DemandDraft`, `DemandDraftService` |
| [`app/web/services/demand_email_service.py`](../../../app/web/services/demand_email_service.py) | Notificação de demonstração para uma nova demanda aguardando triagem. — `NewDemandTriageEmail`, `DemandEmailService` |
| [`app/web/services/demand_health_service.py`](../../../app/web/services/demand_health_service.py) | Síntese consultiva da demanda a partir da issue oficial do Redmine. — `DemandHealth`, `DemandHealthService` |
| [`app/web/services/demand_project_catalog_service.py`](../../../app/web/services/demand_project_catalog_service.py) | `ProjectDemandEligibility`, `DemandProjectCatalog`, `DemandProjectCatalogService` |
| [`app/web/services/demand_quality_service.py`](../../../app/web/services/demand_quality_service.py) | `QualityAlert`, `DemandQualityService` |
| [`app/web/services/demand_registration_validation_service.py`](../../../app/web/services/demand_registration_validation_service.py) | `DemandRegistrationValidationResult`, `DemandRegistrationValidationService` |
| [`app/web/services/demand_traceability_service.py`](../../../app/web/services/demand_traceability_service.py) | Projeção consultiva do PDS a partir da issue oficial do Redmine. — `TraceabilityView`, `DemandTraceabilityService` |
| [`app/web/services/demand_validation_service.py`](../../../app/web/services/demand_validation_service.py) | Validação pura dos identificadores recebidos pelo futuro POST do wizard. — `DemandValidationResult`, `DemandValidationService` |
| [`app/web/services/demand_wizard_service.py`](../../../app/web/services/demand_wizard_service.py) | Serviço puro de consolidação do wizard, sem dependências externas. — `DemandWizardService` |
| [`app/web/services/evidence_upload_service.py`](../../../app/web/services/evidence_upload_service.py) | Validação pura de evidências externas antes do envio ao Redmine. — `EvidencePolicy`, `EvidenceValidationError`, `EvidenceBatchValidationError`, `EvidenceUploadService` |
| [`app/web/services/guided_experience_service.py`](../../../app/web/services/guided_experience_service.py) | Conteúdo institucional reutilizável para orientação contextual. — `PageGuide`, `GuidedExperienceService` |
| [`app/web/services/institutional_catalog_service.py`](../../../app/web/services/institutional_catalog_service.py) | `InstitutionalCatalogs`, `InstitutionalCatalogService` |
| [`app/web/services/institutional_form_service.py`](../../../app/web/services/institutional_form_service.py) | Formulários declarativos das decisões do ciclo institucional. — `InstitutionalField`, `InstitutionalForm`, `InstitutionalRecord`, `InstitutionalFormValidationError`, `InstitutionalFormService` |
| [`app/web/services/institutional_priority_service.py`](../../../app/web/services/institutional_priority_service.py) | Cálculo e recomendação centralizados do WSJF institucional. — `InstitutionalPriorityValidationError`, `InstitutionalPriority`, `InstitutionalPriorityService` |
| [`app/web/services/kanban_service.py`](../../../app/web/services/kanban_service.py) | Projeção Kanban do workflow PDS oficial, sem estado próprio. — `KanbanColumn`, `KanbanCard`, `KanbanBoard`, `KanbanTransitionPreview`, `KanbanService` |
| [`app/web/services/management_dashboard_service.py`](../../../app/web/services/management_dashboard_service.py) | Indicadores gerenciais derivados exclusivamente das issues PDS do Redmine. — `IndicatorDefinition`, `DashboardFilters`, `Metric`, `Distribution`, `ProjectPortfolioRow`, `DashboardOptions`, `ManagementDashboard`, `ManagementDashboardService` |
| [`app/web/services/my_work_service.py`](../../../app/web/services/my_work_service.py) | Fila operacional real por persona, consultada no Redmine. — `WorkItem`, `MyWorkData`, `MyWorkService` |
| [`app/web/services/notification_projection.py`](../../../app/web/services/notification_projection.py) | Traduz journals e dados confirmados do Redmine em notificações internas. — `EventSpec`, `NotificationProjection` |
| [`app/web/services/notification_service.py`](../../../app/web/services/notification_service.py) | Central de notificações baseada exclusivamente no Redmine confirmado. — `NotificationService` |
| [`app/web/services/notification_store.py`](../../../app/web/services/notification_store.py) | Projeção local de eventos Redmine e estado de leitura por destinatário. — `Notification`, `NotificationStore` |
| [`app/web/services/operation_ledger.py`](../../../app/web/services/operation_ledger.py) | Reserva durável para impedir recriação após reenvio incerto do navegador. — `OperationLedger` |
| [`app/web/services/permissions_service.py`](../../../app/web/services/permissions_service.py) | Projeções somente leitura das regras reais de identidade, RBAC e PDS. — `PermissionActionView`, `RolePermissionView`, `MembershipView`, `UserPermissionView`, `DemandPermissionView`, `PermissionCatalogService` |
| [`app/web/services/process_document_service.py`](../../../app/web/services/process_document_service.py) | Documentos institucionais gerados sempre a partir da issue Redmine vigente. — `DocumentDefinition`, `ProcessDocumentView`, `DocumentVersionView`, `DocumentSection`, `ProcessDocumentData`, `ProcessDocumentService` |
| [`app/web/services/product_experience_service.py`](../../../app/web/services/product_experience_service.py) | Visões proativas derivadas exclusivamente dos dados disponíveis no GovFlow. — `ExperienceItem`, `ProductExperienceService` |
| [`app/web/services/project_center_service.py`](../../../app/web/services/project_center_service.py) | Visões eficientes e read-only do catálogo real de projetos do Redmine. — `ProjectSummary`, `ProjectCenter`, `ProjectDetail`, `ProjectCenterService` |
| [`app/web/services/role_experience_service.py`](../../../app/web/services/role_experience_service.py) | Composição da experiência institucional por papel de demonstração. — `RoleExperience`, `ContextualAction`, `RoleExperienceService` |
| [`app/web/services/workflow_progress_service.py`](../../../app/web/services/workflow_progress_service.py) | Transforma status e journals do Redmine em acompanhamento institucional. — `WorkflowStep`, `WorkflowEvent`, `WorkflowProgress`, `WorkflowProgressService` |

## Configurações

Os arquivos de exemplo e a configuração declarativa compõem o inventário. Valores da configuração local e segredos ficam fora deste registro.

| Arquivo | Tipo declarativo ou chaves de primeiro nível |
| --- | --- |
| [`config.example.yaml`](../../../config.example.yaml) | app_name, log_level, redmine_url, demo_mode, presentation_mode, identity_provider, identity_trusted_proxy, identity_header_login, identity_session_secret, identity_session_cookie, identity_session_ttl, redmine_api_key, redmine_tracker_id |
| [`configs/integrations/ea_agent_openapi.yaml`](../../../configs/integrations/ea_agent_openapi.yaml) | openapi, info, servers, security, paths, components |
| [`configs/models/project.yaml`](../../../configs/models/project.yaml) | Project |
| [`configs/models/resource.yaml`](../../../configs/models/resource.yaml) | Resource |
| [`configs/models/workflow.yaml`](../../../configs/models/workflow.yaml) | Workflow |
| [`configs/sema/agile_eligibility.yaml`](../../../configs/sema/agile_eligibility.yaml) | AgileEligibilityPolicy |
| [`configs/sema/bootstrap.yaml`](../../../configs/sema/bootstrap.yaml) | Bootstrap |
| [`configs/sema/catalogs.yaml`](../../../configs/sema/catalogs.yaml) | GovFlowCatalogs |
| [`configs/sema/custom_fields.yaml`](../../../configs/sema/custom_fields.yaml) | IssueCustomFieldList |
| [`configs/sema/demo/golden_path.yaml`](../../../configs/sema/demo/golden_path.yaml) | SemaDemoGoldenPath |
| [`configs/sema/engineering_traceability_demo.yaml`](../../../configs/sema/engineering_traceability_demo.yaml) | EngineeringTraceability |
| [`configs/sema/identity_role_mapping.yaml`](../../../configs/sema/identity_role_mapping.yaml) | IdentityRoleMapping |
| [`configs/sema/issue_classification.yaml`](../../../configs/sema/issue_classification.yaml) | IssueClassificationPolicy |
| [`configs/sema/pds_gates.yaml`](../../../configs/sema/pds_gates.yaml) | PdsGatePolicy |
| [`configs/sema/pds_transitions.yaml`](../../../configs/sema/pds_transitions.yaml) | PdsTransitionMatrix |
| [`configs/sema/pds_workflow.yaml`](../../../configs/sema/pds_workflow.yaml) | RedmineWorkflowMapping |
| [`configs/sema/pilot/governance_pilot.yaml`](../../../configs/sema/pilot/governance_pilot.yaml) | RedmineGovernancePilot |
| [`configs/sema/pilot/pds20_parametrization.yaml`](../../../configs/sema/pilot/pds20_parametrization.yaml) | RedminePds20Pilot |
| [`configs/sema/priorities.yaml`](../../../configs/sema/priorities.yaml) | IssuePriorityList |
| [`configs/sema/process_forms.yaml`](../../../configs/sema/process_forms.yaml) | InstitutionalProcessForms |
| [`configs/sema/project.yaml`](../../../configs/sema/project.yaml) | Project |
| [`configs/sema/roles.yaml`](../../../configs/sema/roles.yaml) | RoleList |
| [`configs/sema/statuses.yaml`](../../../configs/sema/statuses.yaml) | IssueStatusList |
| [`configs/sema/trackers.yaml`](../../../configs/sema/trackers.yaml) | TrackerList |

### Variáveis técnicas (36 campos de Settings)

Precedência declarada: CLI → ambiente → YAML → defaults. `.env.example` é um modelo. O campo pode estar ausente do modelo e continuar válido em Settings.

| Campo | Variável | Em `.env.example` |
| --- | --- | --- |
| `app_name` | `GOVFLOW_APP_NAME` | Sim |
| `log_level` | `GOVFLOW_LOG_LEVEL` | Sim |
| `config_file` | `GOVFLOW_CONFIG_FILE` | Sim |
| `redmine_url` | `GOVFLOW_REDMINE_URL` | Sim |
| `redmine_api_key` | `GOVFLOW_REDMINE_API_KEY` | Sim |
| `redmine_tracker_id` | `GOVFLOW_REDMINE_TRACKER_ID` | Sim |
| `redmine_tracker_name` | `GOVFLOW_REDMINE_TRACKER_NAME` | — |
| `upload_max_file_size` | `GOVFLOW_UPLOAD_MAX_FILE_SIZE` | Sim |
| `upload_max_files` | `GOVFLOW_UPLOAD_MAX_FILES` | Sim |
| `upload_max_total_size` | `GOVFLOW_UPLOAD_MAX_TOTAL_SIZE` | Sim |
| `engineering_provider` | `GOVFLOW_ENGINEERING_PROVIDER` | Sim |
| `demo_mode` | `GOVFLOW_DEMO_MODE` | Sim |
| `presentation_mode` | `GOVFLOW_PRESENTATION_MODE` | — |
| `identity_provider` | `GOVFLOW_IDENTITY_PROVIDER` | Sim |
| `identity_trusted_proxy` | `GOVFLOW_IDENTITY_TRUSTED_PROXY` | Sim |
| `identity_header_login` | `GOVFLOW_IDENTITY_HEADER_LOGIN` | Sim |
| `identity_session_secret` | `GOVFLOW_IDENTITY_SESSION_SECRET` | Sim |
| `identity_session_cookie` | `GOVFLOW_IDENTITY_SESSION_COOKIE` | Sim |
| `identity_session_ttl` | `GOVFLOW_IDENTITY_SESSION_TTL` | Sim |
| `enterprise_architect_model_path` | `GOVFLOW_ENTERPRISE_ARCHITECT_MODEL_PATH` | — |
| `enterprise_architect_endpoint` | `GOVFLOW_ENTERPRISE_ARCHITECT_ENDPOINT` | Sim |
| `enterprise_architect_token` | `GOVFLOW_ENTERPRISE_ARCHITECT_TOKEN` | Sim |
| `enterprise_architect_timeout` | `GOVFLOW_ENTERPRISE_ARCHITECT_TIMEOUT` | Sim |
| `enterprise_architect_verify_tls` | `GOVFLOW_ENTERPRISE_ARCHITECT_VERIFY_TLS` | Sim |
| `enterprise_architect_circuit_failures` | `GOVFLOW_ENTERPRISE_ARCHITECT_CIRCUIT_FAILURES` | — |
| `enterprise_architect_circuit_reset_seconds` | `GOVFLOW_ENTERPRISE_ARCHITECT_CIRCUIT_RESET_SECONDS` | — |
| `smtp_enabled` | `GOVFLOW_SMTP_ENABLED` | Sim |
| `smtp_host` | `GOVFLOW_SMTP_HOST` | Sim |
| `smtp_port` | `GOVFLOW_SMTP_PORT` | Sim |
| `smtp_user` | `GOVFLOW_SMTP_USER` | Sim |
| `smtp_password` | `GOVFLOW_SMTP_PASSWORD` | Sim |
| `smtp_from` | `GOVFLOW_SMTP_FROM` | Sim |
| `smtp_tls` | `GOVFLOW_SMTP_TLS` | Sim |
| `smtp_timeout` | `GOVFLOW_SMTP_TIMEOUT` | Sim |
| `demo_email_recipient` | `GOVFLOW_DEMO_EMAIL_RECIPIENT` | Sim |
| `notification_store_path` | `GOVFLOW_NOTIFICATION_STORE_PATH` | — |

### Dependências e instalação

- Build — `hatchling>=1.27`.
- Runtime — `fastapi>=0.115,<1`, `httpx>=0.28,<1`, `jinja2>=3.1,<4`, `pydantic>=2.10,<3`, `pydantic-settings>=2.7,<3`, `python-multipart>=0.0.20,<1`, `PyYAML>=6.0.2,<7`, `reportlab>=4.2,<5`, `rich>=13.9,<14`, `typer>=0.15,<1`, `uvicorn>=0.34,<1`.
- Desenvolvimento — `pytest>=8.3,<9`, `pytest-cov>=6.0,<7`, `ruff>=0.9,<1`.
- [`pyproject.toml`](../../../pyproject.toml), [`Dockerfile`](../../../Dockerfile), [`.dockerignore`](../../../.dockerignore), [CI](../../../.github/workflows/ci.yml). A baseline local usa dependências previamente instaladas.

## Testes existentes — 92 arquivos

Contagens por arquivo extraídas dos XML JUnit das duas execuções. A ordem é aprovados / falhas ou erros / ignorados. Parametrizações contam como casos distintos.

| Arquivo | Sem configuração local | Demo explícito |
| --- | ---: | ---: |
| [`tests/functional/test_analysis_prioritization_planning.py`](../../../tests/functional/test_analysis_prioritization_planning.py) | 4 / 1 / 0 | 5 / 0 / 0 |
| [`tests/functional/test_dashboard_page.py`](../../../tests/functional/test_dashboard_page.py) | 0 / 3 / 0 | 3 / 0 / 0 |
| [`tests/functional/test_demand_center.py`](../../../tests/functional/test_demand_center.py) | 11 / 17 / 0 | 28 / 0 / 0 |
| [`tests/functional/test_demand_registration_stabilization.py`](../../../tests/functional/test_demand_registration_stabilization.py) | 2 / 1 / 0 | 3 / 0 / 0 |
| [`tests/functional/test_demand_success_page.py`](../../../tests/functional/test_demand_success_page.py) | 0 / 2 / 0 | 2 / 0 / 0 |
| [`tests/functional/test_demand_wizard_page.py`](../../../tests/functional/test_demand_wizard_page.py) | 3 / 4 / 0 | 7 / 0 / 0 |
| [`tests/functional/test_demand_wizard_submission.py`](../../../tests/functional/test_demand_wizard_submission.py) | 0 / 2 / 0 | 2 / 0 / 0 |
| [`tests/functional/test_engineering_page.py`](../../../tests/functional/test_engineering_page.py) | 0 / 1 / 0 | 1 / 0 / 0 |
| [`tests/functional/test_governance_pages.py`](../../../tests/functional/test_governance_pages.py) | 1 / 6 / 0 | 7 / 0 / 0 |
| [`tests/functional/test_kanban_pds.py`](../../../tests/functional/test_kanban_pds.py) | 14 / 0 / 0 | 14 / 0 / 0 |
| [`tests/functional/test_management_dashboard.py`](../../../tests/functional/test_management_dashboard.py) | 1 / 0 / 0 | 1 / 0 / 0 |
| [`tests/functional/test_notifications.py`](../../../tests/functional/test_notifications.py) | 1 / 1 / 0 | 1 / 1 / 0 |
| [`tests/functional/test_operational_health.py`](../../../tests/functional/test_operational_health.py) | 7 / 0 / 0 | 7 / 0 / 0 |
| [`tests/functional/test_permissions_pages.py`](../../../tests/functional/test_permissions_pages.py) | 4 / 0 / 0 | 4 / 0 / 0 |
| [`tests/functional/test_presentation_polish.py`](../../../tests/functional/test_presentation_polish.py) | 2 / 3 / 0 | 5 / 0 / 0 |
| [`tests/functional/test_process_documents.py`](../../../tests/functional/test_process_documents.py) | 5 / 0 / 0 | 5 / 0 / 0 |
| [`tests/functional/test_product_experience_v5.py`](../../../tests/functional/test_product_experience_v5.py) | 0 / 5 / 0 | 5 / 0 / 0 |
| [`tests/functional/test_product_experience_v6.py`](../../../tests/functional/test_product_experience_v6.py) | 6 / 0 / 0 | 6 / 0 / 0 |
| [`tests/functional/test_project_demand_options.py`](../../../tests/functional/test_project_demand_options.py) | 0 / 5 / 0 | 5 / 0 / 0 |
| [`tests/functional/test_projects_center.py`](../../../tests/functional/test_projects_center.py) | 0 / 3 / 0 | 3 / 0 / 0 |
| [`tests/functional/test_rc1_release_security.py`](../../../tests/functional/test_rc1_release_security.py) | 7 / 0 / 0 | 7 / 0 / 0 |
| [`tests/functional/test_real_identity_queues.py`](../../../tests/functional/test_real_identity_queues.py) | 2 / 0 / 0 | 2 / 0 / 0 |
| [`tests/functional/test_redmine_commands.py`](../../../tests/functional/test_redmine_commands.py) | 5 / 0 / 0 | 5 / 0 / 0 |
| [`tests/functional/test_sema_demo_pages.py`](../../../tests/functional/test_sema_demo_pages.py) | 0 / 2 / 0 | 2 / 0 / 0 |
| [`tests/functional/test_sprint_2_13_ux.py`](../../../tests/functional/test_sprint_2_13_ux.py) | 1 / 3 / 0 | 4 / 0 / 0 |
| [`tests/functional/test_sprint_2_14_guided_ux.py`](../../../tests/functional/test_sprint_2_14_guided_ux.py) | 0 / 4 / 0 | 4 / 0 / 0 |
| [`tests/functional/test_sprint_2_14a_demand_premium.py`](../../../tests/functional/test_sprint_2_14a_demand_premium.py) | 0 / 3 / 0 | 3 / 0 / 0 |
| [`tests/functional/test_web_form.py`](../../../tests/functional/test_web_form.py) | 0 / 2 / 0 | 2 / 0 / 0 |
| [`tests/integration/test_notification_homologation_redmine.py`](../../../tests/integration/test_notification_homologation_redmine.py) | 0 / 0 / 1 | 0 / 0 / 1 |
| [`tests/integration/test_rc_journey_redmine.py`](../../../tests/integration/test_rc_journey_redmine.py) | 0 / 0 / 1 | 0 / 0 / 1 |
| [`tests/integration/test_redmine_rc1_integration.py`](../../../tests/integration/test_redmine_rc1_integration.py) | 0 / 0 / 1 | 0 / 0 / 1 |
| [`tests/integration/test_suspension_resume_redmine.py`](../../../tests/integration/test_suspension_resume_redmine.py) | 0 / 0 / 1 | 0 / 0 / 1 |
| [`tests/unit/test_acceptance_criteria_service.py`](../../../tests/unit/test_acceptance_criteria_service.py) | 3 / 0 / 0 | 3 / 0 / 0 |
| [`tests/unit/test_ai_service.py`](../../../tests/unit/test_ai_service.py) | 2 / 0 / 0 | 2 / 0 / 0 |
| [`tests/unit/test_authorization.py`](../../../tests/unit/test_authorization.py) | 5 / 0 / 0 | 5 / 0 / 0 |
| [`tests/unit/test_checklist_progress_service.py`](../../../tests/unit/test_checklist_progress_service.py) | 2 / 0 / 0 | 2 / 0 / 0 |
| [`tests/unit/test_cli.py`](../../../tests/unit/test_cli.py) | 3 / 0 / 0 | 3 / 0 / 0 |
| [`tests/unit/test_config_manager.py`](../../../tests/unit/test_config_manager.py) | 2 / 0 / 0 | 2 / 0 / 0 |
| [`tests/unit/test_container_detector.py`](../../../tests/unit/test_container_detector.py) | 2 / 0 / 0 | 2 / 0 / 0 |
| [`tests/unit/test_create_demand.py`](../../../tests/unit/test_create_demand.py) | 1 / 0 / 0 | 1 / 0 / 0 |
| [`tests/unit/test_custom_field_mapping_service.py`](../../../tests/unit/test_custom_field_mapping_service.py) | 3 / 0 / 0 | 3 / 0 / 0 |
| [`tests/unit/test_dashboard_service.py`](../../../tests/unit/test_dashboard_service.py) | 3 / 0 / 0 | 3 / 0 / 0 |
| [`tests/unit/test_demand_center_service.py`](../../../tests/unit/test_demand_center_service.py) | 6 / 0 / 0 | 6 / 0 / 0 |
| [`tests/unit/test_demand_draft_service.py`](../../../tests/unit/test_demand_draft_service.py) | 2 / 0 / 0 | 2 / 0 / 0 |
| [`tests/unit/test_demand_email_service.py`](../../../tests/unit/test_demand_email_service.py) | 5 / 0 / 0 | 5 / 0 / 0 |
| [`tests/unit/test_demand_health_service.py`](../../../tests/unit/test_demand_health_service.py) | 3 / 0 / 0 | 3 / 0 / 0 |
| [`tests/unit/test_demand_post_validation.py`](../../../tests/unit/test_demand_post_validation.py) | 0 / 4 / 0 | 4 / 0 / 0 |
| [`tests/unit/test_demand_project_catalog_service.py`](../../../tests/unit/test_demand_project_catalog_service.py) | 2 / 0 / 0 | 2 / 0 / 0 |
| [`tests/unit/test_demand_quality_service.py`](../../../tests/unit/test_demand_quality_service.py) | 2 / 0 / 0 | 2 / 0 / 0 |
| [`tests/unit/test_demand_registration_validation_service.py`](../../../tests/unit/test_demand_registration_validation_service.py) | 4 / 0 / 0 | 4 / 0 / 0 |
| [`tests/unit/test_demand_traceability_service.py`](../../../tests/unit/test_demand_traceability_service.py) | 1 / 0 / 0 | 1 / 0 / 0 |
| [`tests/unit/test_demand_tracker_resolver.py`](../../../tests/unit/test_demand_tracker_resolver.py) | 3 / 0 / 0 | 3 / 0 / 0 |
| [`tests/unit/test_demand_validation_service.py`](../../../tests/unit/test_demand_validation_service.py) | 3 / 0 / 0 | 3 / 0 / 0 |
| [`tests/unit/test_demand_wizard_service.py`](../../../tests/unit/test_demand_wizard_service.py) | 2 / 0 / 0 | 2 / 0 / 0 |
| [`tests/unit/test_engineering_traceability.py`](../../../tests/unit/test_engineering_traceability.py) | 1 / 0 / 0 | 1 / 0 / 0 |
| [`tests/unit/test_enterprise_architect_repository.py`](../../../tests/unit/test_enterprise_architect_repository.py) | 5 / 0 / 0 | 5 / 0 / 0 |
| [`tests/unit/test_evidence_service.py`](../../../tests/unit/test_evidence_service.py) | 3 / 0 / 0 | 3 / 0 / 0 |
| [`tests/unit/test_evidence_upload_service.py`](../../../tests/unit/test_evidence_upload_service.py) | 7 / 0 / 0 | 7 / 0 / 0 |
| [`tests/unit/test_fake_provider.py`](../../../tests/unit/test_fake_provider.py) | 1 / 0 / 0 | 1 / 0 / 0 |
| [`tests/unit/test_gate_service.py`](../../../tests/unit/test_gate_service.py) | 6 / 0 / 0 | 6 / 0 / 0 |
| [`tests/unit/test_governance_service.py`](../../../tests/unit/test_governance_service.py) | 4 / 0 / 0 | 4 / 0 / 0 |
| [`tests/unit/test_governed_operations_service.py`](../../../tests/unit/test_governed_operations_service.py) | 7 / 0 / 0 | 7 / 0 / 0 |
| [`tests/unit/test_health_check.py`](../../../tests/unit/test_health_check.py) | 1 / 0 / 0 | 1 / 0 / 0 |
| [`tests/unit/test_identity_service.py`](../../../tests/unit/test_identity_service.py) | 4 / 0 / 0 | 4 / 0 / 0 |
| [`tests/unit/test_institutional_catalog_service.py`](../../../tests/unit/test_institutional_catalog_service.py) | 2 / 0 / 0 | 2 / 0 / 0 |
| [`tests/unit/test_institutional_form_service.py`](../../../tests/unit/test_institutional_form_service.py) | 7 / 0 / 0 | 7 / 0 / 0 |
| [`tests/unit/test_institutional_priority_service.py`](../../../tests/unit/test_institutional_priority_service.py) | 3 / 0 / 0 | 3 / 0 / 0 |
| [`tests/unit/test_issue_classification_service.py`](../../../tests/unit/test_issue_classification_service.py) | 6 / 0 / 0 | 6 / 0 / 0 |
| [`tests/unit/test_issue_writer.py`](../../../tests/unit/test_issue_writer.py) | 25 / 0 / 0 | 25 / 0 / 0 |
| [`tests/unit/test_management_dashboard_service.py`](../../../tests/unit/test_management_dashboard_service.py) | 3 / 0 / 0 | 3 / 0 / 0 |
| [`tests/unit/test_my_work_service.py`](../../../tests/unit/test_my_work_service.py) | 5 / 0 / 0 | 5 / 0 / 0 |
| [`tests/unit/test_notification_projection.py`](../../../tests/unit/test_notification_projection.py) | 7 / 0 / 0 | 7 / 0 / 0 |
| [`tests/unit/test_operation_ledger.py`](../../../tests/unit/test_operation_ledger.py) | 2 / 0 / 0 | 2 / 0 / 0 |
| [`tests/unit/test_packaging.py`](../../../tests/unit/test_packaging.py) | 1 / 0 / 0 | 1 / 0 / 0 |
| [`tests/unit/test_pds_diagnostic_service.py`](../../../tests/unit/test_pds_diagnostic_service.py) | 1 / 0 / 0 | 1 / 0 / 0 |
| [`tests/unit/test_permissions_service.py`](../../../tests/unit/test_permissions_service.py) | 5 / 0 / 0 | 5 / 0 / 0 |
| [`tests/unit/test_process_document_service.py`](../../../tests/unit/test_process_document_service.py) | 5 / 0 / 0 | 5 / 0 / 0 |
| [`tests/unit/test_product_experience_service.py`](../../../tests/unit/test_product_experience_service.py) | 1 / 0 / 0 | 1 / 0 / 0 |
| [`tests/unit/test_project_center_service.py`](../../../tests/unit/test_project_center_service.py) | 4 / 0 / 0 | 4 / 0 / 0 |
| [`tests/unit/test_project_demand_options_service.py`](../../../tests/unit/test_project_demand_options_service.py) | 4 / 0 / 0 | 4 / 0 / 0 |
| [`tests/unit/test_redmine_client.py`](../../../tests/unit/test_redmine_client.py) | 1 / 0 / 0 | 1 / 0 / 0 |
| [`tests/unit/test_redmine_command_service.py`](../../../tests/unit/test_redmine_command_service.py) | 2 / 0 / 0 | 2 / 0 / 0 |
| [`tests/unit/test_redmine_consolidation.py`](../../../tests/unit/test_redmine_consolidation.py) | 5 / 0 / 0 | 5 / 0 / 0 |
| [`tests/unit/test_redmine_demand_center_client.py`](../../../tests/unit/test_redmine_demand_center_client.py) | 1 / 0 / 0 | 1 / 0 / 0 |
| [`tests/unit/test_redmine_pagination.py`](../../../tests/unit/test_redmine_pagination.py) | 4 / 0 / 0 | 4 / 0 / 0 |
| [`tests/unit/test_redmine_project_options_client.py`](../../../tests/unit/test_redmine_project_options_client.py) | 1 / 0 / 0 | 1 / 0 / 0 |
| [`tests/unit/test_redmine_workflow_service.py`](../../../tests/unit/test_redmine_workflow_service.py) | 8 / 0 / 0 | 8 / 0 / 0 |
| [`tests/unit/test_role_experience_service.py`](../../../tests/unit/test_role_experience_service.py) | 7 / 0 / 0 | 7 / 0 / 0 |
| [`tests/unit/test_sema_demo_assets.py`](../../../tests/unit/test_sema_demo_assets.py) | 2 / 0 / 0 | 2 / 0 / 0 |
| [`tests/unit/test_settings.py`](../../../tests/unit/test_settings.py) | 2 / 0 / 0 | 2 / 0 / 0 |
| [`tests/unit/test_workflow_progress_service.py`](../../../tests/unit/test_workflow_progress_service.py) | 6 / 0 / 0 | 6 / 0 / 0 |
| [`tests/unit/test_yaml_parser.py`](../../../tests/unit/test_yaml_parser.py) | 2 / 0 / 0 | 2 / 0 / 0 |
