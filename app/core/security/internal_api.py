import hmac
from typing import Annotated

from fastapi import Header, HTTPException

from app.core.config.settings import get_settings

InternalApiKey = Annotated[str | None, Header(alias="X-Internal-API-Key")]


async def require_internal_api_key(api_key: InternalApiKey = None) -> None:
    """Protect control-plane routes in every environment, including local use."""
    settings = get_settings()
    if len(settings.internal_api_key) < 32:
        raise HTTPException(
            status_code=503,
            detail="Internal API authentication is not configured",
        )
    if not api_key or not hmac.compare_digest(api_key, settings.internal_api_key):
        raise HTTPException(status_code=401, detail="Internal API key required")
