"""Shared API dependencies: pagination params and headers."""
from __future__ import annotations

from dataclasses import dataclass

from fastapi import Header, Query

from app.config import get_settings
from app.errors import ValidationError


@dataclass
class Pagination:
    limit: int
    offset: int


def pagination_params(
    limit: int | None = Query(default=None, ge=1),
    offset: int = Query(default=0, ge=0),
) -> Pagination:
    settings = get_settings()
    effective = settings.default_page_size if limit is None else limit
    if effective > settings.max_page_size:
        raise ValidationError(
            f"limit exceeds the maximum of {settings.max_page_size}.",
            details={"limit": effective, "maxPageSize": settings.max_page_size},
        )
    return Pagination(limit=effective, offset=offset)


def idempotency_key(
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
) -> str:
    """Require a non-empty Idempotency-Key header for review submissions."""
    if not idempotency_key or not idempotency_key.strip():
        raise ValidationError(
            "The Idempotency-Key header is required for review submissions.",
            details={"header": "Idempotency-Key"},
        )
    return idempotency_key.strip()
