import time

from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.responses import JSONResponse

from agentforge.log import get_logger, request_id_var
from agentforge.utils.ids import new_id

log = get_logger("agentforge.api")


class RequestContextMiddleware(BaseHTTPMiddleware):
    def __init__(self, app, max_body_bytes: int = 2_000_000):  # type: ignore[no-untyped-def]
        super().__init__(app)
        self.max_body_bytes = max_body_bytes

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        rid = request.headers.get("x-request-id") or new_id("req")
        token = request_id_var.set(rid)
        started = time.perf_counter()
        try:
            length = request.headers.get("content-length")
            if length and length.isdigit() and int(length) > self.max_body_bytes:
                return JSONResponse({"error": "payload too large", "request_id": rid}, status_code=413)
            response = await call_next(request)
        finally:
            elapsed = (time.perf_counter() - started) * 1000
            log.info("%s %s took %.1fms", request.method, request.url.path, elapsed)
            request_id_var.reset(token)
        response.headers["x-request-id"] = rid
        return response
