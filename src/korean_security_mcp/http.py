"""Single-process, loopback-only Streamable HTTP transport."""
from collections import deque
from hmac import compare_digest
from math import ceil
import os
from time import monotonic

from starlette.datastructures import Headers
from starlette.responses import PlainTextResponse
import uvicorn


def _limit(name, default):
    try:
        value = int(os.getenv(name, str(default)))
        if value > 0:
            return value
    except ValueError:
        pass
    raise ValueError(f"{name} must be a positive integer")


class RequestBudget:
    """Rolling, process-wide request limits for a single ASGI event loop."""

    def __init__(self, rpm, daily):
        self.windows = [(60, rpm, deque()), (86400, daily, deque())]

    def admit(self, now):
        retry = 0
        for duration, maximum, timestamps in self.windows:
            while timestamps and timestamps[0] <= now - duration:
                timestamps.popleft()
            if len(timestamps) >= maximum:
                retry = max(retry, ceil(timestamps[0] + duration - now))
        if not retry:
            for _, _, timestamps in self.windows:
                timestamps.append(now)
        return retry


def make_app(mcp):
    budget = RequestBudget(_limit("KSEC_HTTP_RPM", 60), _limit("KSEC_HTTP_DAILY", 1000))
    token = os.getenv("KSEC_HTTP_TOKEN")
    if token is not None:
        if not token or not token.isascii() or any(not (33 <= ord(c) <= 126) for c in token):
            raise ValueError("KSEC_HTTP_TOKEN must be nonempty printable ASCII without spaces")
        if token == os.getenv("LAW_OC", "").strip():
            raise ValueError("KSEC_HTTP_TOKEN must be separate from LAW_OC")

    mcp.settings.stateless_http = True
    mcp.settings.json_response = True
    mcp.settings.streamable_http_path = "/mcp"
    app = mcp.streamable_http_app()

    async def guarded(scope, receive, send):
        if scope["type"] != "http":
            return await app(scope, receive, send)
        if scope.get("query_string"):
            response = PlainTextResponse("Query parameters are not accepted.", 400)
        elif token and not compare_digest(
            Headers(scope=scope).get("authorization", "").encode("latin-1"),
            f"Bearer {token}".encode("ascii"),
        ):
            response = PlainTextResponse("Bearer token required.", 401, {"WWW-Authenticate": "Bearer"})
        elif retry := budget.admit(monotonic()):
            response = PlainTextResponse("Request limit reached.", 429, {"Retry-After": str(retry)})
        else:
            return await app(scope, receive, send)
        await response(scope, receive, send)

    return guarded


def run_http(mcp, port):
    if not 1 <= port <= 65535:
        raise ValueError("port must be between 1 and 65535")
    uvicorn.run(
        make_app(mcp),
        host="127.0.0.1",
        port=port,
        proxy_headers=False,
        access_log=False,
        workers=1,
        ws="none",
    )
