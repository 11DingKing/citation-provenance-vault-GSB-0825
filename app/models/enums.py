"""Enumerations shared across models and schemas."""
from __future__ import annotations

import enum


class ReviewVerdict(str, enum.Enum):
    """The only permissible review conclusions."""

    SUPPORTED = "SUPPORTED"
    CONTRADICTED = "CONTRADICTED"
    INSUFFICIENT = "INSUFFICIENT"


class EvidenceStatus(str, enum.Enum):
    """Lifecycle of an evidence link relative to its source block hash.

    ACTIVE   -- the pinned sourceSha256 still matches the source block.
    STALE    -- the source block hash changed; excluded from support counts.
    """

    ACTIVE = "ACTIVE"
    STALE = "STALE"


class ClaimStatus(str, enum.Enum):
    """Derived current status of a claim from its latest review decision."""

    PENDING = "PENDING"
    SUPPORTED = "SUPPORTED"
    CONTRADICTED = "CONTRADICTED"
    INSUFFICIENT = "INSUFFICIENT"
