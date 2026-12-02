"""원천 응답 형식 변경(schema drift) 감지.

키 부재와 값 비어 있음을 구분한다. 원천이 키를 보냈는데 값이 빈 것은 정상 None이다.
응답(페이지)의 행이 1개 이상일 때, 모델이 원천 필드로 선언한 필드의 alias가 **모든 행에서**
하나도 없으면 원천이 필드 이름을 바꾸거나 뺀 것으로 보고 `EnckcSchemaDriftError`를 낸다.
일부 행에서만 없는 것은 희소 필드로 정상이다. 처음 보는 새 키만으로는 실패하지 않는다.
"""

from __future__ import annotations

import warnings
from collections.abc import Iterable, Mapping, Sequence
from typing import Any, Literal

from pydantic import BaseModel

from .exceptions import EnckcSchemaDriftError, EnckcSchemaDriftWarning
from .models import ArticleAlias, ArticleAttribute, ArticleListItem, MediaItem, RelatedArticle

SchemaDriftMode = Literal["raise", "warn"]
SCHEMA_DRIFT_MODES: tuple[SchemaDriftMode, ...] = ("raise", "warn")
FieldAliases = Mapping[str, tuple[str, ...]]

MAX_UNKNOWN_KEYS = 10

# 원천이 보내지 않는, 라이브러리가 채우는 필드.
_LIBRARY_FIELDS = frozenset({"raw", "metadata"})


def source_fields(model: type[BaseModel]) -> dict[str, tuple[str, ...]]:
    """모델 필드 → 원천 alias 목록 표를 만든다 (라이브러리가 채우는 필드 제외)."""

    return {
        name: (info.alias or name,)
        for name, info in model.model_fields.items()
        if name not in _LIBRARY_FIELDS
    }


# 2026-08·2026-12 실측 응답에서 Encykorea는 아래 모델의 모든 키를 빈 값("", null, [])으로라도
# 항상 보낸다. 그래서 선택적으로 통째로 빠지는 필드는 없고, 검사 제외 필드도 없다.
ARTICLE_FIELDS = source_fields(ArticleListItem)
MEDIA_FIELDS = source_fields(MediaItem)
RELATED_ARTICLE_FIELDS = source_fields(RelatedArticle)
ARTICLE_ALIAS_FIELDS = source_fields(ArticleAlias)
ARTICLE_ATTRIBUTE_FIELDS = source_fields(ArticleAttribute)


def find_drift(
    rows: Sequence[Mapping[str, Any]], expected: FieldAliases
) -> tuple[tuple[tuple[str, tuple[str, ...]], ...], tuple[str, ...]]:
    """모든 행에서 키가 없는 필드와, 알려진 alias 밖의 키(최대 몇 개)를 돌려준다."""

    if not rows:
        return (), ()
    seen: set[str] = set()
    for row in rows:
        seen.update(str(key) for key in row)
    missing = tuple(
        (field, aliases)
        for field, aliases in expected.items()
        if not any(alias in seen for alias in aliases)
    )
    known = {alias for aliases in expected.values() for alias in aliases}
    unknown = tuple(sorted(seen - known)[:MAX_UNKNOWN_KEYS])
    return missing, unknown


def report_drift(
    rows: Sequence[Mapping[str, Any]],
    expected: FieldAliases,
    *,
    endpoint: str,
    part: str,
    mode: SchemaDriftMode,
) -> None:
    """형식 변경이면 `mode`에 따라 예외를 내거나 경고한다."""

    missing, unknown = find_drift(rows, expected)
    if not missing:
        return
    described = ", ".join(f"{field}({'|'.join(aliases)})" for field, aliases in missing)
    message = (
        f"Encykorea schema drift at {endpoint} [{part}]: "
        f"키가 {len(rows)}개 행 모두에 없음: {described}; "
        f"처음 보는 키: {', '.join(unknown) if unknown else '-'}"
    )
    if mode == "warn":
        warnings.warn(message, EnckcSchemaDriftWarning, stacklevel=4)
        return
    raise EnckcSchemaDriftError(
        message,
        endpoint=endpoint,
        missing_fields=missing,
        unknown_keys=unknown,
        row_count=len(rows),
    )


def _dicts(values: Iterable[Any]) -> list[Mapping[str, Any]]:
    return [value for value in values if isinstance(value, Mapping)]


def _nested(rows: Sequence[Mapping[str, Any]], key: str) -> list[Mapping[str, Any]]:
    out: list[Mapping[str, Any]] = []
    for row in rows:
        value = row.get(key)
        if isinstance(value, Mapping):
            out.append(value)
        elif isinstance(value, list):
            out.extend(_dicts(value))
    return out


def check_articles(
    rows: Sequence[Mapping[str, Any]], *, endpoint: str, mode: SchemaDriftMode
) -> None:
    """항목 행(목록·검색·상세)과 그 안의 중첩 객체를 검사한다."""

    report_drift(rows, ARTICLE_FIELDS, endpoint=endpoint, part="article", mode=mode)
    related = _nested(rows, "relatedArticles")
    medias = _nested(rows, "headMedia") + _nested(rows, "relatedMedias")
    medias += _nested(related, "headMedia")
    report_drift(
        _nested(rows, "articleAliases"),
        ARTICLE_ALIAS_FIELDS,
        endpoint=endpoint,
        part="articleAliases",
        mode=mode,
    )
    report_drift(
        _nested(rows, "articleAttributes"),
        ARTICLE_ATTRIBUTE_FIELDS,
        endpoint=endpoint,
        part="articleAttributes",
        mode=mode,
    )
    report_drift(
        related, RELATED_ARTICLE_FIELDS, endpoint=endpoint, part="relatedArticles", mode=mode
    )
    report_drift(medias, MEDIA_FIELDS, endpoint=endpoint, part="media", mode=mode)


def check_medias(
    rows: Sequence[Mapping[str, Any]], *, endpoint: str, mode: SchemaDriftMode
) -> None:
    """미디어 행(목록·검색·상세)을 검사한다."""

    report_drift(rows, MEDIA_FIELDS, endpoint=endpoint, part="media", mode=mode)


def page_rows(
    raw: Mapping[str, Any], *, endpoint: str, mode: SchemaDriftMode
) -> list[Mapping[str, Any]]:
    """목록 envelope의 `items`를 꺼낸다. 키가 없거나 목록이 아니면 형식 변경이다.

    `items` 키가 사라지면 모델 기본값(빈 목록)으로 조용히 0건이 되므로 여기서 막는다.
    """

    items = raw.get("items")
    if isinstance(items, list):
        return _dicts(items)
    keys = tuple(sorted(str(key) for key in raw)[:MAX_UNKNOWN_KEYS])
    message = (
        f"Encykorea schema drift at {endpoint} [envelope]: "
        f"items가 목록이 아님({type(items).__name__}); 응답 키: {', '.join(keys) or '-'}"
    )
    if mode == "warn":
        warnings.warn(message, EnckcSchemaDriftWarning, stacklevel=3)
        return []
    raise EnckcSchemaDriftError(
        message,
        endpoint=endpoint,
        missing_fields=(("items", ("items",)),),
        unknown_keys=keys,
    )
