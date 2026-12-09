"""MCP tool to create contributions through the GitHub Stars REST API."""

from __future__ import annotations

from datetime import datetime

import structlog
from pydantic import BaseModel, Field, HttpUrl, ValidationError, field_validator

from ..application.use_cases.create_contributions import CreateContributions
from ..config.settings import settings
from ..di.container import get_stars_api
from ..models import ContributionType
from ..shared import mcp
from ..utils.normalization import (
    normalize_contribution_type,
    normalize_description,
)
from ..utils.url_check import check_url_head

logger = structlog.get_logger(__name__)


class ContributionInput(BaseModel):
    title: str
    url: HttpUrl
    description: str | None = None
    type: ContributionType = Field(
        description="Contribution type, one of: SPEAKING, BLOGPOST, ARTICLE_PUBLICATION, HACKATHON, OPEN_SOURCE_PROJECT, VIDEO, PODCAST, EVENT_ORGANIZATION, OTHER"
    )
    date: datetime
    private: bool | None = Field(
        default=None,
        description="Optional visibility flag; when omitted, new contributions are public",
    )
    client_id: str | None = Field(
        default=None,
        description=(
            "Optional stable caller-controlled ID (1-255 chars: letters, numbers, "
            "'.', '_', ':', '-'). Items with a client_id are written via the "
            "idempotent REST PUT upsert; items without it go through the batch "
            "POST, which the API stores without a caller client ID and cannot "
            "later update idempotently."
        ),
    )

    @field_validator("type", mode="before")
    @classmethod
    def _normalize_legacy_type(cls, value: object) -> object:
        if isinstance(value, str):
            normalized, was_aliased = normalize_contribution_type(value)
            if was_aliased:
                logger.warning(
                    "contribution_type_aliased", value=value, normalized=normalized
                )
            return normalized
        return value


class CreateContributionsArgs(BaseModel):
    data: list[ContributionInput]


async def create_contributions_impl(data: list[dict]) -> dict:
    """Validate input and create one REST batch."""
    try:
        payload = CreateContributionsArgs(
            data=[ContributionInput(**item) for item in data]
        )
    except ValidationError as exc:
        return {"success": False, "error": exc.errors()}

    items = []
    for item in payload.data:
        if settings.validate_urls:
            ok, reason = await check_url_head(
                str(item.url), timeout_s=settings.url_validation_timeout_s
            )
            if not ok:
                logger.warning(
                    "create_contributions.url_invalid",
                    url=str(item.url),
                    reason=reason,
                )
                return {
                    "success": False,
                    "error": f"Invalid URL ({reason}) for: {item.url}",
                }
        private = item.private
        client_id = item.client_id
        item = {
            "title": item.title,
            "url": str(item.url),
            "description": normalize_description(item.description),
            "type": item.type.value,
            "date": item.date.isoformat(),
        }
        if private is not None:
            item["private"] = private
        if client_id:
            item["client_id"] = client_id
        items.append(item)

    try:
        result = await CreateContributions(get_stars_api())(items)
        if not getattr(result, "ok", True):
            return {"success": False, "error": getattr(result, "error", "API error")}
        response: dict = {"success": True, "ids": (result or {}).get("ids", [])}
        failed = (result or {}).get("failed")
        if failed:
            response["failed"] = failed
        return response
    except Exception as exc:
        return {"success": False, "error": str(exc)}


@mcp.tool()
async def create_contributions(data: list[dict]) -> dict:
    """Create one or more contributions.

    Each item may carry an optional `client_id`: items with one are written
    through the idempotent REST PUT upsert (re-running updates in place), while
    items without one are sent as a single batch POST. The Stars batch POST
    ignores caller-provided client IDs, so records created that way come back
    with `externalId: null` and cannot be updated idempotently later — prefer
    a stable `client_id` per item whenever the batch may be re-run.
    """
    return await create_contributions_impl(data)
