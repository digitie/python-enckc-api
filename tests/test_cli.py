"""CLI 명령행 도구 테스트."""

from __future__ import annotations

import json
from unittest.mock import AsyncMock, MagicMock, patch

from enckc.cli import main
from enckc.models import ArticleDetail, ArticleListItem, PaginatedResponse


@patch("enckc.cli.EnckcClient")
def test_cli_articles_list(mock_client_cls, capsys):
    mock_client = MagicMock()
    mock_client.aclose = AsyncMock()
    mock_client.articles.list = AsyncMock()
    mock_client.articles.get = AsyncMock()
    mock_client_cls.return_value = mock_client
    mock_client.articles.list.return_value = PaginatedResponse[ArticleListItem](
        currentCount=1,
        totalCount=1,
        pageNo=1,
        pageSize=20,
        totalPage=1,
        items=[ArticleListItem(eid="E0000002", headword="ㄱ")],
    )

    exit_code = main(["--api-key", "test-key", "articles", "-p", "1", "-s", "20"])
    assert exit_code == 0
    captured = capsys.readouterr()
    data = json.loads(captured.out)
    assert data["totalCount"] == 1
    assert data["items"][0]["eid"] == "E0000002"


@patch("enckc.cli.EnckcClient")
def test_cli_article_get(mock_client_cls, capsys):
    mock_client = MagicMock()
    mock_client.aclose = AsyncMock()
    mock_client.articles.list = AsyncMock()
    mock_client.articles.get = AsyncMock()
    mock_client_cls.return_value = mock_client
    mock_client.articles.get.return_value = ArticleDetail(
        eid="E0029849",
        headword="세조",
        summary="세조 요약",
    )

    exit_code = main(["--api-key", "test-key", "article", "E0029849"])
    assert exit_code == 0
    captured = capsys.readouterr()
    data = json.loads(captured.out)
    assert data["eid"] == "E0029849"
    assert data["headword"] == "세조"


def test_cli_missing_api_key_returns_clean_error_on_stderr(monkeypatch, capsys):
    monkeypatch.setattr(
        "enckc.cli.EnckcClient.from_env",
        MagicMock(side_effect=ValueError("Missing ENCKC_API_KEY")),
    )
    exit_code = main(["articles"])
    assert exit_code == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    err_data = json.loads(captured.err)
    assert "Missing ENCKC_API_KEY" in err_data["error"]


@patch("enckc.cli.EnckcClient")
def test_cli_not_found_and_remaining_subcommands(mock_client_cls, capsys):
    mock_client = MagicMock()
    mock_client.aclose = AsyncMock()
    mock_client.articles.get = AsyncMock(return_value=None)
    mock_client.articles.search = AsyncMock(
        return_value=PaginatedResponse[ArticleListItem](
            currentCount=0, totalCount=0, pageNo=1, pageSize=20, totalPage=0, items=[]
        )
    )
    mock_client.medias.list = AsyncMock(
        return_value=PaginatedResponse[ArticleListItem](
            currentCount=0, totalCount=0, pageNo=1, pageSize=20, totalPage=0, items=[]
        )
    )
    mock_client.medias.search = AsyncMock(
        return_value=PaginatedResponse[ArticleListItem](
            currentCount=0, totalCount=0, pageNo=1, pageSize=20, totalPage=0, items=[]
        )
    )
    mock_client.medias.get = AsyncMock(return_value=None)
    mock_client_cls.return_value = mock_client

    assert main(["--api-key", "k", "article", "E99999999"]) == 1
    captured = capsys.readouterr()
    assert "Article not found" in captured.err

    assert main(["--api-key", "k", "media", "M999"]) == 1
    captured = capsys.readouterr()
    assert "Media not found" in captured.err

    assert main(["--api-key", "k", "search-articles", "-q", "세종"]) == 0
    assert main(["--api-key", "k", "medias"]) == 0
    assert main(["--api-key", "k", "search-medias", "-q", "훈민정음"]) == 0
