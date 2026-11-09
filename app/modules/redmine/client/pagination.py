"""Paginação centralizada e defensiva para coleções da API Redmine."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import TypeVar

import httpx
from pydantic import BaseModel

Model = TypeVar("Model", bound=BaseModel)
Scalar = int | str


class RedminePaginationError(ValueError):
    """Resposta paginada inválida ou incapaz de avançar com segurança."""


@dataclass(frozen=True)
class RedminePage[Model: BaseModel]:
    items: list[Model]
    total_count: int
    limit: int
    offset: int


class RedminePaginator:
    """Executa páginas e coleções completas sem duplicar regras no cliente."""

    def __init__(
        self,
        client: httpx.Client,
        response_observer: Callable[[httpx.Response], None] | None = None,
    ) -> None:
        self._client = client
        self._response_observer = response_observer

    def page(
        self,
        endpoint: str,
        key: str,
        model: type[Model],
        *,
        limit: int,
        offset: int,
        params: Mapping[str, Scalar | None] | None = None,
        headers: Mapping[str, str] | None = None,
    ) -> RedminePage[Model]:
        if limit <= 0 or offset < 0:
            raise RedminePaginationError("Limit e offset da paginação são inválidos.")
        query: dict[str, Scalar] = {"limit": limit, "offset": offset}
        query.update({name: value for name, value in (params or {}).items() if value is not None})
        response = self._client.get(endpoint, params=query, headers=headers)
        response.raise_for_status()
        if self._response_observer:
            self._response_observer(response)
        payload = response.json()
        values = payload.get(key, [])
        if not isinstance(values, list):
            raise RedminePaginationError(
                f"A resposta de {endpoint} não contém uma coleção '{key}'."
            )
        return RedminePage(
            items=[model.model_validate(value) for value in values],
            total_count=self._integer(payload.get("total_count"), len(values)),
            limit=self._integer(payload.get("limit"), limit),
            offset=self._integer(payload.get("offset"), offset),
        )

    def all(
        self,
        endpoint: str,
        key: str,
        model: type[Model],
        *,
        params: Mapping[str, Scalar | None] | None = None,
        page_size: int = 100,
        max_pages: int = 10_000,
    ) -> list[Model]:
        result: list[Model] = []
        seen_ids: set[object] = set()
        offset = 0
        for _ in range(max_pages):
            page = self.page(
                endpoint,
                key,
                model,
                limit=page_size,
                offset=offset,
                params=params,
            )
            for item in page.items:
                identifier = getattr(item, "id", None)
                if identifier is not None and identifier in seen_ids:
                    continue
                if identifier is not None:
                    seen_ids.add(identifier)
                result.append(item)
            if not page.items or page.offset + len(page.items) >= page.total_count:
                return result
            next_offset = page.offset + len(page.items)
            if next_offset <= offset:
                raise RedminePaginationError("A paginação do Redmine não avançou.")
            offset = next_offset
        raise RedminePaginationError("O limite seguro de páginas do Redmine foi excedido.")

    @staticmethod
    def _integer(value: object, default: int) -> int:
        return value if isinstance(value, int) else default
