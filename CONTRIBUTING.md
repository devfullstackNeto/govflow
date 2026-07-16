# Como contribuir

## Princípios

Preserve os limites de DDD, SOLID, Clean Architecture e Ports & Adapters. Não importe
SDKs, clientes HTTP ou bibliotecas de infraestrutura em `app/domain`.

## Ambiente local

Use Python 3.13 e instale as dependências de desenvolvimento:

```bash
pip install -e ".[dev]"
ruff check .
pytest
```

## Diretrizes de mudança

1. Crie ou ajuste uma porta em `app/domain/ports` antes de criar um adaptador externo.
2. Mantenha providers concretos isolados em `app/providers/<plataforma>`.
3. Registre a composição de dependências em `app/bootstrap`.
4. Inclua testes para toda regra de domínio e teste de contrato para adaptadores.
5. Atualize `CHANGELOG.md`, documentação e roadmap quando aplicável.

Envie mudanças pequenas, documentadas e sem misturar refatoração não relacionada.
