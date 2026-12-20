"""인물·제도·동명 장소를 구분하는 보수적 매칭 회귀."""

import pytest
from pydantic import ValidationError

from enckc import ReferenceIndex


def make_index(articles: str, media: str) -> ReferenceIndex:
    rows = [
        f"{line},https://encykorea.aks.ac.kr/Article/E{i:07}"
        for i, line in enumerate(articles.splitlines(), 1)
    ]
    return ReferenceIndex.from_csv(
        ("항목명,분야,웹사이트 주소\n" + "\n".join(rows)).encode(),
        ("제목,설명,키워드\n" + media).encode(),
    )


@pytest.fixture
def index() -> ReferenceIndex:
    return make_index(
        "경복궁,예술·체육/건축\n경복궁,인물\n경주 남산,지리/자연지리\n남산,지리/자연지리\n"
        "백운산,지리/자연지리\n백운산,지리/자연지리\n통도사,종교·철학/불교",
        "경복궁,경복궁 전경.,궁궐\n경복궁,서울특별시 종로구에 있는 정궁.,궁궐/전각\n"
        "경주 남산,경북 경주시의 산.,산\n남산,서울 중구에 있는 산.,산\n"
        "백운산,강원도 영월군에 있는 산.,산\n양산 통도사,경남 양산시의 절.,사찰/절",
    )


def test_normalization(index: ReferenceIndex) -> None:
    result = index.match(" 서울시  종로구 경복궁（景福宮）", region="서울", category="고궁")
    assert result and result.model_dump(mode="json") == {
        "eid": "E0000001",
        "headword": "경복궁",
        "field": "예술·체육/건축",
        "url": "https://encykorea.aks.ac.kr/Article/E0000001",
        "media_title": "경복궁",
        "description": "서울특별시 종로구에 있는 정궁.",
        "keywords": ["궁궐", "전각"],
    }
    with pytest.raises(ValidationError):
        result.eid = "E0000002"  # type: ignore[misc]
    assert index.match("경복궁(서울)") == result
    assert index.match("경복궁(부산)") is None
    assert index.match("경복궁", category="사찰") is None
    assert index.match("경복궁", region="서울 서초구") is None
    assert index.match("경복궁", category="음식점") is None
    assert index.match("경복궁역") is None
    assert index.match("") is None


def test_region_disambiguation(index: ReferenceIndex) -> None:
    assert index.match("남산") is None
    assert index.match("백운산", region="강원특별자치도 영월군") is None
    seoul = index.match("남산", region="서울특별시", category="산")
    gyeongju = index.match("남산", region="경상북도 경주시", category="자연")
    assert seoul and seoul.eid == "E0000004"
    assert gyeongju and gyeongju.eid == "E0000003"
    assert index.match("경주남산", region="서울") is None
    assert index.match("경주 남산") == gyeongju
    assert index.match("통도사", region="경상남도 양산", category="사찰")
    assert index.match("통도사", region="경북") is None


@pytest.mark.parametrize("field", ["역사/조선시대사", "언어/문자", "제도", "사건", "불교/인물"])
def test_excludes_non_place_fields(field: str) -> None:
    index = make_index(f"금산,{field}", "금산,전북 김제시에 있는 산.,산")
    assert index.match("금산") is None


@pytest.mark.parametrize(
    "media",
    [
        "다른산,강원도에 있는 산.,산",
        "금산,,산",
        "금산,전경.,",
        "금산,서울 출신 승려.,사찰/산",
        "금산,서울의 궁궐.,궁궐",
    ],
)
def test_requires_compatible_media(media: str) -> None:
    assert make_index("금산,지리/자연지리", media).match("금산") is None


def test_tie_break_is_independent_of_row_order() -> None:
    rows = ["경복궁,서울의 정궁.,궁궐", "경복궁,서울의 궁전.,궁전"]
    first, second = [make_index("경복궁,건축", "\n".join(order)) for order in [rows, rows[::-1]]]
    assert first.match("경복궁") == second.match("경복궁") is not None


def test_conflicting_locations_without_eid_in_media() -> None:
    index = make_index(
        "충장사,건축\n읍성,건축\n철명편,종교·철학/유교",
        "충장사,광주 동구의 사당.,사당\n충장사,충남 당진시의 사당.,사당\n"
        "태안읍성,충남 태안군의 읍성.,성곽\n철명편,지정된 보물.,보물",
    )
    assert index.match("충장사", region="광주") is None
    assert index.match("태안읍성") is None
    assert index.match("읍성") is None
    assert index.match("철명편") is None


def test_article_prefix_beats_unqualified_homonym() -> None:
    index = make_index(
        "송도해수욕장,지리/인문지리\n포항송도해수욕장,지리/인문지리",
        "송도해수욕장,경북 포항시 남구의 해수욕장.,해변",
    )
    assert index.match("송도해수욕장") is None
    assert index.match("송도해수욕장", region="부산") is None
    hit = index.match("송도해수욕장", region="포항")
    assert hit and hit.eid == "E0000002"
    assert index.match("포항 송도해수욕장") == hit


def test_same_province_is_not_same_city() -> None:
    index = make_index("금강사,건축", "금강사,경북 포항시의 절.,절\n금강사,경북 경주시의 절.,절")
    assert index.match("금강사", region="경북 경주시") is None


@pytest.mark.parametrize(
    ("address", "right", "wrong"),
    [
        ("경기도 광주시", "경기 광주시", "광주광역시"),
        ("광주광역시 북구", "광주광역시 북구", "경기도 광주시"),
        ("광주광역시", "광주광역시", "경기 광주시"),
    ],
)
def test_gwangju(address: str, right: str, wrong: str) -> None:
    index = make_index("가상산,지리/자연지리", f"가상산,{address}에 있는 산.,산")
    assert index.match("가상산", region=right)
    assert index.match(f"가상산({right})")
    assert index.match(f"{right} 가상산")
    for hint in (wrong, "광주", "광주시", "경기 광주광역시", "경기 광주시 북구"):
        assert index.match("가상산", region=hint) is None
        assert index.match(f"가상산({hint})") is None


def test_ambiguous_address_still_conflicts() -> None:
    index = make_index(
        "가상사,예술·체육/건축",
        "가상사,광주 동구에 있는 사당.,사당\n가상사,충남 당진시에 있는 사당.,사당",
    )
    assert index.match("가상사") is None
    assert index.match("가상사", region="충남") is None
