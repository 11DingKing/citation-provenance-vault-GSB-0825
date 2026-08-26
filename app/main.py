"""FastAPI application entrypoint.

Wires routers, the unified error format, and OpenAPI metadata. This service
is deliberately restrained: it stores human-submitted claims and traceable
evidence, and never fetches the network or synthesizes bibliographic data.
"""
from __future__ import annotations

from fastapi import FastAPI

from app.api import claims, editions, reviews, source_blocks, works
from app.errors import register_error_handlers

app = FastAPI(
    title="Citation Provenance Vault",
    version="1.0.0",
    description=(
        "A restrained verification vault. It stores human-submitted claims and "
        "traceable evidence exactly as given; it does not call external AI, "
        "scrape the web, or fabricate bibliographic metadata. A claim's current "
        "status is decided by its highest review sequence, and evidence whose "
        "source hash has drifted is marked STALE and excluded from support."
    ),
)

register_error_handlers(app)

app.include_router(works.router)
app.include_router(editions.router)
app.include_router(source_blocks.router)
app.include_router(claims.router)
app.include_router(reviews.router)


@app.get("/health", tags=["meta"])
def health() -> dict[str, str]:
    return {"status": "ok"}
