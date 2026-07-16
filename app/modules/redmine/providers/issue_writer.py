"""Provider de escrita limitado à criação de issues."""

import httpx

from app.modules.redmine.application.models import CreatedIssue


class IssueWriter:
    """Único adaptador de escrita do MVP; emite somente POST /issues.json."""

    def __init__(
        self,
        base_url: str,
        api_key: str | None,
        client: httpx.Client | None = None,
    ) -> None:
        headers = {"X-Redmine-API-Key": api_key} if api_key else {}
        self._client = client or httpx.Client(
            base_url=base_url.rstrip("/"),
            headers=headers,
            timeout=10,
        )

    def create(self, issue: dict[str, object]) -> CreatedIssue:
        response = self._client.post("/issues.json", json={"issue": issue})
        response.raise_for_status()
        return CreatedIssue.model_validate(response.json()["issue"])
