"""한국민족문화대백과사전(Encykorea) OpenAPI Python 클라이언트 라이브러리."""

from __future__ import annotations

from ._credentials import (
    ENCKC_ENV_NAMES,
    api_key_for_gateway,
    env_names_for_gateway,
    first_env_value,
    load_local_env,
    normalize_api_key,
)
from ._ratelimit import AsyncTokenBucket
from ._reference_csv import download_reference_csvs
from .catalog import (
    API_DEFINITIONS,
    ApiDefinition,
    ParamSpec,
    get_api_catalog,
    get_api_catalog_entry,
    get_api_definition,
)
from .client import (
    ArticlesService,
    EnckcClient,
    MediasService,
)
from .debug import (
    DebugRun,
    debug_error,
    jsonable,
    redact_sensitive,
    save_fixture,
)
from .enums import (
    EnckcEndpoint,
    KoglType,
    MediaType,
)
from .exceptions import (
    EnckcAuthError,
    EnckcError,
    EnckcNotFoundError,
    EnckcParseError,
    EnckcRequestError,
    EnckcSchemaDriftError,
    EnckcSchemaDriftWarning,
    EnckcServerError,
)
from .metadata import (
    ResponseMetadata,
    make_response_metadata,
    redact_credentials_in_text,
    redact_url_credentials,
    sanitize_request_params,
)
from .models import (
    ArticleAlias,
    ArticleAttribute,
    ArticleDetail,
    ArticleListItem,
    EnckcModel,
    MediaDetail,
    MediaItem,
    PaginatedResponse,
    RelatedArticle,
)
from .pagination import (
    has_next_page,
    iter_pages,
    next_page_no,
)
from .references import PlaceMatch, ReferenceIndex

__all__ = [
    "PlaceMatch",
    "ReferenceIndex",
    "download_reference_csvs",
    # Clients
    "EnckcClient",
    "AsyncTokenBucket",
    "ArticlesService",
    "MediasService",
    # Models
    "EnckcModel",
    "ArticleListItem",
    "ArticleDetail",
    "ArticleAlias",
    "ArticleAttribute",
    "RelatedArticle",
    "MediaItem",
    "MediaDetail",
    "PaginatedResponse",
    "ResponseMetadata",
    # Enums
    "EnckcEndpoint",
    "MediaType",
    "KoglType",
    # Exceptions
    "EnckcError",
    "EnckcAuthError",
    "EnckcNotFoundError",
    "EnckcRequestError",
    "EnckcServerError",
    "EnckcParseError",
    "EnckcSchemaDriftError",
    "EnckcSchemaDriftWarning",
    # Pagination
    "has_next_page",
    "next_page_no",
    "iter_pages",
    # Credentials & Config
    "ENCKC_ENV_NAMES",
    "normalize_api_key",
    "api_key_for_gateway",
    "env_names_for_gateway",
    "first_env_value",
    "load_local_env",
    # Metadata & Security
    "make_response_metadata",
    "sanitize_request_params",
    "redact_credentials_in_text",
    "redact_url_credentials",
    # Debug & Catalog
    "API_DEFINITIONS",
    "ApiDefinition",
    "ParamSpec",
    "get_api_catalog",
    "get_api_catalog_entry",
    "get_api_definition",
    "DebugRun",
    "debug_error",
    "jsonable",
    "redact_sensitive",
    "save_fixture",
]
