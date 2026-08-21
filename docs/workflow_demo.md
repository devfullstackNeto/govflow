# Acompanhamento institucional do workflow — Sprint 2.7

O GovFlow acompanha as demandas consultando o Redmine em tempo real. Esta camada é
estritamente de leitura: não oferece alteração de status, edição de issue ou persistência
própria.

## Rotas

- `GET /demands`: Central de Demandas, com filtros e links para os detalhes.
- `GET /demands/{issue_id}`: detalhe de uma issue, campos institucionais, journals e
  progresso visual do workflow.
- `GET /demo/workflow`: roteiro de demonstração ponta a ponta.

## Fluxo visual

O fluxo principal é apresentado em ordem, com etapas concluídas, atual e futuras:

`Nova → Em Triagem → Em Análise → Priorizada → Planejada → Em Execução → Em Validação Técnica → Em Homologação → Implantada → Encerrada`

Os status `Em Correção`, `Rejeitada` e `Cancelada` são reconhecidos como eventos
excepcionais. Quando o Redmine retorna journals com mudanças de `status_id`, o GovFlow
os traduz para os nomes dos status e exibe a transição, o usuário e a data.

## Demonstração

1. Abra o Dashboard.
2. Registre uma demanda pela Central de Registro.
3. Abra a issue no Redmine e altere manualmente o status conforme o workflow autorizado.
4. Retorne à Central ou ao detalhe da demanda para realizar uma nova consulta.
5. Confira o status atual e os journals disponíveis.

Se o Redmine não retornar journals, a tela informa essa limitação sem simular histórico.
Se estiver indisponível, a Central mostra um estado amigável e mantém o acesso ao
diagnóstico do ambiente.
