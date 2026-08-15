# GovFlow

## GovFlow 0.9.0-rc1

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

## Arquitetura

O código distribuível está em `app/`. A arquitetura segue DDD, Clean Architecture,
SOLID e Ports & Adapters. Consulte [a arquitetura](docs/architecture.md) e o
[roadmap](docs/roadmap.md).

A plataforma é declarativa: recursos institucionais são descritos em YAML e interpretados
pela camada de Infrastructure. O Redmine é a integração real desta RC1; EA é somente
demo, e os demais providers permanecem no roadmap. Consulte a
[arquitetura declarativa](docs/declarative_architecture.md).
