"""MCP tool for idempotent REST upsert of a GitHub Stars contribution."""

from __future__ import annotations

from datetime import datetime

import structlog
from pydantic import BaseModel, Field, HttpUrl, ValidationError, field_validator

from ..application.use_cases.upsert_contribution import UpsertContribution
from ..di.container import get_stars_api
from ..models import ContributionType
from ..shared import mcp
from ..utils.normalization import (
    normalize_contribution_type,
    normalize_description,
)

logger = structlog.get_logger(__name__)


class UpsertContributionInput(BaseModel):
    title: str
    url: HttpUrl
    description: str | None = None
    type: ContributionType
    date: datetime
    private: bool | None = Field(
        default=None,
        description="Optional visibility flag; when omitted on PUT, the contribution keeps its current visibility",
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


async def upsert_contribution_impl(client_id: str, data: dict) -> dict:
    """Validate a complete payload and execute REST PUT /{clientId}."""
    logger.info("Upserting contribution", client_id=client_id, data=data)
    try:
        payload = UpsertContributionInput(**data)
    except ValidationError as exc:
        return {"success": False, "error": exc.errors()}

    upsert_data = payload.model_dump()
    upsert_data["date"] = payload.date.isoformat()
    upsert_data["url"] = str(payload.url)
    upsert_data["type"] = payload.type.value
    upsert_data["description"] = normalize_description(payload.description)
    if payload.private is None:
        # Omit `private` so a PUT update keeps the contribution's current visibility.
        upsert_data.pop("private", None)

    try:
        result = await UpsertContribution(get_stars_api())(client_id, upsert_data)
        return {"success": True, "data": result.get("upsertContribution")}
    except Exception as exc:
        return {"success": False, "error": str(exc)}


@mcp.tool()
async def upsert_contribution(client_id: str, data: dict) -> dict:
    """Create or replace one contribution idempotently using a stable client ID.

    `data` must contain the complete contribution: title, url, type, date, and
    the optional description and `private` visibility flag. This is not the
    retired partial GraphQL update.

    `client_id` is caller-controlled. Do not pass a legacy server-generated
    contribution ID unless it was originally chosen by your client as the
    REST client ID.
    """
    return await upsert_contribution_impl(client_id, data)
