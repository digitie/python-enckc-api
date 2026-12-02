"""실제 Encykorea OpenAPI 서버 호출 E2E 라이브 통합 테스트."""

from __future__ import annotations

import pytest

from enckc import EnckcClient

# integration marker
pytestmark = pytest.mark.integration


@pytest.fixture
async def live_client():
    client = EnckcClient.from_env()
    yield client
    (await client.aclose())


async def test_live_articles_list(live_client: EnckcClient):
    # 원천 수록 건수는 바뀐다(2026-08 75,835 → 2026-12 15,835). 구조와 양수만 확인한다.
    resp = (await live_client.articles.list(page=1, page_size=20))
    assert resp.current_count > 0
    assert resp.total_count >= len(resp.items) > 0
    assert resp.page_no == 1
    assert len(resp.items) > 0
    assert resp.items[0].eid.startswith("E")


async def test_live_articles_search(live_client: EnckcClient):
    resp = (await live_client.articles.search(query="세종", page=1, page_size=20))
    assert resp.total_count > 0
    assert len(resp.items) > 0
    assert any("세종" in item.headword for item in resp.items)


async def test_live_article_detail_and_non_existent(live_client: EnckcClient):
    # 고정 EID는 원천에서 사라질 수 있다(E0029849는 2026-12 기준 204). 목록에서 얻은 EID를 쓴다.
    listed = (await live_client.articles.list(page=1, page_size=10))
    assert listed.items
    eid = listed.items[0].eid
    article = (await live_client.articles.get(eid))
    assert article is not None
    assert article.eid == eid
    assert article.headword
    assert article.raw and article.metadata is not None

    # 존재하지 않는 EID (204 No Content -> None)
    missing = (await live_client.articles.get("E99999999"))
    assert missing is None


async def test_live_medias_list(live_client: EnckcClient):
    resp = (await live_client.medias.list(page=1, page_size=20))
    assert resp.current_count > 0
    assert resp.total_count >= len(resp.items) > 0
    assert len(resp.items) > 0
    assert resp.items[0].mid is not None


async def test_live_medias_search(live_client: EnckcClient):
    resp = (await live_client.medias.search(query="훈민정음", page=1, page_size=20))
    assert resp.total_count > 0
    assert len(resp.items) > 0


async def test_live_media_detail(live_client: EnckcClient):
    # First get a valid mid from list
    m_list = (await live_client.medias.list(page=1, page_size=20))
    assert len(m_list.items) > 0
    mid = m_list.items[0].mid

    media = (await live_client.medias.get(mid))
    assert media is not None
    assert media.mid == mid
    assert media.url is not None


@pytest.mark.asyncio
async def test_live_async_client():
    async with EnckcClient.from_env() as aclient:
        resp = await aclient.articles.search("한글", page=1, page_size=2)
        assert resp.total_count > 0
        assert len(resp.items) == 2

        article = await aclient.articles.get(resp.items[0].eid)
        assert article is not None


async def test_live_small_page_size_iterates_without_truncation(live_client: EnckcClient):
    # ps<10이면 서버가 pageSize를 20으로 잘못 돌려준다. 받은 행 수로 다음 페이지를 판단해야 한다.
    first = await live_client.medias.search("경복궁", page=1, page_size=5)
    expected = min(first.total_count, 60)
    stream = live_client.medias.iter_all("경복궁", page_size=5, max_items=expected)
    items = [item async for item in stream]
    assert len(items) == expected
