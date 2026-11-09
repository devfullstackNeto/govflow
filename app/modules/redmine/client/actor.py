"""Confirm Redmine impersonation before consuming or modifying protected data."""

import httpx


def verify_actor(client: httpx.Client, login: str, user_id: int | None) -> None:
    try:
        response = client.get(
            "/users/current.json", headers={"X-Redmine-Switch-User": login}
        )
        response.raise_for_status()
        observed = response.json()["user"]
        matches = (
            type(observed["id"]) is int and observed["id"] == user_id if user_id is not None
            else str(observed["login"]).casefold() == login.casefold()
        )
        if not login or not matches:
            raise ValueError("Unexpected Redmine actor")
    except (httpx.HTTPError, KeyError, TypeError, ValueError) as error:
        raise httpx.RequestError("Não foi possível confirmar o usuário Redmine.") from error
