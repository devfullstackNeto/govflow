# Módulo Redmine

## Escopo

O módulo em `app/modules/redmine/` é exclusivamente de leitura. Ele não contém
operações POST, PUT, PATCH ou DELETE e não altera qualquer dado do Redmine.

## Configuração

Defina as credenciais fora do repositório:

```dotenv
GOVFLOW_REDMINE_URL=https://redmine.example
GOVFLOW_REDMINE_API_KEY=token-de-leitura
```

Os valores também podem ser fornecidos no YAML por `redmine_url` e `redmine_api_key`.
As regras de precedência do Runtime permanecem YAML, ambiente e linha de comando.

## Endpoints suportados

| Recurso | Endpoint |
| --- | --- |
| Usuários | `GET /users.json` |
| Projetos | `GET /projects.json` |
| Trackers | `GET /trackers.json` |
| Papéis | `GET /roles.json` |
| Status | `GET /issue_statuses.json` |
| Campos personalizados | `GET /custom_fields.json` |
| Prioridades | `GET /enumerations/issue_priorities.json` |

O `doctor` consulta esses recursos quando o Redmine está configurado e apresenta as
quantidades de projetos, usuários, trackers, papéis e status. A versão exibida é o
cabeçalho `X-Redmine-API-Version`, quando o servidor o fornece. O Redmine não expõe
uma versão de servidor padronizada pela REST API.

Plugins são consultados somente via `GET /plugins.json`, caso esse endpoint opcional
esteja disponível. Em instalações padrão, ele pode não existir; nesse caso o relatório
informa que a contagem é indisponível, sem tratar isso como alteração ou falha de dados.

## Limites

`RedmineClient` só possui métodos `get_*`. Os repositórios delegam apenas a esses
métodos e os modelos Pydantic ignoram campos extras para compatibilidade entre versões.
