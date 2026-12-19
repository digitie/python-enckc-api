"""요청 메타데이터 및 인증값 보안 보호 도우미."""

from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Any
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from pydantic import BaseModel, ConfigDict, Field

SENSITIVE_KEY_NAMES = frozenset(
    {
        "apikey",
        "api_key",
        "servicekey",
        "service_key",
        "authkey",
        "auth_key",
        "xapikey",
        "x-api-key",
        "x_api_key",
    }
)


def sanitize_request_params(params: dict[str, Any] | None) -> dict[str, Any]:
    """로그/메타데이터에 남길 수 있도록 인증 파라미터를 안전하게 마스킹합니다."""

    if not params:
        return {}
    sanitized: dict[str, Any] = {}
    for key, value in params.items():
        key_str = str(key)
        key_normalized = key_str.lower().replace("-", "").replace("_", "")
        if key_normalized in SENSITIVE_KEY_NAMES or key_str.lower() in SENSITIVE_KEY_NAMES:
            sanitized[key_str] = "***REDACTED***"
        else:
            sanitized[key_str] = value
    return sanitized


def redact_credentials_in_text(text: str) -> str:
    """텍스트 내의 인증키 패턴과 URL userinfo를 마스킹합니다."""

    if not text:
        return text
    # URL userinfo (https://user:pass@host) 마스킹
    redacted = re.sub(
        r"([a-zA-Z][a-zA-Z0-9+.-]*://)([^/\s@]+)@",
        r"\1***REDACTED***@",
        text,
    )
    # X-API-Key, x_api_key, service_key, service-key, auth_key, api_key 등 (: 또는 =) 마스킹
    redacted = re.sub(
        r"(?i)\b(x[-_]?api[-_]?key|service[-_]?key|auth[-_]?key|api[-_]?key)(\s*[:=]\s*)([^\s&,;'\"`)\]}]+)",
        r"\1\2***REDACTED***",
        redacted,
    )
    return redacted


def redact_url_credentials(url: str) -> str:
    """URL의 userinfo 및 쿼리 파라미터에서 민감한 인증키를 마스킹합니다."""

    if not url:
        return url
    split = urlsplit(url)
    netloc = split.netloc
    if split.username is not None or split.password is not None:
        host = split.hostname or ""
        if ":" in host and not host.startswith("["):
            host = f"[{host}]"
        port = f":{split.port}" if split.port is not None else ""
        netloc = f"***REDACTED***@{host}{port}"
    new_query = split.query
    if split.query:
        pairs = parse_qsl(split.query, keep_blank_values=True)
        sanitized_pairs = []
        for k, v in pairs:
            norm = k.lower().replace("-", "").replace("_", "")
            if norm in SENSITIVE_KEY_NAMES or k.lower() in SENSITIVE_KEY_NAMES:
                sanitized_pairs.append((k, "***REDACTED***"))
            else:
                sanitized_pairs.append((k, v))
        new_query = urlencode(sanitized_pairs)
    if netloc == split.netloc and new_query == split.query:
        return url
    return urlunsplit((split.scheme, netloc, split.path, new_query, split.fragment))


class ResponseMetadata(BaseModel):
    """불변 응답 메타데이터 모델."""

    model_config = ConfigDict(frozen=True, extra="forbid", populate_by_name=True)

    provider: str = "encykorea"
    endpoint: str | None = None
    request_params: dict[str, Any] = Field(default_factory=dict)
    fetched_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


def make_response_metadata(
    *,
    provider: str = "encykorea",
    endpoint: str | None = None,
    request_params: dict[str, Any] | None = None,
) -> ResponseMetadata:
    """인증 파라미터가 마스킹된 ResponseMetadata 인스턴스를 생성합니다."""

    return ResponseMetadata(
        provider=provider,
        endpoint=endpoint,
        request_params=sanitize_request_params(request_params),
        fetched_at=datetime.now(timezone.utc),
    )
