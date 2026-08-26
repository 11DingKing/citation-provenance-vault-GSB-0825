from fastapi import FastAPI

from app.api import claims, editions, reviews, source_blocks, works
from app.errors import register_error_handlers

app = FastAPI(
    title="Citation Provenance Vault",
    version="0.1.0",
    description=(
        "A restrained verification vault. It only stores human-submitted claims and "
        "traceable evidence. It never calls external AI and never fabricates sources."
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
