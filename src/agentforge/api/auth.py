import secrets

from fastapi import Depends, Header, HTTPException, status

from agentforge.config import Settings, get_settings


def require_api_key(
    x_api_key: str | None = Header(default=None),
    settings: Settings = Depends(get_settings),
) -> str | None:
    keys = settings.api_key_list
    if not keys:
        return None  # auth disabled, fine for local dev
    if x_api_key and any(secrets.compare_digest(x_api_key, k) for k in keys):
        return x_api_key
    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="missing or invalid api key",
        headers={"WWW-Authenticate": "ApiKey"},
    )
