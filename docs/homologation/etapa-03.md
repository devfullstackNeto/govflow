# GovFlow 1.0 · Etapa 03

09/11/2026 · America/Cuiaba. Segurança validada localmente com proxy, identidade e Redmine sintéticos. A aplicação está preparada para receber a configuração institucional e o aceite SEMA permanece pendente. O Plano Técnico completo da Sprint 5 não foi localizado nos materiais do checkout. O modelo segue o requisito informado para proxy/IdP com LDAP e o adaptador existente. [Contrato e checklist](../integrations/identity.md) · [Implantação](../operations/deployment.md) · [Etapa 02](etapa-02.md)

## Inventário e correções

| Fronteira | Comportamento validado |
| --- | --- |
| Proxy e IdP | O backend combina peer efetivo em CIDR restrito e prova secreta encaminhada pelo proxy, além de exigir um único cabeçalho de login. Cabeçalhos duplicados, prova ausente ou falsa e endereço forjado em `X-Forwarded-For` foram rejeitados antes de consultar o Redmine. |
| Modos | `local` permite demo explícito. `homologation` e `production` exigem origem HTTPS, provider e proxy configurados, credencial Redmine HTTPS e segredos de proxy e sessão distintos. Demo e apresentação ficam vedados. A inicialização e a CLI recusam configuração inválida com saída sanitizada. |
| Sessões | HMAC com vencimento e vínculo ao login confirmado pelo proxy. Adulteração, expiração, troca do login, revogação do proxy e perda do membership bloqueiam a requisição. Cookie inválido é limpo e uma nova sessão exige que o proxy ainda autentique o usuário. Cookies institucionais usam Secure, HttpOnly e SameSite. |
| Vínculos e RBAC | Correlação exige usuário Redmine ativo, não ambíguo e com papel mapeado em projeto. Memberships são relidos por requisição. O backend mantém escopo por recurso, autoria, atribuição e ação. Diagnóstico institucional exige o papel de administração. |
| Contas técnicas | Leitura de issues preserva a representação validada na 01B. Criação, atualização, upload e relações também conferem o ator efetivo antes de escrever. Uma resposta com o ID da conta técnica foi simulada e resultou em GET de verificação sem POST. |
| Operações web | Host e Origin são comparados com a origem pública configurada. CSRF e guardas de concorrência anteriores continuam ativos. O acesso a páginas institucionais usa `no-store` e HTTPS usa HSTS. URLs de download com esquemas ativos são descartadas. O upload limita quantidade e tamanho durante a leitura, além das verificações existentes de tipo e assinatura. |
| Notificações e dados privados | A página, o sino, as contagens e o acesso direto revalidam a issue atual no escopo do usuário. Eventos de journal exigem que o journal ainda seja visível. Um evento sintético de journal oculto ficou fora da lista, do contador e do link direto. Abrir notificação por GET só marca leitura após verificar navegação de mesma origem. O SMTP de destinatário fixo de demonstração fica restrito a demo. |
| Auditoria | Eventos estruturados registram rejeição de configuração, Host, CSRF, motivo da negativa de identidade, emissão da sessão, acesso negado e status de operação sensível. A correlação aceita UUID ou gera outro. Os logs da fronteira não incluem o login, a prova, o cookie ou o caminho solicitado. O nome de pessoa foi removido do snapshot técnico de escrita. |

Fontes de código. [Identidade](../../app/modules/identity/service.py) · [Validação de configuração](../../app/infrastructure/configuration/identity_policy.py) · [Middleware e rotas](../../app/web/main.py) · [CSRF e Host](../../app/web/security.py) · [Verificação Redmine](../../app/modules/redmine/client/actor.py) · [Leitor com escopo](../../app/web/services/scoped_redmine_reader.py)

## Matriz RBAC de referência

Todos os perfis acessam demandas no escopo aplicável. O catálogo abaixo resume ações distintivas, sem substituir o mapa completo do backend. Em modo real, um papel de um projeto não concede as mesmas ações em outro. Os testes exercitam recortes de projeto, autoria, atribuição, estados e ações proibidas. [Grants e ações pessoais](../../app/modules/identity/authorization.py) · [Mapeamento Redmine](../../configs/sema/identity_role_mapping.yaml) · [Testes RBAC](../../tests/unit/test_authorization.py)

