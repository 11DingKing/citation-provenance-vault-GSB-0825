"""Shared schema primitives: camelCase base, pagination, error envelope."""
from __future__ import annotations

from typing import Generic, TypeVar

from pydantic import BaseModel, ConfigDict
from pydantic.alias_generators import to_camel

T = TypeVar("T")


class CamelModel(BaseModel):
    """Base model that serializes to camelCase and accepts either casing.

    The API contract uses camelCase field names (e.g. `editionId`,
    `sourceSha256`) while the Python code uses snake_case internally.
    """

    model_config = ConfigDict(
        alias_generator=to_camel,
        populate_by_name=True,
        from_attributes=True,
    )


class PageMeta(CamelModel):
    """Pagination metadata returned alongside every list payload."""

    total: int
    limit: int
    offset: int
    count: int


class Page(CamelModel, Generic[T]):
    """A generic, stably-ordered page of items."""

    items: list[T]
    page: PageMeta


class ErrorBody(CamelModel):
    code: str
    message: str
    details: dict = {}


class ErrorResponse(CamelModel):
    """The unified error envelope: ``{"error": {...}}``."""

    error: ErrorBody
