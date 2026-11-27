# GovFlow 1.0.0 — entrega da Sprint 6

Camada de orquestração das demandas de TIC da SEMA/MT, orientada ao Processo de
Desenvolvimento de Software da SEMA/MT (PDS), versão 2.0, com Redmine como fonte
oficial dos registros e integração Enterprise Architect por contrato HTTP/Agent.

## Entrega institucional — 27/11/2026

Versão declarada: **1.0.0**. Tag de entrega: **v1.0.0**.
Repositório privado: <https://github.com/devfullstackNeto/govflow>.
Release: <https://github.com/devfullstackNeto/govflow/releases/tag/v1.0.0>.
Acesso depende de autorização do administrador do repositório; esta entrega não
altera sua visibilidade ou transfere permissões automaticamente.

O desenvolvimento funcional consolidado está disponível para implantação controlada
e sustentação. A entrega reúne isolamento por projeto e ator, sessão institucional,
RBAC, jornada PDS, Kanban, Project 360, indicadores, monitor autônomo de inatividade,
fila SMTP persistente, sondas e recuperação do estado local. Ela não representa
implantação em produção nem homologação institucional já realizada.

Na conferência de entrega de 27/11/2026, a cópia isolada registrou **479 testes
aprovados e quatro integrações de escrita ignoradas**. A suíte usa dados sintéticos
e transportes falsos, sem conexão com sistemas institucionais. Os registros técnicos
da Sprint conservam também as validações anteriores, datadas e com escopo próprio.

## Instalação e operação

- [Guia de entrega e implantação](docs/operations/sprint6-delivery.md)
- [Arquitetura consolidada](docs/architecture.md)
- [Identidade e proxy/IdP](docs/integrations/identity.md)
- [Redmine e integração EA](docs/integrations/enterprise_architect.md)
- [Monitor e comunicação](docs/operations/notification-worker.md)
- [Backup e restauração](docs/operations/backup_restore.md)
- [Notas da versão](docs/releases/govflow_1_0_0.md)

Os artefatos de instalação conservam as políticas em `configs/` junto à aplicação.
Execute os serviços com o diretório de trabalho na raiz da distribuição. A wheel
contém o pacote Python e os ativos; ela isoladamente não instala as políticas
externas. Utilize o ZIP de instalação e injete os segredos pelo mecanismo aprovado.

As condições de liberação incluem infraestrutura, DNS/TLS, proxy/IdP articulado ao
LDAP institucional, API e papéis Redmine, Agent/COM/modelo EA, relay e configuração
da política do monitor. A persistência auxiliar suporta processos no mesmo host e
disco local. Homologação, capacidade e restauração devem ser aprovadas no destino.

O arquivo `vercel.json` desativa deployments automáticos da integração Git Vercel.
O workflow CI executa somente qualidade; esta publicação não instala a aplicação.

## Documentação de referência e evolução anterior

Os textos seguintes conservam contexto histórico e procedimentos anteriores.
Resultados e condições da entrega atual estão identificados acima e nas notas da
versão; a referência a um piloto histórico não equivale a produção atual da SEMA.

# GovFlow

> Release atual: `1.0.0`. O GovFlow opera sobre o Redmine SEMA consolidado, preservando
> o PDS 2.0 e o
> Redmine como fontes oficiais. A Central de Projetos em `/projects` lista todos
> os projetos visíveis retornados por `/projects.json`; o projeto selecionado para
> a demonstração não substitui esse catálogo.

## GovFlow 1.0.0

A versão 1.0 acrescenta paginação central da API Redmine, distinção segura entre PDS 2.0
e legado SEMA, Central de Projetos paginada sem N+1, Project 360 com consultas limitadas,
Dashboard com contagens server-side e Meu Trabalho baseado em filas reais. O Golden Path
foi homologado na issue controlada #16999. Consulte o
[relatório de prontidão](docs/homologation/govflow_1_0_readiness.md).

### Ciclo documental até homologação

O detalhe da demanda reúne formulários institucionais declarativos, checklists VT01–VT10
e H01–H06, journals, documentos PDF versionados e evidências externas. O GovFlow gera e
organiza; o Redmine permanece como fonte oficial e preserva cada anexo. Consulte o
[relatório do ciclo completo](docs/homologation/sema_full_cycle_readiness.md) e o
[roteiro de demonstração](docs/demo/sema_final_demo.md).

## Baseline 0.9.0-rc1

