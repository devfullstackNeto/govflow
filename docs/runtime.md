# Runtime do GovFlow

## Responsabilidade

O Runtime compõe as capacidades técnicas antes de qualquer caso de uso de negócio. Ele
não conhece nem acessa providers concretos; portanto, não realiza chamadas ao Redmine
ou a outras plataformas.

## Componentes

- `Runtime`: orquestra configuração, logging, versão e diagnósticos;
- `ConfigManager`: resolve as fontes de configuração;
- `VersionManager`: expõe a versão da distribuição;
- `Banner`: cria a apresentação Rich do comando `info`;
- `HealthCheck`: verifica pré-requisitos e arquivos declarativos;
- `configure_logger`: configura logging padronizado com Rich.

## Configuração

As fontes são aplicadas nesta ordem, da menor para a maior precedência:

1. valores presentes no YAML (`config.yaml` por padrão);
2. `.env` e variáveis de ambiente com prefixo `GOVFLOW_`;
3. opções globais da linha de comando.

Exemplos:

```bash
govflow info
govflow --config configs/local.yaml info
govflow --log-level DEBUG doctor
govflow validate
```

`GOVFLOW_CONFIG_FILE` seleciona outro arquivo YAML quando a opção `--config` não é
fornecida. Segredos não devem ser versionados em YAML; mantenha-os no `.env` ou em um
gerenciador apropriado.

## Comandos

- `govflow info`: exibe banner, versão e configuração efetiva;
- `govflow version`: exibe a versão instalada;
- `govflow doctor`: valida estrutura do projeto, configuração, YAML, Python 3.13,
  Docker e Git;
- `govflow validate`: valida a configuração e todos os YAMLs em `configs/`.

`doctor` e `validate` retornam código de saída `1` quando qualquer verificação falha,
o que permite uso em CI. Docker e Git são verificados localmente por seus executáveis,
sem realizar conexões remotas.
