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


def _page(p: int, rows: list[str], total: int) -> PaginatedResponse[ArticleListItem]:
    return PaginatedResponse[ArticleListItem](
        currentCount=len(rows), totalCount=total, pageNo=p, pageSize=20, totalPage=1,
        items=[ArticleListItem(eid=eid, headword="h") for eid in rows],
    )


async def test_iter_pages_from_first_page_continues_past_short_non_last_page() -> None:
    """덜 찬 중간 페이지(5→3→5)에서 멈추면 안 된다. 끝은 행 누계와 totalCount로만 정한다."""
    layout = {
        1: ["a1", "a2", "a3", "a4", "a5"],
        2: ["b1", "b2", "b3"],
        3: ["c1", "c2", "c3", "c4", "c5"],
    }

    async def fetch(p: int, ps: int) -> PaginatedResponse[ArticleListItem]:
        return _page(p, layout.get(p, []), 13)

    pages = [page async for page in iter_pages(fetch, page_size=5)]
    assert [len(page.items) for page in pages] == [5, 3, 5]


async def test_iter_pages_stops_when_server_repeats_last_page() -> None:
    """범위 밖 페이지에 마지막 페이지를 다시 돌려주는 서버에서 같은 행을 두 번 내보내지 않는다."""

    async def fetch(p: int, ps: int) -> PaginatedResponse[ArticleListItem]:
        n = min(p, 3)
        return _page(n, [f"E{n}_{i}" for i in range(5)], 100)

    for start in (1, 2):
        pages = [page async for page in iter_pages(fetch, page_size=5, start_page=start)]
        eids = [item.eid for page in pages for item in page.items]
        assert len(eids) == len(set(eids))
        assert pages[-1].items[0].eid == "E3_0"


def test_has_next_page_short_last_page_is_last_when_requested_size_known() -> None:
    last = _page(8, [f"E{i}" for i in range(15)], 155)
    assert has_next_page(last, page_size=20) is False
    assert has_next_page(last) is True  # 요청 크기를 모르면 받은 행 수로만 판단한다.
    quirk = _page(1, [f"E{i}" for i in range(5)], 160)
    assert has_next_page(quirk, page_size=9) is True  # ps=9에 5건 — 마지막이 아니다.
    assert has_next_page(_page(32, [f"E{i}" for i in range(5)], 160), page_size=5) is False


async def test_has_next_page_reads_requested_size_from_client_metadata() -> None:
    import httpx

    media = {"mid": "m", "mediaType": None, "koglType": None, "url": None, "caption": None,
             "description": None, "copyrightDisplay": None}
    body = {"currentCount": 15, "totalCount": 155, "pageNo": 8, "pageSize": 20, "totalPage": 8,
            "items": [media] * 15}

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=body)

    session = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    async with EnckcClient("test-key", session=session, max_rps=1000) as client:
        page = await client.medias.list(page=8, page_size=20)
    # 요청 ps=20을 metadata에서 읽어, 15건만 온 8쪽을 마지막으로 본다(빈 9쪽 요청 없음).
    assert has_next_page(page) is False


async def test_iter_pages_start_page_gt_1_with_clamped_page_size() -> None:
    """start_page>1에서 서버가 요청 ps보다 적은 고정 건수(ps=9→5건)를 줘도 조기 종료하지 않는다."""

    async def fetch(p: int, ps: int) -> PaginatedResponse[ArticleListItem]:
        start = (p - 1) * 5
        stop = min(start + 5, 20)
        rows = [f"E{n}" for n in range(start, stop)]
        return _page(p, rows, 20)

    pages = [page async for page in iter_pages(fetch, page_size=9, start_page=2)]
    assert [page.page_no for page in pages] == [2, 3, 4]
    assert sum(len(page.items) for page in pages) == 15


def test_has_next_page_mapping_null_items_returns_false() -> None:
    body = {"pageNo": 1, "pageSize": 20, "totalCount": 100, "items": None}
    assert has_next_page(body) is False


def test_next_page_no_forwards_page_size() -> None:
    last = _page(8, [f"E{i}" for i in range(15)], 155)
    assert next_page_no(last, page_size=20) is None
    assert next_page_no(last) == 9
