"""Protection for a public server: request limits, upload size and browser security headers."""

import base64
import hashlib
import os
import re
import time
from collections import defaultdict, deque
from pathlib import Path

from starlette.requests import Request
from starlette.responses import JSONResponse

MAX_BODY = 6 * 1024 * 1024
# (path prefix, method, requests, seconds). The first match counts, plus the general limit.
LIMITS = [("/api/documents", "POST", 20, 60), ("/api/messages", "POST", 30, 60), ("/api/sample", "POST", 5, 60),
          ("/api/reports", "POST", 10, 60)]
GENERAL = (240, 60)


class Limiter:
    """Counts recent requests per visitor in memory. Enough for one server; several would need a shared store."""

    def __init__(self) -> None:
        self.hits: dict[tuple[str, str], deque[float]] = defaultdict(deque)

    def allow(self, who: str, what: str, count: int, seconds: int) -> bool:
        now, seen = time.monotonic(), self.hits[(who, what)]
        while seen and seen[0] <= now - seconds:
            seen.popleft()
        if len(seen) >= count:
            return False
        seen.append(now)
        if len(self.hits) > 20_000:  # forget idle visitors so memory cannot grow without end
            for key in [k for k, v in self.hits.items() if not v or v[-1] <= now - 60]:
                del self.hits[key]
        return True


def visitor(request: Request) -> str:
    """The caller's address. Only trust a proxy header that the host is known to set itself."""
    header = os.getenv("CLIENT_IP_HEADER")
    return (header and request.headers.get(header)) or (request.client.host if request.client else "unknown")


def policy(site: Path) -> str:
    """Allow only our own files, plus the exact inline scripts in the built pages."""
    hashes = set()
    for page in site.glob("*.html") if site.is_dir() else []:
        for script in re.findall(r"<script(?![^>]*\ssrc=)[^>]*>(.*?)</script>", page.read_text(), re.S):
            hashes.add("'sha256-" + base64.b64encode(hashlib.sha256(script.encode()).digest()).decode() + "'")
    return "; ".join([
        "default-src 'self'", " ".join(["script-src 'self'", *sorted(hashes)]), "style-src 'self' 'unsafe-inline'",
        "img-src 'self' data: blob:", "object-src 'none'", "base-uri 'none'", "form-action 'self'", "frame-ancestors 'none'",
    ])


def install(app, site: Path) -> None:
    limiter, csp = Limiter(), policy(site)

    @app.middleware("http")
    async def protect(request: Request, call_next):
        path = request.url.path
        if path.startswith("/api/") and path != "/api/health" and os.getenv("RATE_LIMIT", "on") != "off":
            who = visitor(request)
            rule = next((r for r in LIMITS if path.startswith(r[0]) and request.method == r[1]), None)
            if not limiter.allow(who, "all", *GENERAL) or (rule and not limiter.allow(who, rule[0], rule[2], rule[3])):
                return JSONResponse({"detail": "That's a lot of requests. Wait a minute and try again."}, 429,
                                    {"Retry-After": "60"})
        if request.method == "POST":
            size = request.headers.get("content-length", "")
            if not size.isdigit():
                return JSONResponse({"detail": "The request has no size."}, 411)
            if int(size) > MAX_BODY:
                return JSONResponse({"detail": "That file is over 5 MB. Try a smaller one."}, 413)
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Strict-Transport-Security"] = "max-age=31536000"
        if path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
        elif path.startswith("/_next/static/"):
            response.headers["Cache-Control"] = "public, max-age=31536000, immutable"
        if path not in ("/docs", "/redoc"):  # FastAPI's own pages load from a CDN
            response.headers["Content-Security-Policy"] = csp
        return response
