from fastapi import FastAPI

from .errors import register_error_handlers
from .routers import catalog, claims

app = FastAPI(
    title="Citation Provenance Vault",
    version="0.1.0",
    description=(
        "克制的核验库：只保存人提交的主张与可追溯证据。"
        "本服务不调用外部 AI，不补全资料，不声称任何夹具数据为真实书目信息。"
    ),
)

register_error_handlers(app)
app.include_router(catalog.router)
app.include_router(claims.router)


@app.get("/healthz", tags=["meta"])
def healthz():
    return {"status": "ok"}