A RC1 reúne Clean Architecture, Portal institucional, Wizard de Demandas, PDS 2.0,
RBAC, gates e integração bidirecional com o Redmine piloto. O Enterprise Architect
permanece em modo de demonstração; identidade corporativa, GitLab e DevSecOps não estão
configurados. Consulte a [nota da release](docs/releases/govflow_rc1.md) e o
[roteiro institucional](docs/demo/govflow_rc1_sema_demo.md).

O Wizard resolve campos personalizados de issue pelo nome, sem IDs fixos. Quando um
campo não é compatível ou não está disponível, o dado permanece na descrição
estruturada da demanda.

O Portal utiliza o Design System corporativo documentado em
[docs/design_system.md](docs/design_system.md).

O Product Experience V6 organiza Dashboard, Meu Trabalho, demandas, Governança,
Administração e Engenharia conforme o papel de demonstração. Decisões, limitações e
fluxo visual estão documentados em
[docs/product_experience_v6.md](docs/product_experience_v6.md).

O polimento UX utiliza CSS nativo para microinterações, acessibilidade de foco,
responsividade e preparação do tema escuro, sem dependências de frontend.

O AI Core inclui um FakeProvider local e determinístico para artefatos de engenharia,
sem chamadas a serviços externos.

Plataforma para governança e acompanhamento do Processo de Desenvolvimento de Software
(PDS), integrada ao Redmine.

## Requisitos

- Python 3.13
- `pip install -e ".[dev]"`

## Uso inicial

```bash
govflow --help
govflow version
govflow doctor
govflow web
pytest
ruff check .
```

## Configuração

Copie `.env.example` para `.env` e/ou `config.example.yaml` para `config.yaml`.
As variáveis com prefixo `GOVFLOW_` substituem os valores definidos no YAML, que por sua vez substitui os padrões da aplicação.

## Executando GovFlow pelo VS Code

1. Abra no VS Code a pasta raiz do GovFlow, e não apenas um arquivo isolado.
2. Confirme a branch que será apresentada no indicador de controle de código do
   VS Code ou execute `git branch --show-current` no terminal integrado.
3. Crie o ambiente virtual, instale o projeto e selecione esse interpretador no
   comando **Python: Select Interpreter**:

   ```powershell
   py -3.13 -m venv .venv
   .\.venv\Scripts\Activate.ps1
   python -m pip install -e ".[dev]"
   ```

4. Abra **Terminal → Run Task** e execute **GovFlow: Web**. A task utiliza
   diretamente `.venv\Scripts\govflow.exe`, carrega a configuração existente do
   projeto e mantém o terminal visível.
5. Acesse [http://127.0.0.1:8000](http://127.0.0.1:8000).
6. Encerre o servidor com `Ctrl+C` no terminal dedicado da task.

As tasks **GovFlow: Tests**, **GovFlow: Ruff** e **GovFlow: Doctor** executam,
respectivamente, `pytest -q`, `ruff check .` e `govflow doctor` usando o mesmo
`.venv`. A task **GovFlow: Prepare Demo** executa somente o planejamento read-only
do Golden Path RC1, sem `--apply`; ela não cria, apaga ou altera dados.

Para depurar, abra **Run and Debug** e selecione **GovFlow: Web (Debug)**. O VS Code
usará o Python do `.venv`, o terminal integrado e o arquivo `.env` local. Nenhuma
credencial é armazenada em `tasks.json` ou `launch.json`.

### Porta 8000 ocupada no Windows

Identifique o PID que está escutando na porta:

```powershell
netstat -ano | findstr :8000
```

O PID aparece na última coluna. Antes de encerrar qualquer processo, confirme sua
identidade com um dos comandos:

```powershell
tasklist /FI "PID eq <PID>"
Get-Process -Id <PID>
```

Se for uma instância anterior do GovFlow, volte ao terminal correspondente e encerre
com `Ctrl+C`. Evite finalizar um PID sem confirmar qual aplicação o utiliza.

## Arquitetura

O código distribuível está em `app/`. A arquitetura segue DDD, Clean Architecture,
SOLID e Ports & Adapters. Consulte [a arquitetura](docs/architecture.md) e o
[roadmap](docs/roadmap.md).

A plataforma é declarativa: recursos institucionais são descritos em YAML e interpretados
pela camada de Infrastructure. O Redmine é a integração real desta RC1; EA é somente
demo, e os demais providers permanecem no roadmap. Consulte a
[arquitetura declarativa](docs/declarative_architecture.md).
