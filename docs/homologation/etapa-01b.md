# GovFlow 1.0 · Etapa 01B

09/11/2026 · America/Cuiaba. As correções foram exercitadas localmente com dados sintéticos. O aceite institucional e a instalação permanecem pendentes. [Auditoria e baseline original](auditoria-2026-11-09/README.md)

## Causa e correção dos escapes

| Achado | Causa | Correção e evidência |
| --- | --- | --- |
| Project 360 retornava HTTP 200 com a demanda de outro projeto | O catálogo e o detalhe recebiam o leitor da conta técnica. O serviço buscava o projeto pelo identificador no catálogo da conta e consultava demandas e contagens antes de aplicar o vínculo GovFlow. O painel gerencial filtrava parte das linhas depois da consulta, quando o total já havia sido obtido. | O leitor em modo real aplica o RBAC de projeto antes de consultar equipe, versões ou issues. O identificador fora de escopo recebe a mesma resposta 404 de um projeto inexistente. Agregados consultam apenas projetos autorizados e uma resposta com linhas de outro projeto é descartada com seu total. O teste alterna dois usuários, papéis e projetos, confirma os dados permitidos e verifica que a consulta ao projeto negado não aconteceu. |
| Detalhe de demanda mudava de 403 para 200 quando a segunda leitura falhava | O serviço construía o detalhe na primeira leitura. A rota fazia outra leitura para autorizar, mas capturava a falha na mesma cláusula usada para a consulta opcional de responsáveis. O detalhe já pronto ainda era renderizado. | A primeira leitura passa pela autorização antes da projeção. O detalhe e a rastreabilidade reutilizam a mesma issue. A regressão injeta uma falha na segunda chamada e verifica que a demanda fora do vínculo recebe 403 com uma única leitura. Uma falha na primeira leitura devolve 503 e o corpo não inclui conteúdo protegido. |

O escopo também cobre a Central de Projetos, Portfólio, Visão Executiva, Demandas 360, filas pessoais, fragmentos e prévia do Kanban, documentos e PDF, opções de demanda, ações e consulta EA por demanda. O vínculo é aplicado também a projetos pai, versões compartilhadas e relações entre issues antes de sua exibição. As consultas exatas usam `subproject_id=!*` para excluir descendentes. O Project 360 responde 503 se o upstream devolve uma página que cruza esse limite. No modo real, a autorização por vínculo se soma à visibilidade Redmine do próprio usuário. Antes de consultar issues, o cliente confirma o ID retornado por `/users/current.json` com `X-Redmine-Switch-User`. Falha ou divergência na confirmação encerra a consulta sem tentar de novo com a conta técnica. [Leitor com escopo](../../app/web/services/scoped_redmine_reader.py) · [Cliente Redmine](../../app/modules/redmine/client/redmine_client.py) · [Regressões web](../../tests/functional/test_project_access_scope.py) · [Contrato HTTP simulado](../../tests/unit/test_redmine_client.py)

