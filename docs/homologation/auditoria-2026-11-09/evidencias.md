# Evidências da auditoria de 09/11/2026

As execuções usaram duas cópias do código no diretório ignorado `.local-backups/auditoria-institucional-2026-11-09/`, com o Python 3.13.1 da `.venv`. A sandbox bloqueou inicialmente a execução do Python base e o acesso ao daemon Docker. A execução local do Python ocorreu com a permissão de sandbox necessária. Nenhum arquivo `.env` ou `config.yaml` foi copiado. As variáveis `GOVFLOW_*` foram removidas do ambiente dos processos de teste antes das duas execuções. A segunda execução adicionou somente `GOVFLOW_DEMO_MODE=true`.

## Comandos e resultados

Executar da raiz de uma **cópia isolada do checkout**, com Python 3.13 e as dependências de teste disponíveis. Usar o caminho absoluto da `.venv` em vez de `python` ou `ruff` quando necessário.

```powershell
Get-ChildItem Env:GOVFLOW_* | ForEach-Object { Remove-Item -LiteralPath "Env:$($_.Name)" }
python --version
python -m pip check
ruff check . --no-cache
python -m app version
python -m app validate
python -m pytest -q -rs --tb=short --junitxml=pytest.xml
$env:GOVFLOW_DEMO_MODE = 'true'
python -m pytest -q -rs --tb=short --junitxml=pytest-demo.xml
Remove-Item Env:GOVFLOW_DEMO_MODE
```

```text
Python 3.13.1
No broken requirements found.
All checks passed!
GovFlow 1.0.0
Validate: 24 verificações OK
Sem configuração local: 72 failed, 296 passed, 4 skipped, 8 warnings in 45.15s
Demo explícito: 1 failed, 367 passed, 4 skipped, 8 warnings in 41.40s
```

Pytest retornou 1 nas duas execuções. Cobertura total de 81% e 84%, respectivamente. `pip check`, Ruff e validate retornaram 0. O relatório completo e XML JUnit de cada execução estão no diretório local ignorado, em `pytest.txt`, `pytest.xml`, `pytest-demo.txt` e `pytest-demo.xml`. O mesmo diretório contém `ruff.txt`, `validate.txt`, `pip-check.txt`, `dependencias-instaladas.txt` e as sondagens. O [inventário](inventario.md) registra os resultados por arquivo.

Quatro opt-ins de escrita permaneceram desativados. `GOVFLOW_RUN_NOTIFICATIONS_HOMOLOGATION`, `GOVFLOW_RUN_RC_JOURNEY`, `GOVFLOW_RUN_REDMINE_INTEGRATION` e `GOVFLOW_RUN_SUSPENSION_HOMOLOGATION`. [Testes opt-in](../../../tests/integration/)

