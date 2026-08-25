from fastapi import Query

from app.config import get_settings

settings = get_settings()


def pagination_params(
    limit: int = Query(default=settings.page_size_default, ge=1, le=settings.page_size_max),
    offset: int = Query(default=0, ge=0),
) -> tuple[int, int]:
    return limit, offset
