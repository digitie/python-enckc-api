"""백과사전 항목과 미디어 설명으로 검증한 장소 인덱스."""

from __future__ import annotations

import re
import unicodedata
from collections import defaultdict
from typing import NamedTuple

from . import _reference_csv as csv
from .models import EnckcModel


class PlaceMatch(EnckcModel):
    """한 항목과 그 장소를 뒷받침하는 미디어 한 건."""

    eid: str
    headword: str
    field: str
    url: str
    media_title: str
    description: str
    keywords: tuple[str, ...]


_PROVINCES = {
    "서울": "서울시 서울특별시",
    "부산": "부산시 부산광역시",
    "대구": "대구시 대구광역시",
    "인천": "인천시 인천광역시",
    "광주": "광주시 광주광역시",
    "대전": "대전시 대전광역시",
    "울산": "울산시 울산광역시",
    "세종": "세종시 세종특별자치시",
    "강원": "강원도 강원특별자치도",
    "경기": "경기도",
    "충북": "충청북도",
    "충남": "충청남도",
    "전남": "전라남도",
    "전북": "전라북도 전북특별자치도",
    "경북": "경상북도",
    "경남": "경상남도",
    "제주": "제주도 제주특별자치도",
}
_REGIONS = {s: k for k, names in _PROVINCES.items() for s in (k, *names.split())}
_LOCAL = re.compile(r"[가-힣]{1,5}?[시군구](?=$|[\s,의에와과])")
_FIELDS = {
    "건축",
    "지리",
    "자연지리",
    "인문지리",
    "지명",
    "자연",
    "장소",
    "문화유산",
    "문화재",
    "유적",
    "불교",
    "유교",
    "천주교",
    "개신교",
    "촌락",
    "선사문화",
}
# 범용 분야는 이름까지 시설·유적임을 확인한다.
_HERITAGE = re.compile(r"(?:첨성대|고분군?|유적지?|산성|박물관|기념관|서원|향교|사적지)$")
_NONPLACE = re.compile(r"인물|정치가|문신|장군|승려|화가|시인|학자|제도|언어|사건|전투")
_KINDS = (
    ("산", "산악", "산지", "산봉우리"),
    ("섬", "도서"),
    ("강", "하천", "강·하천"),
    ("계곡",),
    ("폭포",),
    ("호수", "저수지"),
    ("해변", "해수욕장"),
    ("동굴",),
    ("궁궐", "고궁", "정궁", "궁전", "별궁"),
    ("사찰", "절", "불전", "암자"),
    ("성곽", "읍성", "산성", "성문", "문루"),
    ("서원",),
    ("향교",),
    ("성당",),
    ("교회",),
    ("사당",),
    ("정자", "누각"),
    ("정원",),
    ("공원", "국립공원"),
    ("박물관",),
    ("기념관",),
    ("마을", "민속마을"),
    ("다리", "교량"),
    ("유적", "사적", "국보", "보물", "유적지", "고분", "고분군", "천연기념물"),
    ("건축", "건축물", "건물", "가옥", "한옥", "고택", "전각"),
)
_KIND = {word: group[0] for group in _KINDS for word in group}
_NATURE = {"산", "섬", "강", "계곡", "폭포", "호수", "해변", "동굴"}


def _clean(text: str) -> str:
    return " ".join(unicodedata.normalize("NFKC", text).split())


def _key(name: str) -> str:
    # 한자·영문 병기만 제거한다. 동명 장소를 구분하는 한글 정보는 보존한다.
    return re.sub(r"\([^()가-힣0-9]+\)", "", _clean(name)).replace(" ", "").casefold()


def _region(token: str) -> str:
    if token in _REGIONS:
        return _REGIONS[token]
    if len(token) >= 3 and token.endswith(("시", "군")):
        return token[:-1]
    return token


def _address(description: str) -> tuple[str, ...]:
    """뒤에 등장하는 비교 대상·인물의 출신지는 소재지로 쓰지 않는다."""
    address: list[str] = []
    for token in _clean(description).split()[:3]:
        if not address and token in _REGIONS:
            address.append(_region(token))
        elif match := _LOCAL.match(token):
            address.append(_region(match[0]))
        else:
            break
    return tuple(address)