O teste remanescente espera a notificação de 13/10/2026 ao aplicar `period=7`. A Central usa `datetime.now(UTC) - timedelta(days=period_days)`. A partir do oitavo dia, a fixture fica fora do filtro. O teste também contém asserções posteriores de abertura e leitura, que não foram alcançadas nesse caso. [Fixture e asserção](../../../tests/functional/test_notifications.py#L74) · [Filtro](../../../app/web/services/notification_service.py#L116)

## Sondagens sintéticas

Resultados de `probes-final.txt`. As rotas foram exercitadas em memória com `TestClient`. Os leitores de Redmine foram substituídos por objetos locais e as variáveis de configuração usaram valores sintéticos. O script está em `probes.py` no diretório local ignorado.

```text
Demand outside membership | normal: 403 | authorization reread failed: 200 | synthetic subject rendered: True
Project 360 outside membership | HTTP: 200 | synthetic issue rendered: True
ConfigManager env-only smtp_user present: True
ConfigManager env-only smtp_password present: True
ConfigManager env-only enterprise_architect_token present: True
ConfigManager env-only enterprise_architect_endpoint present: True
PDS states: 19 | edges: 40 | gates: 8 | undefined states: []
```

1. **SEC-02, detalhe da demanda.** Reutilizar `_configure` do teste de identidade real e mudar o projeto da issue falsa para um ID fora dos memberships. Usar tracker legado e assunto sintético. Confirmar que `GET /demands/17009` retorna 403 com as leituras disponíveis. Substituir `reader.issue` por um stub que devolve a mesma issue na primeira chamada, lança `httpx.ConnectError` na segunda e devolve a fixture nas chamadas seguintes. A rota captura a falha da leitura que deveria anteceder a autorização e renderiza o detalhe já carregado. A primeira tentativa da sondagem usou uma issue PDS e foi interrompida por configuração de engenharia ausente na fixture. O resultado acima vem da repetição com fixture legada. [Rota](../../../app/web/main.py#L2188) · [Primeira leitura](../../../app/web/services/demand_center_service.py#L293) · [Teste base](../../../tests/functional/test_real_identity_queues.py)
2. **SEC-02, Project 360.** Reutilizar o usuário autenticado da mesma fixture, com vínculo somente ao projeto 1197. Combinar seu leitor de identidade com o leitor de `test_projects_center.py`, que expõe o projeto sintético 2. Solicitar `GET /projects/sisflora` com o cabeçalho de identidade da fixture. A página exibiu a issue sintética do projeto 2. A execução observou o efeito da chave técnica simulada com visibilidade mais ampla que o usuário. [Rota](../../../app/web/main.py#L2899) · [Reader de projetos](../../../tests/functional/test_projects_center.py)
3. **Configuração e PDS.** Carregar `ConfigManager` com cada variável indicada e verificar presença sem imprimir valores. Ler `spec.states`, `spec.transitions` e `spec.gates` dos três YAML PDS e somar os destinos por origem. O conjunto de origens e destinos está contido nos estados declarados. [ConfigManager](../../../app/infrastructure/configuration/config_manager.py) · [Workflow](../../../configs/sema/pds_workflow.yaml) · [Transições](../../../configs/sema/pds_transitions.yaml) · [Gates](../../../configs/sema/pds_gates.yaml)

As sondagens SEC-02 demonstram o comportamento do código quando a conta técnica consegue consultar o recurso. A exposição no ambiente institucional depende das permissões efetivas da conta e da implantação. Nenhum dado real foi consultado na sondagem.

## Referência recuperável

Diretório local ignorado `.local-backups/auditoria-institucional-2026-11-09/`. Manter o conjunto privado, pois ele inclui o estado de trabalho e evidências locais já presentes no checkout.

| Artefato | Conteúdo | SHA-256 |
| --- | --- | --- |
| `base.bundle` | Histórico alcançável pela branch e HEAD inicial `1c6271f6df5dba18fd7dc958e96a6b9173f0ffdd`. `git bundle verify` aprovou. | `1A1E32C805A0FBFBDAC7433D765147F2B19A1F31F60A8C300C426D6F86FAFFFD` |
| `checkout.zip` | 85 arquivos modificados e 118 não rastreados. Os 203 hashes individuais foram verificados. | `27C2509837B49D9B4A8AACBD2E34AD9645323740FC3593C986B9D40E4BEDF63B` |
| `manifesto.json` | Branch, HEAD, lista de exclusões, índice inicial vazio, caminhos e hashes. | Contém hashes dos artefatos e arquivos. |

Para recuperar, verificar os hashes, clonar o bundle **em uma pasta nova**, confirmar o HEAD inicial, sobrepor os arquivos de `checkout.zip` e reproduzir apenas as exclusões registradas em `manifesto.json` na pasta nova. Comparar os hashes finais dos 203 arquivos com o manifesto e verificar a ausência da exclusão registrada. O ensaio desta etapa usou uma árvore extraída de `git archive` em `ensaio-restore/`, com sobreposição do ZIP e aplicação da exclusão apenas nessa árvore. O resultado está em `restore.txt`. `.env`, configuração operacional, bancos, volumes e backups institucionais ficam fora desta referência de código.
