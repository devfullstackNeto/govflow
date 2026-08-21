# Arquitetura declarativa

## Princípio

GovFlow tratará a configuração do PDS como dados versionáveis. Todo recurso futuro —
projeto, workflow, papel, tracker, campo, checklist, dashboard ou configuração de
provider — deverá ser descrito em YAML antes de ser aplicado por um caso de uso.

O código não deve conter definições específicas de uma organização. Ele interpreta
declarações, valida contratos e delega a aplicação ao provider selecionado.

## Estrutura de uma declaração

Os modelos iniciais em `configs/models/` estabelecem a forma comum:

```yaml
apiVersion: govflow/v1
kind: Resource
metadata:
  name: example-resource
spec: {}
```

- `apiVersion` permite evolução compatível de formato;
- `kind` identifica o tipo de recurso;
- `metadata` mantém identidade e metadados;
- `spec` contém a intenção declarada, que será definida por cada tipo de recurso.

## Fluxo futuro

1. Um YAML é armazenado em `configs/` ou fornecido por uma interface de entrada.
2. `infrastructure/parsers/yaml_parser.py` o converte em uma estrutura Python genérica.
3. Um caso de uso em `application/use_cases` escolhe o DTO e a validação aplicáveis.
4. O domínio avalia invariantes e depende apenas de portas.
5. O bootstrap injeta o provider adequado para materializar a declaração.

Neste sprint existem somente o parser genérico, modelos YAML e limites arquiteturais;
não existem carregadores de recursos, DTOs concretos, validações de negócio ou providers
funcionais.

## Regras de evolução

- Recursos novos devem começar por um modelo YAML e documentação de `kind` e `spec`.
- Alterações incompatíveis exigem novo `apiVersion` e estratégia de migração.
- Providers traduzem a declaração para a plataforma externa; não definem o modelo de
  domínio.
- Segredos ficam em `.env` ou em um gerenciador externo, nunca em YAML versionado.
