# GovFlow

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
