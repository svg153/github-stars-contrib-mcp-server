"""MCP tool to create a single contribution via GitHub Stars REST API."""

from __future__ import annotations

from datetime import datetime

import structlog
from pydantic import BaseModel, Field, HttpUrl, ValidationError, field_validator

from ..application.use_cases.create_contribution import CreateContribution
from ..di.container import get_stars_api
from ..models import ContributionType
from ..shared import mcp
from ..utils.normalization import normalize_contribution_type, normalize_description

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


async def create_contribution_impl(data: dict) -> dict:
    """Validate one contribution and create it via the REST-backed use case."""
    logger.info("Creating contribution", data=data)
    try:
        payload = ContributionInput(**data)
    except ValidationError as exc:
        return {"success": False, "error": exc.errors()}

    try:
        use_case = CreateContribution(get_stars_api())
        kwargs = {
            "type": payload.type.value,
            "date": payload.date.isoformat(),
            "title": payload.title,
            "url": str(payload.url),
            "description": normalize_description(payload.description),
        }
        if payload.private is not None:
            kwargs["private"] = payload.private
        result = await use_case(**kwargs)
        if not getattr(result, "ok", True):
            return {"success": False, "error": getattr(result, "error", "API error")}
        return {"success": True, "contribution": result.get("createContribution")}
    except Exception as exc:
        return {"success": False, "error": str(exc)}


@mcp.tool()
async def create_contribution(data: dict) -> dict:
    """Create a single contribution in the GitHub Stars profile."""
    return await create_contribution_impl(data)
