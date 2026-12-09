"""MCP tool to list authenticated GitHub Stars contributions via REST."""

from __future__ import annotations

from ..di.container import get_stars_api
from ..shared import mcp

_MAX_PAGES = 200


async def list_contributions_impl(page: int = 1, all_pages: bool = False) -> dict:
    """Implementation used by the MCP wrapper and local/integration tests."""
    if page < 1:
        return {"success": False, "error": "page must be >= 1"}
    api = get_stars_api()
    if not all_pages:
        try:
            result = await api.list_contributions(page)
            return {"success": True, "data": result}
        except Exception as exc:
            return {"success": False, "error": str(exc)}

    contributions: list[dict] = []
    pagination: dict | None = None
    current = 1
    try:
        while current <= _MAX_PAGES:
            result = await api.list_contributions(current)
            if not getattr(result, "ok", True):
                return {
                    "success": False,
                    "error": getattr(result, "error", "API error"),
                }
            payload = getattr(result, "data", None)
            if payload is None and isinstance(result, dict):
                payload = result
            if not isinstance(payload, dict):
                return {"success": False, "error": "unexpected API response"}
            items = payload.get("data", [])
            if isinstance(items, list):
                contributions.extend(items)
            if isinstance(payload.get("pagination"), dict):
                pagination = payload["pagination"]
            total_pages = pagination.get("totalPages") if pagination else None
            if not items:
                break
            try:
                if total_pages is not None and current >= int(total_pages):
                    break
            except (TypeError, ValueError):
                break
            current += 1
        return {
            "success": True,
            "data": {
                "contributions": contributions,
                "pages_fetched": current,
                "pagination": pagination,
            },
        }
    except Exception as exc:
        return {"success": False, "error": str(exc)}


@mcp.tool()
async def list_contributions(page: int = 1, all_pages: bool = False) -> dict:
    """List the authenticated Star's contributions from the current REST API.

    The REST list endpoint returns 10 contributions per page. Pass
    `all_pages=true` to walk every page and receive the full contribution
    list (useful as a duplicate-check baseline); otherwise only the requested
    page is returned.
    """
    return await list_contributions_impl(page, all_pages=all_pages)
