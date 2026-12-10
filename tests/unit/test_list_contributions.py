"""Tests for the authenticated REST list tool."""

import pytest

from github_stars_contrib_mcp.tools import list_contributions as tool


@pytest.mark.asyncio
async def test_list_contributions_returns_page(monkeypatch):
    class FakePort:
        async def list_contributions(self, page: int):
            return {"data": [{"id": "one"}], "pagination": {"page": page}}

    monkeypatch.setattr(tool, "get_stars_api", FakePort)
    result = await tool.list_contributions_impl(3)
    assert result["success"] is True
    assert result["data"]["pagination"]["page"] == 3


@pytest.mark.asyncio
async def test_list_contributions_all_pages_walks_until_total_pages(monkeypatch):
    pages = {
        1: {
            "data": [{"id": "one"}, {"id": "two"}],
            "pagination": {"page": 1, "limit": 10, "total": 3, "totalPages": 2},
        },
        2: {
            "data": [{"id": "three"}],
            "pagination": {"page": 2, "limit": 10, "total": 3, "totalPages": 2},
        },
    }

    class FakePort:
        async def list_contributions(self, page: int):
            return pages[page]

    monkeypatch.setattr(tool, "get_stars_api", FakePort)
    result = await tool.list_contributions_impl(1, all_pages=True)
    assert result["success"] is True
    assert [c["id"] for c in result["data"]["contributions"]] == [
        "one",
        "two",
        "three",
    ]
    assert result["data"]["pages_fetched"] == 2


@pytest.mark.asyncio
async def test_list_contributions_all_pages_stops_on_empty_page(monkeypatch):
    calls = []

    class FakePort:
        async def list_contributions(self, page: int):
            calls.append(page)
            if page == 1:
                return {"data": [{"id": "one"}], "pagination": {"totalPages": 99}}
            return {"data": [], "pagination": {"totalPages": 99}}

    monkeypatch.setattr(tool, "get_stars_api", FakePort)
    result = await tool.list_contributions_impl(1, all_pages=True)
    assert result["success"] is True
    assert len(result["data"]["contributions"]) == 1
    assert calls == [1, 2]


@pytest.mark.asyncio
async def test_list_contributions_all_pages_propagates_api_failure(monkeypatch):
    class FailingAPIResult:
        ok = False
        error = "unauthorized"

    class FakePort:
        async def list_contributions(self, page: int):
            return FailingAPIResult()

    monkeypatch.setattr(tool, "get_stars_api", FakePort)
    result = await tool.list_contributions_impl(1, all_pages=True)
    assert result["success"] is False
    assert result["error"] == "unauthorized"
