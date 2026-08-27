# Troubleshooting operacional

## Diagnóstico inicial

Execute `govflow doctor`, consulte `/environment` e capture o `X-Correlation-ID` da resposta.
Nunca encaminhe API keys, cookies, payload integral de demanda ou stack trace ao usuário.

## Redmine indisponível

1. Validar DNS/TLS e URL configurada.
2. Confirmar saúde do container/serviço e PostgreSQL.
3. Confirmar credencial e visibilidade do usuário da API.
4. Correlacionar horário com logs sanitizados.

Diferença entre total do banco e total visível na API não é automaticamente falha: projetos
privados, memberships e RBAC Redmine restringem o catálogo. Não criar bypass.

## Engenharia indisponível

Estados possíveis: `NÃO CONFIGURADO`, `INDISPONÍVEL`, `DEGRADADO`, `ONLINE`. Verifique Agent,
certificado, firewall, serviço EA, licença e repositório. Após três falhas, aguarde 30 segundos
para o circuito permitir nova tentativa. Não exponha erro COM ao usuário.

## Anexos 404

Enquanto `files/` não for entregue, metadata pode existir sem binário. O 404 é controlado e
não deve ser convertido em 500. Registre o identificador e inclua no processo de reconciliação.

## Lentidão

Verifique tempo e volume por rota, paginação e quantidade de chamadas Redmine. Não carregue
todo o catálogo quando uma página/contagem resolve. Priorize Dashboard, Projetos, Project 360,
Demandas e Histórico.

## Segurança

Se segredo aparecer em log ou Git: revogar imediatamente, interromper publicação, remover o
material da origem e revisar histórico com Segurança. Apenas apagar o arquivo no commit atual
não revoga uma credencial exposta.