A implementação consulta visibilidade de issues, journals e relações conforme o usuário efetivo no Redmine. A conta técnica deve ter capacidade de representação no piloto, como já era exigido na escrita. O contrato foi conferido no código do Redmine 6.1 e em transporte simulado. [Filtro de projeto](https://github.com/redmine/redmine/blob/6.1-stable/app/models/query.rb#L890) · [Representação do usuário](https://github.com/redmine/redmine/blob/6.1-stable/app/controllers/application_controller.rb#L165) · [Visibilidade de journals e relações](https://github.com/redmine/redmine/blob/6.1-stable/app/controllers/issues_controller.rb#L88)

## Estabilização da suíte

As 72 falhas originais se dividem em duas causas observadas. **71 casos** de portal ou submissão usavam mocks Redmine sem configurar o perfil da requisição. A passagem com demo explícito eliminava essas falhas. Os cenários afetados agora declaram a fixture `demo_portal` individualmente. Os testes de identidade institucional e de negação continuam configurando o modo real.

**Um caso** da Central de Notificações combinava uma fixture de 13/10/2026 e uma janela de sete dias baseada no relógio atual. O relógio agora é controlado no teste. Três regressões cobrem um segundo antes do limite, o limite inclusivo e um segundo depois. As mesmas datas são gravadas em UTC e no deslocamento de Cuiabá na virada do dia. O SQLite compara os instantes e ordena os resultados independentemente do deslocamento textual. [Filtro e ordenação](../../app/web/services/notification_store.py) · [Regressões temporais](../../tests/functional/test_notifications.py)

A infraestrutura de teste usa SQLite, rascunhos e configuração temporários por caso. Desabilita leitura do `.env` e bloqueia transportes HTTP e SMTP reais na suíte local. Os opt-ins da integração Redmine mantêm os guards próprios. Uma passagem intermediária mostrou que a coleta de notificações contaminava as asserções de consulta da Central de Demandas quando o cache começava vazio. Os testes da Central passaram a isolar essa coleta acessória, mantendo a projeção coberta em sua própria suíte. O ledger fecha explicitamente as conexões SQLite. [Fixtures](../../tests/conftest.py) · [Testes de Demandas](../../tests/functional/test_demand_center.py) · [Ledger](../../app/web/services/operation_ledger.py)

## Execuções

Windows e Python 3.13.1, em cópia isolada sem `.env` ou `config.yaml` e sem as quatro flags de escrita. A segunda passagem completa definiu somente `GOVFLOW_DEMO_MODE=true` após a primeira.

| Perfil | Baseline auditada | Etapa 01B |
| --- | --- | --- |
| Limpo, sem configuração local | 296 aprovados, 72 falhas, 4 ignorados, 81% de cobertura | 386 aprovados, 0 falhas, 4 ignorados, 85% de cobertura |
| Demo explicitamente habilitado | 367 aprovados, 1 falha, 4 ignorados, 84% de cobertura | 386 aprovados, 0 falhas, 4 ignorados, 85% de cobertura |
| Verificações locais | Ruff e validate aprovados | Ruff, `pip check`, version 1.0.0, validate (24 checks) e doctor (41 checks) com saída 0 |
| Smoke HTTP sem serviços | Não executado como verificação separada | Live e estático 200. Ready sem Redmine 503. Dashboard, projeto e demanda anônimos 403. |

Comandos da suíte. `python -m pytest -q -rs --tb=short --junitxml=<arquivo>` em cada perfil, com as variáveis `GOVFLOW_*` removidas do ambiente inicial. Logs locais e JUnit ficam em `.local-backups/etapa-01b/`. Os arquivos são `pytest-clean-final.txt`, `pytest-clean-final.xml`, `pytest-demo-final.txt`, `pytest-demo-final.xml`, `ruff.txt`, `validate.txt`, `doctor.txt`, `pip-check.txt` e `smoke.txt`. O aviso restante é de depreciação do TestClient na combinação instalada de Starlette e HTTPX. Os quatro testes de escrita no Redmine permaneceram ignorados.

## Riscos residuais e dependências

| Prioridade | Pendência | Aceite necessário |
| --- | --- | --- |
| P0 | Proxy e conta Redmine no ambiente SEMA | Confirmar identidade, headers preservados, representação e segregação de issues e journals privados com contas piloto e leitura autorizada. |
| P0 | Instalação reproduzível | Build da imagem, distribuição de YAML, dependências e volume persistente continuam a frente de empacotamento da auditoria. |
| P1 | Notificações persistidas, mudanças externas e prazo | Validar a política de visibilidade de projeções já gravadas quando uma issue muda de projeto ou privacidade. Scheduler, inatividade e entrega SMTP continuam pendentes. |
| P1 | Redmine, EA e PDS institucionais | Validar a infraestrutura e os contratos em ambiente homologado. Nenhuma escrita institucional foi executada nesta etapa. |
| P2 | Custo das consultas e dependências | Medir escopo de muitos projetos, páginas profundas e lookup de relações. Acompanhar a depreciação do TestClient no pipeline de dependências. |

## Git e reversão

A referência inicial `dc226a8` foi preservada no bundle local `.local-backups/etapa-01b/base.bundle`. Os 203 hashes do delta preexistente da auditoria coincidiam antes das alterações. A baseline local de código, testes e YAML necessários ao checkout foi registrada em um commit pai separado `86ca60e`, em uma cópia de revisão. O commit seguinte na branch local `codex/govflow-etapa-01b` contém somente o delta da Etapa 01B. O índice e o HEAD da branch de trabalho original foram preservados. A lista exata de arquivos da etapa está em `git show --name-status codex/govflow-etapa-01b`.

O commit da etapa pode ser revertido na branch de revisão para recuperar o checkpoint de código. A recuperação da árvore de trabalho original usa o manifesto e o ZIP local da [auditoria](auditoria-2026-11-09/evidencias.md#referência-recuperável). As duas referências são locais. Nenhuma publicação ou avanço para o Prompt 02 integra esta etapa.