def _aliases(key: str, address: tuple[str, ...]) -> set[str]:
    keys = {key}
    for region in address:
        for prefix in (region, region + "시", region + "군", *_PROVINCES.get(region, "").split()):
            if key.startswith(prefix) and len(key) >= len(prefix) + 2:
                keys.add(key[len(prefix) :])
    return keys


def _eligible(row: csv.ArticleRow) -> bool:
    fields = set(re.split(r"\s*[/|]\s*", row.field))
    if _NONPLACE.search(row.field):
        return False
    return bool(
        fields & _FIELDS
        or (fields & {"역사", "과학기술", "교육"} and _HERITAGE.search(_key(row.headword)))
    )


def _kinds(row: csv.MediaRow) -> set[str]:
    first = re.split(r"[.。]", row.description, maxsplit=1)[0]
    words = set(row.keywords) | set(re.findall(r"[가-힣]+", first))
    if any(_NONPLACE.fullmatch(word) for word in words):
        return set()
    return {_KIND[word] for word in words if word in _KIND}


def _category(hint: str, kinds: set[str]) -> bool:
    if not hint or hint in {"관광지", "명소", "장소", "관광명소"}:
        return True
    if hint in {"자연", "자연명소", "자연경관"}:
        return bool(kinds & _NATURE)
    if hint in {"문화유산", "문화재", "역사", "역사문화", "유적지"}:
        return bool(kinds - _NATURE - {"공원", "마을"})
    return _KIND.get(hint) in kinds


class _Candidate(NamedTuple):
    article: csv.ArticleRow
    media: csv.MediaRow
    address: tuple[str, ...]
    kinds: set[str]


class ReferenceIndex:
    """원본 파일 두 개를 한 번 읽고 장소별로 반복 조회한다."""

    def __init__(self) -> None:
        self._by_name: dict[str, list[_Candidate]] = defaultdict(list)
        self.article_count = 0
        self.media_count = 0

    @classmethod
    def from_csv(cls, articles: csv.CsvSource, media: csv.CsvSource) -> ReferenceIndex:
        """3059498, 3059514 순서로 원본 바이트 또는 파일 경로를 받는다."""
        index = cls()
        by_name: dict[str, list[csv.ArticleRow]] = defaultdict(list)
        for article in csv.articles(articles):
            index.article_count += 1
            if _eligible(article):
                by_name[_key(article.headword)].append(article)

        for row in csv.media(media):
            index.media_count += 1
            if not row.description:
                continue
            address = _address(row.description)
            title = _key(row.title)
            keys = _aliases(title, address)
            # 원제목을 우선한다. 미디어에는 EID가 없어 동명 항목을 구분할 수 없다.
            choices = by_name.get(title) or [a for key in keys for a in by_name.get(key, ())]
            if len(choices) != 1:
                continue
            article = choices[0]
            kinds = _kinds(row)
            if not kinds or ("자연지리" in article.field and not kinds & _NATURE):
                continue
            candidate = _Candidate(article, row, address, kinds)
            for key in keys:
                index._by_name[key].append(candidate)
        return index

    def match(
        self, name: str, *, region: str | None = None, category: str | None = None
    ) -> PlaceMatch | None:
        """장소명과 지역·분류 단서가 지지하는 EID가 하나일 때만 반환한다."""
        name = _clean(name)
        hints = {_region(t) for t in _clean(region or "").split()}
        qualifier = re.search(r"\(([가-힣 ]+)\)$", name)
        if qualifier:
            hints.update(_region(t) for t in qualifier[1].split())
            name = name[: qualifier.start()].strip()
        parts = name.split()
        if not parts:
            return None
        matches: list[_Candidate] = []
        for i in range(min(len(parts), 4)):
            key = _key(" ".join(parts[i:]))
            for candidate in self._by_name.get(key, ()):
                if hints.issubset(candidate.address) and _category(
                    _clean(category or ""), candidate.kinds
                ):
                    matches.append(candidate)
            hints.add(_region(parts[i]))
        if len({m.article.eid for m in matches}) != 1:
            return None
        best = max(
            matches,
            key=lambda m: (
                len(m.address),
                bool(m.media.keywords),
                len(m.media.description),
                m.media,
            ),
        )
        return PlaceMatch(
            eid=best.article.eid,
            headword=best.article.headword,
            field=best.article.field,
            url=f"https://encykorea.aks.ac.kr/Article/{best.article.eid}",
            media_title=best.media.title,
            description=best.media.description,
            keywords=best.media.keywords,
        )