| Perfil | Permissões de referência e limite | Evidência local |
| --- | --- | --- |
| Demandante | Registra, atualiza quando permitido e complementa sua demanda. | Teste de autoria na complementação e jornada PDS. |
| Gestor do Negócio | Decide priorização e planejamento, solicita suspensão ou retomada conforme etapa e escopo. | RBAC e planejamento da jornada. |
| Analista CSTI | Triagem, análise, solicitação de complemento e encaminhamento de demandas do projeto conforme atribuição. | Fila real, bloqueio fora do projeto e isolamento de consultas. |
| Executor / Fábrica | Inicia execução, envia à validação e registra correção ou impedimento conforme atribuição e estado. | Gates G3/G4 e ações do Kanban. |
| Validador Técnico | Valida ou devolve para correção segundo evidências e gate. | G5 e teste de jornada. |
| Homologador | Homologa, devolve, bloqueia conforme ação e confirma implantação. | G6 e separação de decisões da homologação. |
| Fiscal | Encaminha e registra recebimento e encerramento quando permitido. | G7/G8 na jornada sintética. |
| Governança / CPQSI | Inspeciona fluxo e governa exceções dentro da política. | Escopo por projeto em Portfólio e Visão Executiva. |
| Administrador | Administra a solução e exerce grants explícitos. O escopo por projeto permanece nas consultas de demandas. | Administração negada ao analista e regressões de projeto. |

## Evidências

| Verificação | Resultado |
| --- | --- |
| Baseline Etapa 02 | 396 aprovados, quatro ignorados, 85% de cobertura. |
| Etapa 03 | **423 aprovados, quatro ignorados, zero falhas, 85% de cobertura.** Aviso preexistente de depreciação do TestClient. |
| Ruff, dependências e CLI | Ruff e `pip check` passaram. Versão 1.0.0. Validate 24 verificações e doctor 41. Validate recusou `production` com demo e saiu com código 1. |
| Smoke HTTP local | Live e estático 200. Ready sem Redmine 503. Dashboard, projeto e demanda sem identidade 403. |
| Regressão e proteção | Suíte cobre os acessos entre projetos da 01B, a jornada PDS e concorrência da 02, a nova fronteira de proxy, sessão, configuração e notificações. |

Python 3.13.1 em cópia isolada sem `.env` e `config.yaml`, com `GOVFLOW_*` removidas antes da suíte. Comando `python -m pytest -q -rs --tb=short --cov-report=term`. As quatro integrações com potencial de escrita ficaram desativadas. [Testes da fronteira institucional](../../tests/functional/test_institutional_identity_boundary.py) · [Regressões de projeto](../../tests/functional/test_project_access_scope.py) · [Jornada PDS](../../tests/functional/test_pds_operational_journey.py)

Logs locais em `.local-backups/etapa-03/`. Arquivos `pytest-final.txt`, `pytest-final.xml`, `ruff.txt`, `pip-check.txt`, `version.txt`, `validate.txt`, `validate-invalid.txt`, `doctor.txt` e `smoke.txt`.

## Riscos residuais e continuidade

| Dependência | Aceite pendente |
| --- | --- |
| IdP/LDAP e rede | Homologar TLS, stripping/reinjeção dos cabeçalhos, peer efetivo, bloqueio do acesso direto, logout e timeouts. Configurar limites de tentativas e corpo multipart no proxy. |
| Conta técnica Redmine | Aprovar chave segregada e egress restrito. Verificar status ativo, mappings, privacidade e representação nas contas piloto. A implantação depende dessa validação. |
| Sessões e observabilidade | Aprovar TTL e revogação no IdP, retenção centralizada e alertas. A auditoria de permissões alteradas fora do GovFlow permanece responsabilidade do IdP e do Redmine. A aplicação observa o novo vínculo na próxima requisição. |
| Notificações e escala | A vista institucional revalida até 50 candidatos por recorte. Contagem e ação em lote representam o recorte visível. Validar latência e política de histórico no piloto. SMTP institucional e scheduler continuam pendentes. |
| Instalação e homologação | Validar empacotamento, topologia e concorrência entre workers. Aprovar versão oficial do PDS. |

O bundle inicial `.local-backups/etapa-03/inicio.bundle` preserva `dc226a8` e `54eef5a`. A branch local `codex/govflow-etapa-03` parte de `54eef5a`, com a 01B na sua ancestralidade. A Etapa 03 pode ser revertida pelo commit da branch. A lista exata dos arquivos está em `git show --name-status codex/govflow-etapa-03`. A branch de trabalho original permanece no mesmo HEAD, com suas alterações locais preservadas.
