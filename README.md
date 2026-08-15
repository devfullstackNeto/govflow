# GovFlow

## Release v0.3.0a0

O alpha reúne a arquitetura Clean Architecture, o Portal V2 com Dashboard Executivo,
o Wizard de Demandas, integração Redmine e bootstrap declarativo. As limitações desta
versão incluem ausência de IA, Enterprise Architect e integrações GitHub/GitLab. O
roadmap até a versão 2.0 está em [docs/roadmap.md](docs/roadmap.md).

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

Fundação do framework para implantação automatizada do Processo de Desenvolvimento de Software (PDS), com futuras integrações ao Redmine.

## Requisitos

- Python 3.13
- `pip install -e ".[dev]"`

## Uso inicial

```bash
govflow --help
govflow version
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

As integrações externas existem somente como namespaces e contratos. A plataforma é
declarativa: recursos futuros serão descritos em YAML e interpretados pela camada de
Infrastructure. Consulte a [arquitetura declarativa](docs/declarative_architecture.md).
Nenhum cliente, módulo ou chamada ao Redmine foi implementado.
