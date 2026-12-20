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
    if len(token) >= 3 and token.endswith(("시", "군")):
        return token[:-1]
    return token


def _supports(address: tuple[str, ...], hints: list[str]) -> bool:
    province = address[0] if address else ""
    local = address[1:]
    for i, token in enumerate(hints):
        if token in ("광주", "광주시"):
            if not i or _REGIONS.get(hints[i - 1]) != "경기" or "광주시" not in local:
                return False
        elif token in _REGIONS:
            if _REGIONS[token] != province:
                return False
        elif token not in local and not any(token == _region(t) for t in local):
            return False
    return True


def _address(description: str) -> tuple[str, ...]:
    """뒤에 등장하는 비교 대상·인물의 출신지는 소재지로 쓰지 않는다."""
    # 첫 칸은 항상 시도다. 시군구만 알 때는 빈 칸을 유지한다.
    address: list[str] = []
    for token in _clean(description).split()[:3]:
        if not address:
            top = re.sub(r"(?:에|의|에서|,)$", "", token)
            if top in ("광주", "광주시"):
                # 시도를 추정하지 않되 다른 소재지와의 충돌 증거는 보존한다.
                address.extend(("", top))
                continue
            if top in _REGIONS:
                address.append(_REGIONS[top])
                continue
        if match := _LOCAL.match(token):
            if not address:
                address.append("")
            address.append(match[0])
        else:
            break
    return tuple(address)


def _aliases(key: str, address: tuple[str, ...]) -> set[str]:
    keys = {key}
    for level, part in enumerate(address):
        if not part:
            continue
        region = _region(part) if level else part
        for prefix in (
            region,
            region + "시",
            region + "군",
            *(_PROVINCES[region].split() if level == 0 else []),
        ):
            if key.startswith(prefix) and len(key) >= len(prefix) + 2:
                keys.add(key[len(prefix) :])
    return keys


def _eligible(row: csv.ArticleRow) -> bool:
    fields = set(re.split(r"\s*[/|]\s*", row.field))
    if _NONPLACE.search(row.field) or _key(row.headword) in _KIND:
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


def _compatible(article: csv.ArticleRow, kinds: set[str]) -> bool:
    if not kinds:
        return False
    if "자연지리" in article.field:
        return bool(kinds & _NATURE)
    if "건축" in article.field:
        return bool(kinds - _NATURE)
    if "종교" in article.field or "철학" in article.field:
        # 경전·인물도 같은 분야에 속한다. 유물의 국보·보물 표기만으로는 부족하다.
        return bool(kinds - {"유적"}) and _key(article.headword).endswith(
            ("사", "암", "원", "교", "궁", "당", "전", "각", "산", "탑", "문", "교회", "사찰")
        )
    return True


class _Candidate(NamedTuple):
    article: csv.ArticleRow
    media: csv.MediaRow
    address: tuple[str, ...]
    kinds: set[str]


class ReferenceIndex:
    """원본 파일 두 개를 한 번 읽고 장소별로 반복 조회한다."""

    def __init__(self) -> None:
        self._by_name: dict[str, list[_Candidate]] = defaultdict(list)
        self._ambiguous: set[str] = set()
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

        # 이름만 같은 여러 소재지가 한 EID에 귀속되는 경우를 따로 검출한다.
        locations: dict[str, set[tuple[str, ...]]] = defaultdict(set)
        for row in csv.media(media):
            index.media_count += 1
            if not row.description:
                continue
            address = _address(row.description)
            title = _key(row.title)
            keys = _aliases(title, address)
            # '송도해수욕장' 설명이 포항시라면 '포항송도해수욕장'을 먼저 찾는다.
            # 원제목과 소재지를 함께 쓴 뒤에만 행정구역 생략형을 시도한다.
            qualified = {_region(part) + title for part in address if part}
            choices = (
                [a for key in qualified for a in by_name.get(key, ())]
                or by_name.get(title)
                or [a for key in keys for a in by_name.get(key, ())]
            )
            if len(choices) != 1:
                continue
            article = choices[0]
            keys.add(_key(article.headword))
            kinds = _kinds(row)
            if not _compatible(article, kinds):
                continue
            # 산·강은 시도 경계에 걸칠 수 있다.
            if address and "자연지리" not in article.field:
                locations[article.eid].add(address[:2])
            candidate = _Candidate(article, row, address, kinds)
            for key in keys:
                if key and key not in _KIND:
                    index._by_name[key].append(candidate)
        # 상위 행정구역만 적힌 설명은 동일한 시·군·구의 상세 주소와 양립한다.
        conflicts = {
            eid
            for eid, values in locations.items()
            if len({v[0] for v in values}) > 1 or len({v[1] for v in values if len(v) > 1}) > 1
        }
        index._ambiguous = {
            key
            for key, group in index._by_name.items()
            if len({c.article.eid for c in group} | {a.eid for a in by_name.get(key, ())}) > 1
        }
        for key, group in index._by_name.items():
            index._by_name[key] = [c for c in group if c.article.eid not in conflicts]
        return index

    def match(
        self, name: str, *, region: str | None = None, category: str | None = None
    ) -> PlaceMatch | None:
        """장소명과 지역·분류 단서가 지지하는 EID가 하나일 때만 반환한다."""
        name = _clean(name)
        hints = _clean(region or "").split()
        qualifier = re.search(r"\(([가-힣 ]+)\)$", name)
        if qualifier:
            hints.extend(qualifier[1].split())
            name = name[: qualifier.start()].strip()
        parts = name.split()
        if not parts:
            return None
        category = _clean(category or "")
        matches: list[_Candidate] = []
        for i in range(min(len(parts), 4)):
            key = _key(" ".join(parts[i:]))
            if not hints and key in self._ambiguous:
                return None
            for candidate in self._by_name.get(key, ()):
                if _supports(candidate.address, hints) and _category(category, candidate.kinds):
                    matches.append(candidate)
            hints.append(parts[i])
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
