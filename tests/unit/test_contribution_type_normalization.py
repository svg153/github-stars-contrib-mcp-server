"""Tests for the new Contributions API types, aliases, and private flag."""

import pytest

from github_stars_contrib_mcp.tools import (
    create_contribution as create_tool,
)
from github_stars_contrib_mcp.tools import (
    update_contributions as update_tool,
)
from github_stars_contrib_mcp.utils.normalization import (
    normalize_contribution_type,
)


class TestNormalizeContributionType:
    @pytest.mark.parametrize(
        ("value", "expected", "aliased"),
        [
            ("VIDEO_PODCAST", "VIDEO", True),
            ("video_podcast", "VIDEO", True),
            ("FORUM", "OTHER", True),
            ("VIDEO", "VIDEO", False),
            ("PODCAST", "PODCAST", False),
            ("BLOGPOST", "BLOGPOST", False),
            ("SPEAKING", "SPEAKING", False),
        ],
    )
    def test_maps_retired_types(self, value, expected, aliased):
        assert normalize_contribution_type(value) == (expected, aliased)

    def test_none_returns_empty(self):
        assert normalize_contribution_type(None) == ("", False)


@pytest.mark.asyncio
class TestCreateContributionAliases:
    async def test_legacy_video_podcast_is_normalized(self, monkeypatch):
        calls = {}

        class FakePort:
            async def create_contribution(self, **kwargs):
                calls.update(kwargs)
                return {"createContribution": {"id": "1"}}

        monkeypatch.setattr(create_tool, "get_stars_api", FakePort)
        result = await create_tool.create_contribution_impl(
            {
                "title": "Talk",
                "url": "https://example.com/talk",
                "type": "VIDEO_PODCAST",
                "date": "2026-03-01T00:00:00Z",
            }
        )
        assert result["success"] is True
        assert calls["type"] == "VIDEO"

    async def test_legacy_forum_is_normalized_to_other(self, monkeypatch):
        calls = {}

        class FakePort:
            async def create_contribution(self, **kwargs):
                calls.update(kwargs)
                return {"createContribution": {"id": "1"}}

        monkeypatch.setattr(create_tool, "get_stars_api", FakePort)
        result = await create_tool.create_contribution_impl(
            {
                "title": "Thread",
                "url": "https://example.com/thread",
                "type": "FORUM",
                "date": "2026-03-01T00:00:00Z",
            }
        )
        assert result["success"] is True
        assert calls["type"] == "OTHER"

    async def test_private_is_forwarded_when_provided(self, monkeypatch):
        calls = {}

        class FakePort:
            async def create_contribution(self, **kwargs):
                calls.update(kwargs)
                return {"createContribution": {"id": "1"}}

        monkeypatch.setattr(create_tool, "get_stars_api", FakePort)
        result = await create_tool.create_contribution_impl(
            {
                "title": "Draft post",
                "url": "https://example.com/draft",
                "type": "BLOGPOST",
                "date": "2026-03-01T00:00:00Z",
                "private": True,
            }
        )
        assert result["success"] is True
        assert calls["private"] is True

    async def test_private_is_omitted_by_default(self, monkeypatch):
        calls = {}

        class FakePort:
            async def create_contribution(self, **kwargs):
                calls.update(kwargs)
                return {"createContribution": {"id": "1"}}

        monkeypatch.setattr(create_tool, "get_stars_api", FakePort)
        result = await create_tool.create_contribution_impl(
            {
                "title": "Public post",
                "url": "https://example.com/public",
                "type": "BLOGPOST",
                "date": "2026-03-01T00:00:00Z",
            }
        )
        assert result["success"] is True
        # `private=None` reaches the port; the REST client omits the key from the body.
        assert calls.get("private") is None


FULL_UPSERT = {
    "title": "Updated",
    "url": "https://example.com/post",
    "description": "Description",
    "type": "BLOGPOST",
    "date": "2026-08-25T00:00:00Z",
}


@pytest.mark.asyncio
class TestUpsertPrivateAndAliases:
    async def test_upsert_keeps_visibility_when_private_omitted(self, monkeypatch):
        calls = {}

        class FakePort:
            async def upsert_contribution(self, client_id, data):
                calls.update(data)
                return {"upsertContribution": {"id": "server-id"}}

        monkeypatch.setattr(update_tool, "get_stars_api", FakePort)
        result = await update_tool.upsert_contribution_impl("stable-id", FULL_UPSERT)
        assert result["success"] is True
        assert "private" not in calls

    async def test_upsert_forwards_private_when_provided(self, monkeypatch):
        calls = {}

        class FakePort:
            async def upsert_contribution(self, client_id, data):
                calls.update(data)
                return {"upsertContribution": {"id": "server-id"}}

        monkeypatch.setattr(update_tool, "get_stars_api", FakePort)
        result = await update_tool.upsert_contribution_impl(
            "stable-id", {**FULL_UPSERT, "private": False}
        )
        assert result["success"] is True
        assert calls["private"] is False

    async def test_upsert_normalizes_legacy_type(self, monkeypatch):
        calls = {}

        class FakePort:
            async def upsert_contribution(self, client_id, data):
                calls.update(data)
                return {"upsertContribution": {"id": "server-id"}}

        monkeypatch.setattr(update_tool, "get_stars_api", FakePort)
        result = await update_tool.upsert_contribution_impl(
            "stable-id", {**FULL_UPSERT, "type": "VIDEO_PODCAST"}
        )
        assert result["success"] is True
        assert calls["type"] == "VIDEO"
