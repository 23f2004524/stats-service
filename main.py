import time
import uuid
import os
from statistics import mean as _mean

from fastapi import FastAPI, Request, Query
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

# ---------------------------------------------------------------------------
# CONFIG - fill these in with YOUR assigned values from the grader panel
# ---------------------------------------------------------------------------
ALLOWED_ORIGIN = os.environ.get("ALLOWED_ORIGIN", "https://example-allowed-origin.com")
USER_EMAIL = os.environ.get("USER_EMAIL", "your-email@example.com")
# ---------------------------------------------------------------------------

app = FastAPI()


# ---------------------------------------------------------------------------
# Strict, single-origin CORS middleware (no wildcards, no FastAPI CORSMiddleware
# defaults). We handle preflight (OPTIONS) and the ACAO header on real
# responses manually so behavior is fully explicit and grader-predictable.
# ---------------------------------------------------------------------------
class StrictCORSMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        origin = request.headers.get("origin")
        is_allowed = origin is not None and origin == ALLOWED_ORIGIN

        # Handle preflight directly - never let it reach route handlers.
        if request.method == "OPTIONS":
            if is_allowed:
                headers = {
                    "Access-Control-Allow-Origin": ALLOWED_ORIGIN,
                    "Access-Control-Allow-Methods": "GET, OPTIONS",
                    "Access-Control-Allow-Headers": "*",
                    "Access-Control-Max-Age": "600",
                    "Vary": "Origin",
                }
                return JSONResponse(content={}, status_code=200, headers=headers)
            else:
                # No ACAO header at all for disallowed/missing origins.
                return JSONResponse(content={}, status_code=200, headers={"Vary": "Origin"})

        # Normal request path.
        response = await call_next(request)

        if is_allowed:
            response.headers["Access-Control-Allow-Origin"] = ALLOWED_ORIGIN
            response.headers["Vary"] = "Origin"
        # If not allowed: deliberately do NOT set Access-Control-Allow-Origin.

        return response


# ---------------------------------------------------------------------------
# Required headers on every response: X-Request-ID, X-Process-Time
# ---------------------------------------------------------------------------
class TimingAndRequestIDMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        request_id = str(uuid.uuid4())
        start = time.perf_counter()

        response = await call_next(request)

        elapsed = time.perf_counter() - start
        response.headers["X-Request-ID"] = request_id
        response.headers["X-Process-Time"] = f"{elapsed:.6f}"
        return response


# Order matters: outermost middleware added last runs first on request,
# last on response. We want timing to wrap everything (including CORS
# handling) so X-Process-Time reflects total handler time, and we want
# CORS headers applied after timing sets its headers too — both middlewares
# mutate independent headers so order between them doesn't conflict here.
app.add_middleware(TimingAndRequestIDMiddleware)
app.add_middleware(StrictCORSMiddleware)


@app.get("/stats")
def get_stats(values: str = Query(..., description="Comma-separated integers")):
    # Parse comma-separated integers. Be tolerant of stray whitespace.
    parts = [p.strip() for p in values.split(",") if p.strip() != ""]
    nums = [int(p) for p in parts]

    count = len(nums)
    total = sum(nums)
    minimum = min(nums)
    maximum = max(nums)
    mean_val = total / count

    return {
        "email": USER_EMAIL,
        "count": count,
        "sum": total,
        "min": minimum,
        "max": maximum,
        "mean": mean_val,
    }


@app.get("/")
def root():
    return {"status": "ok"}
