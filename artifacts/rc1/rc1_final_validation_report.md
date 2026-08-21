# Relatório de validação final — GovFlow RC1

Data: 15/08/2026. Ambiente: Redmine piloto local, autorizado e controlado.

## Resultado executivo

- Catálogo: 12/12 macroestados, 7/7 auxiliares, 8/8 gates.
- Workflow: 42 transições únicas apó reconciliação idempotente.
- Golden Path: issue real #41, final `Encerrada`, 12 journals.
- GovFlow → Redmine: PASS.
- Redmine → GovFlow: PASS, confirmado por alteração direta de prioridade e releitura.
- Dataset: issues #35 a #40, seis estados de demonstração, sem exclusão de dados alheios.
- Dataset idempotente: `PLAN_CREATE=0`; Golden Path idempotente: `PLAN_EXISTING=41`.
- Qualidade: Ruff sem erros; 159 testes passaram, 1 integração opt-in foi ignorada;
  cobertura total de 84%.
- Health check: 55 verificações aprovadas na consolidação final da RC1;
  Redmine com 3 projetos, 9 usuários, 5 trackers, 8 papéis, 25 status e 49 campos.
- Inspeção visual: Dashboard, Nova Demanda, detalhe #41, Meu Trabalho, Homologação,
  Governança/Gates e EA Demo renderizados sem erro e capturados em `screenshots/`.

O inventário anterior informava 47 transições. A auditoria detectou cinco linhas
duplicadas do papel Triagem, removidas pelo reconciliador. O total correto e repetível é
42; duas reaplicações consecutivas mantiveram esse total.

## Personas e segregação

| Persona | Usuário piloto | Papel Redmine | Papel GovFlow | Resultado |
|---|---|---|---|---|
| Demandante | `piloto_demandante` | Demandante | Demandante | cria/complementa; não valida nem homologa — PASS |
| Gestor | `piloto_gestor` | Gerente | Gestor | prioriza e planeja — PASS |
| Analista | `piloto_analista` | Analista CSTI | Analista CSTI | tria e analisa; não homologa — PASS |
| Executor | `piloto_executor` | Executor / Fábrica | Executor | executa/encaminha; não homologa — PASS |
| Validador | `piloto_validador` | Validador Técnico | Validador Técnico | valida tecnicamente — PASS |
| Homologador | `piloto_homologador` | Homologador | Homologador | aprova, ressalva, reprova ou bloqueia; não executa — PASS |
| Fiscal | `piloto_fiscal` | Fiscal | Fiscal | recebe e encerra; não executa — PASS |
| Administrador | `admin` | Administrador | Administrador | administra globalmente — PASS |
| Governança / CPQSI | `admin` | Administrador | Governança / CPQSI | mapping dedicado não configurado — NOT_CONFIGURED |

Nenhuma credencial é registrada neste artefato.

## Limitações controladas

- EA Provider: DEMO; integração real não configurada.
- Identidade institucional: NOT_CONFIGURED; Role Simulator é somente demonstração.
- GitLab e DevSecOps: NOT_CONFIGURED.
- Upload binário: roadmap RC2; evidências RC1 usam campos e journals.
- A aplicação não está endurecida nem implantada para produção.

## Reprodutibilidade

```powershell
docker exec redmine_app bundle exec rails runner /usr/src/redmine/scripts/prepare_rc1_demo.rb
python scripts/run_rc1_golden_path.py
python -m app doctor
python -m ruff check .
python -m pytest
```

O primeiro comando é plano por padrão; `--apply` exige decisão deliberada e nunca apaga
demandas que não possuam o prefixo de demonstração.
