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
        item = {
            "title": item.title,
            "url": str(item.url),
            "description": normalize_description(item.description),
            "type": item.type.value,
            "date": item.date.isoformat(),
        }
        if private is not None:
            item["private"] = private
        items.append(item)

    try:
        result = await CreateContributions(get_stars_api())(items)
        return {"success": True, "ids": (result or {}).get("ids", [])}
    except Exception as exc:
        return {"success": False, "error": str(exc)}


@mcp.tool()
async def create_contributions(data: list[dict]) -> dict:
    """Create one or more contributions in one REST POST request."""
    return await create_contributions_impl(data)
