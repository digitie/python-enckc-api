"""한국학중앙연구원 공공데이터포털 원본 두 종의 다운로드와 검증."""

from __future__ import annotations

import csv
import hashlib
import io
import re
from collections.abc import Iterator
from functools import partial
from pathlib import Path
from typing import NamedTuple

import httpx

from ._http import (
    build_client,
    get_with_retries,
    raise_for_enckc_http_error,
    raise_for_enckc_network_error,
)
from ._ratelimit import AsyncTokenBucket
from .exceptions import EnckcParseError

CsvSource = bytes | str | Path

# 포털의 일회성 첨부파일 버전을 고정한다. 오류 안내 HTML이나 잘린 파일도 거부한다.
_FILES = (
    (
        "3059498",
        "FILE_000000002873585",
        6_309_587,
        "97400f41a6548d3d3f56ce3129b1dce24d0b9e8c7b57d05bf12b02e12af8818f",
    ),
    (
        "3059514",
        "FILE_000000002306718",
        11_679_380,
        "3b741ff4a25b6f7c8177366c4ea14a8ac230a41d91842377c4ee4749f71d344e",
    ),
)
_URL = re.compile(r"https?://encykorea\.aks\.ac\.kr/(?:Contents/Item|Article)/(E[0-9]{7})/?")


class ArticleRow(NamedTuple):
    headword: str
    field: str
    eid: str


class MediaRow(NamedTuple):
    title: str
    description: str
    keywords: tuple[str, ...]


def _error(dataset: str, message: str) -> EnckcParseError:
    return EnckcParseError(
        f"{dataset} CSV: {message}",
        provider="data.go.kr",
        endpoint=dataset,
        failure_kind="parse",
        retryable=False,
    )


async def _receive(
    files: list[bytes], dataset: str, size: int, digest: str, response: httpx.Response
) -> None:
    buffer = io.BytesIO()
    checksum = hashlib.sha256()
    async for chunk in response.aiter_bytes():
        if buffer.tell() + len(chunk) > size:
            raise _error(dataset, "배포본 크기 초과")
        buffer.write(chunk)
        checksum.update(chunk)
    if buffer.tell() != size or checksum.hexdigest() != digest:
        raise _error(dataset, "배포본 크기 또는 SHA-256 불일치")
    files.append(buffer.getvalue())


async def download_reference_csvs(
    *,
    rate_limiter: AsyncTokenBucket | None = None,
) -> tuple[bytes, bytes]:
    """인증 없이 3059498(항목), 3059514(미디어) 순서로 원본 바이트를 받는다."""
    bucket = rate_limiter or AsyncTokenBucket()
    files: list[bytes] = []
    # AKS 클라이언트에 등록한 인증 헤더를 타 공급자에 보내지 않는다.
    async with build_client() as client:
        for dataset, attachment, size, digest in _FILES:
            try:
                await get_with_retries(
                    client,
                    "https://www.data.go.kr/cmm/cmm/fileDownload.do",
                    params={"atchFileId": attachment, "fileDetailSn": "1"},
                    timeout=60,
                    consume=partial(_receive, files, dataset, size, digest),
                    rate_limiter=bucket,
                )
            except httpx.HTTPStatusError as exc:
                raise_for_enckc_http_error(exc, endpoint=dataset, label="data.go.kr")
            except httpx.RequestError:
                raise_for_enckc_network_error(endpoint=dataset, label="data.go.kr")
    return files[0], files[1]


def _rows(
    source: CsvSource, dataset: str, columns: tuple[str, str, str]
) -> Iterator[tuple[int, str, str, str]]:
    limit = 16 * 1024 * 1024
    try:
        with io.BytesIO(source) if isinstance(source, bytes) else Path(source).open("rb") as raw:
            if raw.seek(0, io.SEEK_END) > limit:
                raise _error(dataset, "입력 크기 초과")
            raw.seek(0)
            with io.TextIOWrapper(raw, encoding="utf-8-sig", newline="") as text:
                # 첫 행을 반환하기 전에 파일 끝의 인코딩 오류도 확인한다.
                try:
                    while text.read(65536):
                        pass
                except UnicodeDecodeError:
                    text.seek(0)
                    text.reconfigure(encoding="cp949")
                text.seek(0)
                reader = csv.reader(text, strict=True)
                header = [part.strip() for part in next(reader, [])]
                if any(header.count(key) != 1 for key in columns):
                    raise _error(dataset, "필수 열 누락 또는 중복")
                indices = [header.index(key) for key in columns]
                found = False
                for row in reader:
                    if not row:
                        continue
                    if len(row) != len(header) or not row[indices[0]].strip():
                        raise _error(dataset, f"{reader.line_num}행 형식 오류")
                    found = True
                    name, value, other = (row[i].strip() for i in indices)
                    yield reader.line_num, name, value, other
                if not found:
                    raise _error(dataset, "데이터 없음")
    except (UnicodeError, csv.Error) as exc:
        raise _error(dataset, "인코딩 또는 CSV 구문 오류") from exc


def articles(source: CsvSource) -> Iterator[ArticleRow]:
    seen: set[str] = set()
    for line, name, field, url in _rows(source, "3059498", ("항목명", "분야", "웹사이트 주소")):
        match = _URL.fullmatch(url)
        if not field or not match or match[1] in seen:
            raise _error("3059498", f"{line}행 분야·URL 오류 또는 중복 EID")
        seen.add(match[1])
        yield ArticleRow(name, field, match[1])


def media(source: CsvSource) -> Iterator[MediaRow]:
    for _, title, description, tags in _rows(source, "3059514", ("제목", "설명", "키워드")):
        keywords = tuple(dict.fromkeys(t.strip() for t in tags.split("/") if t.strip()))
        yield MediaRow(title, description, keywords)
