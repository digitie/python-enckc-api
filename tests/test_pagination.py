"""페이지네이션 헬퍼 및 순회 테스트."""

from __future__ import annotations

import pytest

from enckc import EnckcClient
from enckc.models import ArticleListItem, PaginatedResponse
from enckc.pagination import has_next_page, iter_pages, next_page_no


def _mock_page(page_no: int, total_pages: int = 3) -> PaginatedResponse[ArticleListItem]:
    return PaginatedResponse[ArticleListItem](
        currentCount=2,
        totalCount=total_pages * 2,
        pageNo=page_no,
        pageSize=2,
        totalPage=total_pages,
        items=[
            ArticleListItem(eid=f"E{page_no}_1", headword=f"항목_{page_no}_1"),
            ArticleListItem(eid=f"E{page_no}_2", headword=f"항목_{page_no}_2"),
        ],
    )


def test_has_next_page_and_next_page_no():
    page1 = _mock_page(1, total_pages=3)
    assert has_next_page(page1) is True
    assert next_page_no(page1) == 2

    page3 = _mock_page(3, total_pages=3)
    assert has_next_page(page3) is False
    assert next_page_no(page3) is None


async def test_iter_pages():
    pages = [item async for item in iter_pages(_fetch_three_pages, page_size=2)]
    assert len(pages) == 3
    assert pages[0].page_no == 1
    assert pages[1].page_no == 2
    assert pages[2].page_no == 3


async def test_iter_pages_max_items():
    pages = [item async for item in iter_pages(_fetch_three_pages, page_size=2, max_items=3)]
    assert len(pages) == 2


@pytest.mark.asyncio
async def test_async_iter_pages():
    async def fetch(p: int, ps: int) -> PaginatedResponse[ArticleListItem]:
        return _mock_page(p, total_pages=2)

    pages = [p async for p in iter_pages(fetch, page_size=2)]
    assert len(pages) == 2
    assert pages[1].page_no == 2


async def test_iter_all_exact_max_items():
    client = EnckcClient(api_key="test-key")

    # mock articles.list to return pages of 20 items
    async def mock_list(page: int = 1, page_size: int = 20):
        return PaginatedResponse[ArticleListItem](
            currentCount=20,
            totalCount=100,
            pageNo=page,
            pageSize=page_size,
            totalPage=5,
            items=[
                ArticleListItem(eid=f"E{page}_{i}", headword=f"항목_{page}_{i}") for i in range(20)
            ],
        )

    client.articles.list = mock_list  # type: ignore[assignment]
    items = [item async for item in client.articles.iter_all(page_size=20, max_items=5)]
    # Must yield exactly 5 items, not 20!
    assert len(items) == 5
    assert items[0].eid == "E1_0"
    assert items[4].eid == "E1_4"


async def _fetch_three_pages(p: int, ps: int) -> PaginatedResponse[ArticleListItem]:
    return _mock_page(p, total_pages=3)


async def test_iter_pages_ignores_misreported_page_size() -> None:
    """실측 재현: ps=5 요청에 서버는 5건을 주면서 pageSize=20·totalPage=8을 돌려준다."""

    async def fetch(p: int, ps: int) -> PaginatedResponse[ArticleListItem]:
        assert ps == 5
        start = (p - 1) * 5
        rows = [
            ArticleListItem(eid=f"E{n:05d}", headword=f"항목{n}")
            for n in range(start, min(start + 5, 160))
        ]
        return PaginatedResponse[ArticleListItem](
            currentCount=len(rows), totalCount=160, pageNo=p, pageSize=20, totalPage=8, items=rows
        )

    pages = [page async for page in iter_pages(fetch, page_size=5, max_pages=100)]
    assert len(pages) == 32
    assert sum(len(page.items) for page in pages) == 160
    assert has_next_page(pages[7]) is True  # 옛 계산(8*20 >= 160)은 여기서 멈췄다.
    assert has_next_page(pages[-1]) is False


async def test_iter_pages_from_later_start_page_stops_on_short_page() -> None:
    async def fetch(p: int, ps: int) -> PaginatedResponse[ArticleListItem]:
        start = (p - 1) * 5
        stop = min(start + 5, 23)
        rows = [ArticleListItem(eid=f"E{n}", headword="h") for n in range(start, stop)]
        return PaginatedResponse[ArticleListItem](
            currentCount=len(rows), totalCount=23, pageNo=p, pageSize=20, totalPage=2, items=rows
        )

    pages = [page async for page in iter_pages(fetch, page_size=5, start_page=3)]
    assert sum(len(page.items) for page in pages) == 13
    assert len(pages) == 3


def test_has_next_page_mapping_uses_received_rows() -> None:
    body = {"pageNo": 1, "pageSize": 20, "totalCount": 160, "items": [{}] * 5}
    assert has_next_page(body) is True
    assert has_next_page({**body, "pageNo": 32}) is False
    assert has_next_page({**body, "items": []}) is False
