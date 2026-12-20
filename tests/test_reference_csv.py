"""두 원본의 인코딩·구조 검증과 실측 원본 회귀."""

from pathlib import Path

import pytest

from enckc import EnckcClient, EnckcParseError, ReferenceIndex, download_reference_csvs
from enckc._reference_csv import articles, media

HEADER = "항목명,분야,웹사이트 주소\n"
ROW = "경복궁,예술·체육/건축,http://encykorea.aks.ac.kr/Contents/Item/E0002434\n"


def test_csv_sources(tmp_path: Path) -> None:
    path = tmp_path / "항목.csv"
    path.write_bytes((HEADER + ROW).encode("cp949"))
    assert list(articles(path)) == [("경복궁", "예술·체육/건축", "E0002434")]
    raw = '키워드, 제목,설명,추가\r\n궁궐/ 전각//궁궐,경복궁,"서울,\n종로구",x'
    assert list(media(raw.encode("utf-8-sig"))) == [("경복궁", "서울,\n종로구", ("궁궐", "전각"))]


@pytest.mark.parametrize(
    "bad",
    [
        HEADER,
        HEADER + ROW * 2,
        HEADER + ROW.replace(".kr/", ".kr.evil/"),
        HEADER + ROW.replace("E0002434", "E12"),
        HEADER + ROW.rstrip() + "/more",
        HEADER + '"unclosed',
        HEADER + "명칭,분야",
        "항목명,분야,분야\n" + ROW,
    ],
)
def test_bad_articles(bad: str) -> None:
    with pytest.raises(EnckcParseError, match="3059498"):
        list(articles(bad.encode()))


@pytest.fixture(scope="module")
async def live_index() -> ReferenceIndex:
    return ReferenceIndex.from_csv(*await download_reference_csvs())


@pytest.mark.integration
def test_live_reference_csvs(live_index: ReferenceIndex) -> None:
    assert (live_index.article_count, live_index.media_count) == (73587, 71418)
    for name, region, category, eid in [
        ("경복궁(景福宮)", "서울특별시 종로구", "궁궐", "E0002434"),
        ("화성", "경기 수원시", "성곽", "E0064671"),
        ("독도", "경상북도 울릉군", "섬", "E0015953"),
        ("통도사", "경남 양산시", "사찰", "E0059253"),
        ("명동성당", "서울 중구", "성당", "E0018240"),
        ("송도해수욕장", "경북 포항시", "해수욕장", "E0060211"),
        ("남산", "서울", "산", "E0011947"),
        ("남산", "경주", "산", "E0002841"),
    ]:
        hit = live_index.match(name, region=region, category=category)
        assert hit and hit.eid == eid and hit.description
    for name in ("백운산", "남산", "가야산", "세조", "읍성", "충장사", "송도해수욕장"):
        assert live_index.match(name) is None
    assert live_index.match("경복궁", region="부산") is None


@pytest.mark.integration
async def test_live_reference_to_article(live_index: ReferenceIndex) -> None:
    try:
        client = EnckcClient.from_env()
    except ValueError:
        pytest.skip("AKS 인증키 미설정")
    async with client:
        hit = live_index.match("불국사", region="경북 경주시", category="사찰")
        assert hit and hit.eid == "E0024933"
        detail = await client.articles.get(hit.eid)
        assert detail and detail.eid == hit.eid and detail.headword == hit.headword
        palace = live_index.match("경복궁")
        assert palace
        optional = await client.articles.get(palace.eid)
        assert optional is None or optional.eid == palace.eid


def test_path_limit(tmp_path: Path) -> None:
    path = tmp_path / "large.csv"
    with path.open("wb") as file:
        file.truncate(16 * 1024 * 1024 + 1)
    with pytest.raises(EnckcParseError, match="크기 초과"):
        list(articles(path))


@pytest.mark.parametrize(
    ("data", "message"), [(b"abc", "초과"), (b"ab", "SHA-256"), (b"a", "불일치")]
)
async def test_download_limits(monkeypatch: pytest.MonkeyPatch, data: bytes, message: str) -> None:
    import gzip
    from collections.abc import AsyncIterator

    import httpx

    from enckc import _reference_csv as module

    class Stream(httpx.AsyncByteStream):
        closed = False

        async def __aiter__(self) -> AsyncIterator[bytes]:
            yield gzip.compress(data)
            if len(data) > 2:
                pytest.fail("초과 후 추가 읽기")

        async def aclose(self) -> None:
            self.closed = True

    stream = Stream()

    def reply(_: httpx.Request) -> httpx.Response:
        return httpx.Response(200, headers={"Content-Encoding": "gzip"}, stream=stream)

    monkeypatch.setattr(module, "_FILES", (("3059498", "file", 2, "0" * 64),))
    monkeypatch.setattr(
        module, "build_client", lambda: httpx.AsyncClient(transport=httpx.MockTransport(reply))
    )
    with pytest.raises(EnckcParseError, match=message):
        await download_reference_csvs()
    assert stream.closed
