from collections.abc import AsyncIterator, Callable, Sequence
from contextlib import AbstractAsyncContextManager, AsyncExitStack, asynccontextmanager

from fastapi import APIRouter, Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from agentforge import __version__
from agentforge.api.auth import require_api_key
from agentforge.api.errors import install_error_handlers
from agentforge.api.middleware import RequestContextMiddleware
from agentforge.api.ratelimit import rate_limited
from agentforge.api.routes import health
from agentforge.config import Settings, get_settings
from agentforge.log import configure_logging, get_logger
from agentforge.state.factory import build_limiter

log = get_logger("agentforge.api")


def create_app(
    title: str = "AgentForge",
    routers: Sequence[APIRouter] = (),
    settings: Settings | None = None,
    protected: bool = True,
    lifespans: Sequence[Callable[[FastAPI], AbstractAsyncContextManager[None]]] = (),
) -> FastAPI:
    """lifespans are extra async context managers (background workers, db pools) started with the app"""
    s = settings or get_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        configure_logging(s)
        log.info("starting %s (provider=%s)", title, s.provider)
        async with AsyncExitStack() as stack:
            for hook in lifespans:
                await stack.enter_async_context(hook(app))
            yield
        log.info("stopping %s", title)

    app = FastAPI(title=title, version=__version__, lifespan=lifespan)
    app.state.limiter = build_limiter(s)

    app.add_middleware(RequestContextMiddleware, max_body_bytes=s.max_request_bytes)
    if s.cors_origin_list:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=s.cors_origin_list,
            allow_methods=["GET", "POST"],
            allow_headers=["x-api-key", "content-type", "x-request-id"],
        )
    install_error_handlers(app)

    app.include_router(health.router)
    guards = [Depends(require_api_key), Depends(rate_limited)] if protected else []
    for router in routers:
        app.include_router(router, dependencies=guards)
    return app
