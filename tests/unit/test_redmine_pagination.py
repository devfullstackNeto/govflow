import httpx
import pytest
from pydantic import BaseModel

from app.modules.redmine.client.pagination import (
    RedminePaginationError,
    RedminePaginator,
)


class Item(BaseModel):
    id: int
    name: str


def test_paginator_reads_all_pages_preserving_filters_and_order() -> None:
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        offset = int(request.url.params["offset"])
        assert request.url.params["project_id"] == "7"
        assert request.url.params["sort"] == "updated_on:desc"
        values = [
            {"id": identifier, "name": f"Item {identifier}"}
            for identifier in range(offset + 1, min(offset + 3, 6))
        ]
        return httpx.Response(
            200,
            json={
                "items": values,
                "total_count": 5,
                "limit": 2,
                "offset": offset,
            },
        )

    paginator = RedminePaginator(
        httpx.Client(
            transport=httpx.MockTransport(handler),
            base_url="https://redmine.example",
        )
    )

    items = paginator.all(
        "/items.json",
        "items",
        Item,
        params={"project_id": 7, "sort": "updated_on:desc"},
        page_size=2,
    )

    assert [item.id for item in items] == [1, 2, 3, 4, 5]
    assert [request.url.params["offset"] for request in requests] == ["0", "2", "4"]


def test_paginator_stops_on_empty_page_and_deduplicates_ids() -> None:
    pages = {
        0: [{"id": 1, "name": "One"}, {"id": 2, "name": "Two"}],
        2: [{"id": 2, "name": "Two"}, {"id": 3, "name": "Three"}],
        4: [],
    }

    def handler(request: httpx.Request) -> httpx.Response:
        offset = int(request.url.params["offset"])
        return httpx.Response(
            200,
            json={
                "items": pages[offset],
                "total_count": 10,
                "limit": 2,
                "offset": offset,
            },
        )

    paginator = RedminePaginator(
        httpx.Client(
            transport=httpx.MockTransport(handler),
            base_url="https://redmine.example",
        )
    )

    items = paginator.all("/items.json", "items", Item, page_size=2)

    assert [item.id for item in items] == [1, 2, 3]


def test_paginator_rejects_invalid_page_parameters_and_payload() -> None:
    paginator = RedminePaginator(
        httpx.Client(
            transport=httpx.MockTransport(lambda _request: httpx.Response(200, json={"items": {}})),
            base_url="https://redmine.example",
        )
    )

    with pytest.raises(RedminePaginationError, match="inválidos"):
        paginator.page("/items.json", "items", Item, limit=0, offset=0)
    with pytest.raises(RedminePaginationError, match="coleção"):
        paginator.page("/items.json", "items", Item, limit=25, offset=0)


def test_paginator_enforces_safe_page_limit() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        offset = int(request.url.params["offset"])
        return httpx.Response(
            200,
            json={
                "items": [{"id": offset + 1, "name": "Repeated pages"}],
                "total_count": 100,
                "limit": 1,
                "offset": offset,
            },
        )

    paginator = RedminePaginator(
        httpx.Client(
            transport=httpx.MockTransport(handler),
            base_url="https://redmine.example",
        )
    )

    with pytest.raises(RedminePaginationError, match="limite seguro"):
        paginator.all("/items.json", "items", Item, page_size=1, max_pages=2)
