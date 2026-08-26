"""Deterministic hashing and title normalization helpers.

No network access, no external AI -- just local, reproducible functions.
"""
from __future__ import annotations

import hashlib
import unicodedata


def sha256_text(text: str) -> str:
    """Canonical SHA-256 of a text block.

    The text is Unicode-normalized (NFC) and UTF-8 encoded before hashing so
    that logically-identical transcriptions hash identically across platforms.
    """
    normalized = unicodedata.normalize("NFC", text)
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def normalize_title(title: str) -> str:
    """Produce the deterministic sort key `normalized_title`.

    Lowercased, NFC-normalized, with collapsed internal whitespace. This is a
    purely mechanical transform of the submitter's title -- it never fetches or
    invents canonical bibliographic titles.
    """
    normalized = unicodedata.normalize("NFC", title).strip().lower()
    return " ".join(normalized.split())
