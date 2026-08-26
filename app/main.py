from fastapi import FastAPI

from app.errors import register_error_handlers
from app.routers import claims, editions, works

app = FastAPI(
    title="Citation Provenance Vault",
    version="0.1.0",
    description=(
        "只保存人提交的主张与可追溯证据的核验库。"
        "系统不补资料、不调用外部 AI、不假装知道答案；"
        "所有结论均来自带 Idempotency-Key 的人工审核记录。"
    ),
)

register_error_handlers(app)
app.include_router(works.router)
app.include_router(editions.router)
app.include_router(claims.router)


@app.get("/health", tags=["meta"])
def health() -> dict:
    return {"status": "ok"}
