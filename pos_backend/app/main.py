"""FastAPI application factory."""

import asyncio
import re
import json
import logging

from contextlib import asynccontextmanager
from decimal import Decimal
from typing import Any

import fastapi
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.router import router as api_router
from app.config import settings
from app.services.dispatch_cleanup import run_cleanup_loop


def _configure_app_logging() -> None:
    """Give our own loggers a handler.

    uvicorn configures only its own loggers and leaves the root logger at
    WARNING, so every ``logger.info`` from the background loops (orphan cleanup,
    SRI retry, SRI reconciler) and from the services was silently dropped: the
    loops looked dead in the journal even though they were running. Only our two
    namespaces are touched, so uvicorn's output is not duplicated.
    """
    handler = logging.StreamHandler()
    handler.setFormatter(
        logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s")
    )
    for name in ("app", "pos"):
        logger = logging.getLogger(name)
        logger.setLevel(logging.INFO)
        logger.addHandler(handler)
        logger.propagate = False


_configure_app_logging()

# ═══════════════════════════════════════════════════════════
# Fix: Pydantic v2 serializes Decimal → str like "123.45".
# The POS frontend calls .toFixed() on these values, which
# fails on strings. This middleware intercepts JSON responses
# and converts Decimal strings back to numbers.
#
# Regex matches JSON number-like strings (e.g., "123.45",
# "0.00", "5000.00") but NOT true strings like "DIESEL".
# We match quoted strings that look like numbers and remove
# the quotes around them.
# ═══════════════════════════════════════════════════════════

_DECIMAL_RE = re.compile(r'"-?(?:0|[1-9]\d*)(?:\.\d+)"')


def _fix_decimal_strings(body: bytes) -> bytes:
    """Replace all "123.45" / "-0.0" strings in JSON with unquoted numbers.

    The leading `-?` matters: Pydantic serializes a negative Decimal as a string
    too. Without it, a balance of -0.0 stayed as the string "-0.0", the POS called
    `.toFixed()` on a string and the shift-summary page crashed (2026-12-01).
    """
    text = body.decode("utf-8", errors="replace")
    # Replace quoted number-like strings with bare numbers
    fixed = _DECIMAL_RE.sub(
        lambda m: m.group(0)[1:-1],  # strip surrounding quotes
        text,
    )
    return fixed.encode("utf-8")


class DecimalFixMiddleware:
    """ASGI middleware that converts Pydantic Decimal strings to JSON numbers."""

    def __init__(self, app: Any) -> None:
        self.app = app

    async def __call__(self, scope: dict, receive: Any, send: Any) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        content_type: str = ""
        start_message: dict | None = None

        async def send_wrapper(message: dict) -> None:
            nonlocal content_type, start_message
            if message["type"] == "http.response.start":
                # Buffer the start message — we'll send it after modifying the body
                start_message = message
                for h in message.get("headers", []):
                    if h[0] == b"content-type":
                        content_type = h[1].decode("latin-1", errors="replace")
                        break
            elif message["type"] == "http.response.body":
                body = message.get("body", b"")
                if b"application/json" in content_type.encode():
                    body = _fix_decimal_strings(body)
                # Update Content-Length in the buffered start message
                if start_message is not None:
                    new_headers = []
                    for h in start_message.get("headers", []):
                        if h[0] != b"content-length":
                            new_headers.append(h)
                    new_headers.append((b"content-length", str(len(body)).encode()))
                    start_message = {**start_message, "headers": new_headers}
                    await send(start_message)
                    start_message = None
                await send({"type": "http.response.body", "body": body})
            else:
                await send(message)

        await self.app(scope, receive, send_wrapper)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup / shutdown logic."""
    # ── Background: orphan dispatch cleanup ──────────────────
    # Disabled during testing (pytest sets TESTING=1).
    import os
    cleanup_task = None
    sri_sync_task = None
    sri_retry_task = None
    if not os.environ.get("TESTING"):
        cleanup_task = asyncio.create_task(run_cleanup_loop())
        # SRI/Key49 reconciler — reconciles dispatches stuck in PENDING after
        # a poller timeout. Gated by system_config['sri_sync_enabled'] (default
        # off), so it is inert unless explicitly enabled. Never re-emits.
        from app.services.sri_sync_service import run_sri_sync_loop
        sri_sync_task = asyncio.create_task(run_sri_sync_loop())
        # SRI retry — sends PENDING invoices that never reached Key49
        # (no key49_invoice_id). Gated by system_config['sri_retry_enabled']
        # (default on) and ['key49_enabled']. Regenerates the access key when
        # the retry crosses midnight (Key49 rejects past issue dates).
        from app.services.key49_service import run_sri_retry_loop
        sri_retry_task = asyncio.create_task(run_sri_retry_loop())
    yield
    # ── Shutdown ───────────────────────────────────────────
    for task in (cleanup_task, sri_sync_task, sri_retry_task):
        if task is not None:
            task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                pass


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins.split(","),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.add_middleware(DecimalFixMiddleware)

# ── Debug: log all Pydantic validation errors ──────────────────
_log = logging.getLogger("pos.validation")

@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    errors = [f"{'.'.join(str(l) for l in e['loc'])}: {e['msg']} ({e.get('type','')})" for e in exc.errors()]
    _log.warning(f"422 on {request.method} {request.url.path} — errors={errors}")
    # Sanitize errors: remove ctx (may contain non-serializable objects like ValueError)
    sanitized = []
    for e in exc.errors():
        sanitized.append({k: str(v) if k == 'ctx' else v for k, v in e.items()})
    return JSONResponse(status_code=422, content={"detail": sanitized, "message": "; ".join(errors)})

app.include_router(api_router)


@app.get("/health")
async def health_check():
    return {"status": "ok", "version": settings.app_version}
