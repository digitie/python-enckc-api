"""한국민족문화대백과사전 OpenAPI 페이지네이션 도우미."""

from __future__ import annotations

from collections.abc import AsyncIterator, Awaitable, Callable, Mapping
from typing import Any, TypeVar

from ._parsing import int_or_none
from .models import PaginatedResponse

T = TypeVar("T")


def has_next_page(response: PaginatedResponse[Any] | Mapping[str, Any]) -> bool:
    """응답에 다음 페이지가 있는지 확인합니다."""

    if isinstance(response, PaginatedResponse):
        page_no = response.page_no
        received = len(response.items)
        total_count = response.total_count
    else:
        page_no = _int_from_dict(response, "pageNo", default=1)
        total_count = _int_from_dict(response, "totalCount", default=0)
        items = response.get("items")
        received = (
            len(items)
            if isinstance(items, list)
            else _int_from_dict(response, "pageSize", default=0)
        )

    # 응답의 `pageSize`·`totalPage`는 믿지 않는다. 실측(2026-12-02): `ps`가 10 미만이면 서버는
    # 실제로 5건씩 주면서 `pageSize=20`과 그 기준의 `totalPage`를 돌려준다. 그래서 실제로 받은 행
    # 수를 그 페이지의 크기로 본다. 이 함수만으로는 덜 찬 마지막 페이지 뒤에 빈 페이지 요청이
    # 한 번 더 갈 수 있다. `iter_pages`는 첫 페이지 행 수보다 덜 찬 페이지를 마지막으로 본다.
    if page_no < 1 or received < 1 or total_count < 1:
        return False
    return page_no * received < total_count


def next_page_no(response: PaginatedResponse[Any] | Mapping[str, Any]) -> int | None:
    """다음 페이지 번호를 반환하고, 마지막 페이지이면 `None`을 반환합니다."""

    if not has_next_page(response):
        return None
    if isinstance(response, PaginatedResponse):
        return response.page_no + 1
    return _int_from_dict(response, "pageNo", default=1) + 1




async def iter_pages(
    fetch_page: Callable[[int, int], Awaitable[PaginatedResponse[T]]],
    *,
    page_size: int = 20,
    start_page: int = 1,
    max_pages: int = 100,
    max_items: int | None = None,
) -> AsyncIterator[PaginatedResponse[T]]:
    """비동기로 페이지를 순회하며 `PaginatedResponse[T]`를 생성합니다."""

    if start_page < 1:
        raise ValueError("start_page must be >= 1")
    if page_size < 1:
        raise ValueError("page_size must be >= 1")
    if max_pages < 1:
        raise ValueError("max_pages must be >= 1")
    if max_items is not None and max_items < 1:
        raise ValueError("max_items must be >= 1")

    page_no = start_page
    pages_seen = 0
    items_seen = 0
    full_page_rows: int | None = None

    while pages_seen < max_pages:
        page_resp = await fetch_page(page_no, page_size)
        yield page_resp

        pages_seen += 1
        items_seen += len(page_resp.items)
        if max_items is not None and items_seen >= max_items:
            return

        # 첫 페이지부터 읽었으면 받은 행 누계로 끝을 안다(응답 `pageSize`와 무관).
        if start_page == 1 and items_seen >= page_resp.total_count:
            return
        # 서버의 실제 페이지 크기는 첫 페이지 행 수다. 그보다 덜 찬 페이지는 마지막이다.
        received = len(page_resp.items)
        if full_page_rows is None:
            full_page_rows = received
        elif received < full_page_rows:
            return
        if not has_next_page(page_resp):
            return
        page_no += 1


def _int_from_dict(body: Mapping[str, Any], key: str, *, default: int) -> int:
    if key not in body:
        raise KeyError(f"missing pagination field {key!r} in response mapping")
    val = int_or_none(body.get(key))
    return val if val is not None else default
