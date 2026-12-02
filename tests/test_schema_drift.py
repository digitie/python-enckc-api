"""원천 응답 형식 변경(schema drift) 감지 시험."""

from __future__ import annotations

import copy
import json
from pathlib import Path
from typing import Any

import httpx
import pytest

from enckc import (
    EnckcClient,
    EnckcParseError,
    EnckcSchemaDriftError,
    EnckcSchemaDriftWarning,
)
from enckc._drift import ARTICLE_FIELDS, MEDIA_FIELDS, find_drift

SAMPLES: dict[str, Any] = json.loads(
    (Path(__file__).parent / "data" / "encykorea_responses_2026-12.json").read_text(
        encoding="utf-8"
    )
)["responses"]


def _client(body: dict[str, Any], **kwargs: Any) -> EnckcClient:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=body)

    session = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    return EnckcClient("test-key", session=session, max_rps=1000, **kwargs)


def _sample(name: str) -> dict[str, Any]:
    return copy.deepcopy(SAMPLES[name])


def test_live_sample_keys_match_model_aliases() -> None:
    """실측 표본의 키 집합이 파서 alias와 어긋나지 않는다(현재 진행형 drift 없음)."""

    for name in ("articles_list", "articles_search"):
        missing, _ = find_drift(SAMPLES[name]["items"], ARTICLE_FIELDS)
        assert missing == (), name
    for name in ("medias_list", "medias_search"):
        missing, _ = find_drift(SAMPLES[name]["items"], MEDIA_FIELDS)
        assert missing == (), name
    assert find_drift([SAMPLES["article_detail"]], ARTICLE_FIELDS) == ((), ())
    assert find_drift([SAMPLES["media_detail"]], MEDIA_FIELDS) == ((), ())


async def test_live_samples_parse_without_drift() -> None:
    async with _client(_sample("articles_list")) as client:
        page = await client.articles.list(page=1, page_size=10)
    assert page.items
    async with _client(_sample("medias_search")) as client:
        medias = await client.medias.search("경복궁")
    assert medias.items
    async with _client(_sample("article_detail")) as client:
        article = await client.articles.get("E0029854")
    assert article is not None and article.related_articles


async def test_renamed_field_on_every_row_raises_drift() -> None:
    body = _sample("articles_list")
    for item in body["items"]:
        item["eraName"] = item.pop("era")
    async with _client(body) as client:
        with pytest.raises(EnckcSchemaDriftError) as excinfo:
            await client.articles.list()
    err = excinfo.value
    assert isinstance(err, EnckcParseError)
    assert err.endpoint == "/articles"
    assert err.missing_fields == (("era", ("era",)),)
    assert err.unknown_keys == ("eraName",)
    assert err.failure_kind == "parse"
    # 값은 메시지에 싣지 않는다.
    assert body["items"][0]["eraName"] not in str(err)


async def test_field_missing_on_some_rows_is_sparse_not_drift() -> None:
    body = _sample("medias_list")
    del body["items"][0]["caption"]
    async with _client(body) as client:
        page = await client.medias.list()
    assert page.items[0].caption is None


async def test_empty_value_is_not_drift() -> None:
    body = _sample("medias_list")
    for item in body["items"]:
        item["caption"] = ""
        item["description"] = None
    async with _client(body) as client:
        page = await client.medias.list()
    assert all(item.description is None for item in page.items)


async def test_nested_related_article_drift_is_detected() -> None:
    body = _sample("article_detail")
    for related in body["relatedArticles"]:
        related.pop("targetUrl")
    async with _client(body) as client:
        with pytest.raises(EnckcSchemaDriftError) as excinfo:
            await client.articles.get("E0029854")
    assert excinfo.value.missing_fields == (("target_url", ("targetUrl",)),)
    assert "relatedArticles" in str(excinfo.value)


async def test_detail_field_removed_raises_drift() -> None:
    body = _sample("media_detail")
    del body["copyrightDisplay"]
    async with _client(body) as client:
        with pytest.raises(EnckcSchemaDriftError):
            await client.medias.get(body["mid"])


async def test_missing_items_envelope_is_drift_not_empty_page() -> None:
    body = _sample("articles_list")
    body["list"] = body.pop("items")
    async with _client(body) as client:
        with pytest.raises(EnckcSchemaDriftError) as excinfo:
            await client.articles.list()
    assert excinfo.value.missing_fields == (("items", ("items",)),)


async def test_empty_page_is_not_drift() -> None:
    body = {**_sample("articles_search"), "currentCount": 0, "totalCount": 0, "items": []}
    async with _client(body) as client:
        page = await client.articles.search("zzqxqzzqq")
    assert page.items == []


async def test_warn_mode_warns_and_parses() -> None:
    body = _sample("medias_list")
    for item in body["items"]:
        del item["koglType"]
    async with _client(body, schema_drift="warn") as client:
        with pytest.warns(EnckcSchemaDriftWarning, match="koglType"):
            page = await client.medias.list()
    assert all(item.kogl_type is None for item in page.items)


def test_invalid_schema_drift_mode_rejected() -> None:
    with pytest.raises(ValueError):
        EnckcClient("test-key", schema_drift="ignore")  # type: ignore[arg-type]


async def test_debug_fetch_reports_drift_as_error() -> None:
    body = _sample("medias_list")
    for item in body["items"]:
        del item["url"]
    async with _client(body) as client:
        run = await client.debug_fetch("medias_list", {"p": 1, "ps": 10})
    assert run.error is not None
    assert run.error["type"] == "EnckcSchemaDriftError"
