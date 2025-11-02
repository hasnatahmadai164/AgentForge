from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from agentforge.errors import ConfigError, GuardrailViolation, RateLimitExceeded, ToolExecutionError
from agentforge.log import get_logger, request_id_var

log = get_logger("agentforge.api")


def _body(error: str, detail: object = None) -> dict[str, object]:
    return {"error": error, "detail": detail, "request_id": request_id_var.get()}


def install_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(GuardrailViolation)
    async def guardrail(_: Request, exc: GuardrailViolation) -> JSONResponse:
        return JSONResponse(_body("guardrail_violation", exc.reasons), status_code=422)

    @app.exception_handler(RateLimitExceeded)
    async def limited(_: Request, exc: RateLimitExceeded) -> JSONResponse:
        headers = {"Retry-After": str(max(1, int(exc.retry_after)))}
        return JSONResponse(_body("rate_limited"), status_code=429, headers=headers)

    @app.exception_handler(ConfigError)
    async def config(_: Request, exc: ConfigError) -> JSONResponse:
        log.error("config error: %s", exc)
        return JSONResponse(_body("service_not_configured"), status_code=503)

    @app.exception_handler(ToolExecutionError)
    async def tool(_: Request, exc: ToolExecutionError) -> JSONResponse:
        return JSONResponse(_body("tool_error", str(exc)), status_code=400)

    @app.exception_handler(Exception)
    async def unhandled(_: Request, exc: Exception) -> JSONResponse:
        # never leak internals to the client, the log has the traceback
        log.exception("unhandled error")
        return JSONResponse(_body("internal_error"), status_code=500)
