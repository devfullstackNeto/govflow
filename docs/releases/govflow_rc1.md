# GovFlow 0.9.0-rc1

## Objetivo e escopo

Release Candidate para demonstração institucional controlada da governança do PDS
2.0, do registro ao encerramento, usando o Redmine piloto como fonte de verdade.

## Arquitetura e funcionalidades

O fluxo preserva `Web → Service → Use Case → Provider/Repository → Redmine`.
Inclui Dashboard, Central e Wizard de Demandas, detalhe em tempo real, timeline, Meu
Trabalho, governança, RBAC, gates G1-G8, operações governadas, health check e CLI.
Configuração institucional é declarativa em YAML; segredo Redmine vem apenas do ambiente.

## Integrações

- **Redmine:** real e bidirecional no piloto; o GovFlow escreve operações autorizadas e
  sempre relê o estado atual do Redmine.
- **Enterprise Architect:** provider DEMO, identificado visualmente, sem integração real.
- **Identidade corporativa, GitLab e DevSecOps:** não configurados nesta RC1.

## PDS, papéis e gates

O catálogo possui 12 macroestados, 7 estados auxiliares, 8 gates e 42 transições
únicas. Papéis: Demandante, Gestor, Analista CSTI, Executor, Validador Técnico,
Homologador, Fiscal, Governança e Administrador. O mapping de Governança ainda usa o
administrador no piloto e permanece uma decisão institucional.

Aprovação com ressalva exige observação. O caminho pós-implantação cobre Pronta para
Implantação, Implantada, Em Recebimento e Encerrada. Consulte a
[matriz de rastreabilidade](../../artifacts/rc1/pds_rc1_traceability_matrix.md).

## Execução

```powershell
pip install -e ".[dev]"
govflow version
govflow doctor
govflow web
```

Variáveis obrigatórias: `GOVFLOW_REDMINE_URL`, `GOVFLOW_REDMINE_API_KEY` e
`GOVFLOW_REDMINE_TRACKER_ID`. Para apresentação controlada, habilite explicitamente
`GOVFLOW_DEMO_MODE=true` e `GOVFLOW_PRESENTATION_MODE=true`. Nunca registre a chave em
HTML, logs, screenshots ou documentos.

## Preparação e demonstração

Use `scripts/prepare_rc1_demo.rb` no container Redmine para planejar/preparar as seis
demandas `[DEMO]`. Use `scripts/run_rc1_golden_path.py` para planejar ou `--apply` para
executar uma única issue idempotente `[RC1-DEMO]`. O roteiro detalhado está em
[govflow_rc1_sema_demo.md](../demo/govflow_rc1_sema_demo.md).

## Limitações e roadmap

- Upload binário de evidências: RC2; campos e journals cobrem a demonstração.
- Autenticação institucional e papel dedicado de Governança: decisão da SEMA.
- EA real, GitLab, DevSecOps, hardening e infraestrutura produtiva: posteriores.
- A RC1 é adequada para apresentação e piloto controlado, não para produção.
