# Roteiro de demonstração GovFlow RC1 — SEMA/MT

Duração: 15–20 minutos. Use somente dados `[DEMO]`/`[RC1-DEMO]`. Explique no início
que o Role Simulator simula perfis para apresentação e não é autenticação institucional.

| Tempo | Objetivo | Tela e ação | Resultado esperado |
|---|---|---|---|
| 1 min | Apresentar a plataforma | Dashboard | Indicadores reais do Redmine e saúde visível |
| 1 min | Mostrar foco por papel | Meu Trabalho, Demandante | Navegação e ações compatíveis com o papel |
| 2 min | Registrar demanda | Nova Demanda | Wizard validado e ID real criado |
| 1 min | Provar integração | Abrir no Redmine | Mesmos campos, tracker e prioridade |
| 2 min | Tratar a entrada | Analista, detalhe | Triagem e análise com journal |
| 1 min | Demonstrar governança | Gestor, detalhe/gate | Priorizada e Planejada com G2/G3 |
| 2 min | Executar | Executor, Meu Trabalho | Em Execução e envio à validação |
| 1 min | Validar tecnicamente | Validador, detalhe | G5 aprovado e envio à homologação |
| 2 min | Tomar decisão | Homologador, detalhe | Aprovar com ressalva, com observação obrigatória |
| 1 min | Implantar e receber | Homologador/Fiscal | Implantada, Em Recebimento e Encerrada |
| 1 min | Auditar | Timeline | Histórico completo e 12 journals no cenário validado |
| 1 min | Provar Redmine → GovFlow | Alterar prioridade no Redmine e atualizar detalhe | Novo valor aparece sem persistência fictícia |
| 1 min | Mostrar governança | Governança / Gates | Catálogo 12/7, gates 8/8 e rastreabilidade |
| 1 min | Delimitar POC | Engenharia / EA Demo | Provider claramente marcado como DEMO |
| 1 min | Encerrar | Roadmap | Identidade, EA real, GitLab, DevSecOps e upload na evolução |

## Preflight

1. Execute `govflow doctor` e confirme os itens RC1.
2. Execute o preparador em modo plano e confirme `PLAN_CREATE=0`.
3. Execute `python scripts/run_rc1_golden_path.py` e confirme a issue existente #41.
4. Habilite `GOVFLOW_DEMO_MODE=true` e `GOVFLOW_PRESENTATION_MODE=true` somente no
   ambiente controlado.
5. Abra previamente Dashboard, Redmine #41, Meu Trabalho, Governança e Engenharia.

## Contingência

Se o Redmine estiver indisponível, não simule dados reais: mostre o estado amigável e
o diagnóstico. Use os artefatos de validação como evidência, sem expor credenciais.
