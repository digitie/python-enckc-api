"""`enckc` 예외 계층."""

from __future__ import annotations

from typing import Literal

FailureKind = Literal[
    "not_found",
    "auth",
    "server",
    "rate_limit",
    "request",
    "network",
    "parse",
]


class EnckcError(Exception):
    """모든 `enckc` 예외의 기본 클래스."""

    def __init__(
        self,
        message: str = "",
        *,
        provider: str = "encykorea",
        endpoint: str | None = None,
        status_code: int | None = None,
        failure_kind: FailureKind | None = None,
        retryable: bool | None = None,
    ) -> None:
        super().__init__(message)
        self.provider = provider
        self.endpoint = endpoint
        self.status_code = status_code
        self.failure_kind = failure_kind
        self.retryable = retryable

    @property
    def metadata(self) -> dict[str, object]:
        """비어 있지 않은 구조화 오류 metadata를 반환합니다."""

        values: dict[str, object | None] = {
            "provider": self.provider,
            "endpoint": self.endpoint,
            "status_code": self.status_code,
            "failure_kind": self.failure_kind,
            "retryable": self.retryable,
        }
        return {key: value for key, value in values.items() if value is not None}


class EnckcAuthError(EnckcError):
    """인증키가 잘못되었거나 만료되었거나 권한이 없을 때 발생합니다 (HTTP 401/403)."""


class EnckcNotFoundError(EnckcError):
    """요청한 리소스를 찾을 수 없을 때 발생합니다 (HTTP 404)."""


class EnckcRequestError(EnckcError):
    """요청이 잘못되었거나 API가 요청을 거부했을 때 발생합니다."""


class EnckcServerError(EnckcError):
    """API가 일시적인 서버 측 실패를 반환했을 때 발생합니다 (HTTP 5xx)."""


class EnckcParseError(EnckcError):
    """API 응답을 기대한 구조로 파싱할 수 없을 때 발생합니다."""


class EnckcSchemaDriftError(EnckcParseError):
    """원천 응답 형식이 바뀐 것으로 보일 때 발생합니다.

    페이지(응답)의 행이 1개 이상인데, 모델이 "원천이 보내는 필드"로 선언한 필드의
    키가 **모든 행에서** 없으면 형식 변경으로 판정합니다. 값은 담지 않고 키 이름만 담습니다.
    """

    def __init__(
        self,
        message: str = "",
        *,
        endpoint: str | None = None,
        missing_fields: tuple[tuple[str, tuple[str, ...]], ...] = (),
        unknown_keys: tuple[str, ...] = (),
        row_count: int = 0,
    ) -> None:
        super().__init__(
            message,
            endpoint=endpoint,
            failure_kind="parse",
            retryable=False,
        )
        self.missing_fields = missing_fields
        self.unknown_keys = unknown_keys
        self.row_count = row_count


class EnckcSchemaDriftWarning(UserWarning):
    """`schema_drift="warn"`일 때 형식 변경을 예외 대신 경고로 알립니다."""
