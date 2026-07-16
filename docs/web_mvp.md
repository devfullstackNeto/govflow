# MVP Web

O MVP usa FastAPI e Jinja2 em `app/web/`. Templates recebem apenas modelos e resultados
de casos de uso; nunca acessam `RedmineClient`. Configure `GOVFLOW_REDMINE_URL`,
`GOVFLOW_REDMINE_API_KEY` e `GOVFLOW_REDMINE_TRACKER_ID` no `.env`.

Instale com `pip install -e ".[dev]"` e execute `govflow web` ou
`uvicorn app.web.main:app --reload --port 8000`. Acesse `http://localhost:8000`.

O dashboard e a listagem usam GETs. A criação de demanda usa exclusivamente
`POST /issues.json`, com título, descrição e metadados textuais. Demonstre à SEMA
configurando um Redmine de teste, abrindo o Dashboard, criando uma demanda e seguindo o
link da issue criada. Execute testes com `pytest`.
