from fastapi import APIRouter, Depends

from agentforge import __version__
from agentforge.api.schemas import Health
from agentforge.config import Settings, get_settings

router = APIRouter(tags=["health"])


@router.get("/healthz", response_model=Health)
def healthz() -> Health:
    return Health(status="ok", version=__version__)


@router.get("/readyz", response_model=Health)
def readyz(settings: Settings = Depends(get_settings)) -> Health:
    ready = settings.provider != "openai" or settings.openai_api_key is not None
    return Health(status="ready" if ready else "not_ready", provider=settings.provider, version=__version__)
