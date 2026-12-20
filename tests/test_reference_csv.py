"""두 원본의 인코딩·구조 검증과 실측 원본 회귀."""

from pathlib import Path

import pytest

from enckc import EnckcParseError, download_reference_csvs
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


@pytest.mark.integration
async def test_live_reference_csvs() -> None:
    first, second = await download_reference_csvs()
    assert sum(1 for _ in articles(first)) == 73587
    assert sum(1 for _ in media(second)) == 71418
