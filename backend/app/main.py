import logging
import uuid
from contextlib import asynccontextmanager
from threading import Thread

from fastapi import Depends, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy import text
from starlette.middleware.trustedhost import TrustedHostMiddleware

from app.api.agent import assistant_failed, close_assistant, warm_assistant
from app.api.agent import router as agent_router
from app.api.auth import router as auth_router
from app.api.household import router as household_router
from app.api.profile import router as profile_router
from app.core.body_limit import BodyLimitMiddleware
from app.core.config import settings
from app.core.db import db_slot, session_factory


@asynccontextmanager
async def lifespan(app):
    # Not awaited: the API answers while the assistant libraries load.
    Thread(target=warm_assistant, name="warm-assistant", daemon=True).start()
    yield
    close_assistant()


app = FastAPI(title="Home Expense Calculator V3", version="3.0.0", lifespan=lifespan)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=settings().allowed_hosts)
app.add_middleware(BodyLimitMiddleware)


@app.middleware("http")
async def security_boundary(request: Request, call_next):
    request_id = str(uuid.uuid4())
    if request.method not in {"GET", "HEAD", "OPTIONS"}:
        if request.headers.get("origin") not in settings().allowed_origins:
            return JSONResponse({"detail": "Untrusted request origin"}, status_code=403)
    try:
        response = await call_next(request)
    except Exception as error:
        # Never log exception messages/tracebacks containing SQL parameters, tokens or model bodies.
        logging.getLogger("home_expense").error(
            "request_failed request_id=%s category=%s", request_id, type(error).__name__
        )
        response = JSONResponse({"detail": "Request failed. Please try again."}, status_code=500)
    response.headers.setdefault("Cache-Control", "no-store")
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["X-Request-ID"] = request_id
    return response


@app.exception_handler(RequestValidationError)
async def validation_error(request, exc):
    # Pydantic input/context fields can contain passwords or keys: do not serialize them.
    return JSONResponse(
        {
            "detail": [
                {"field": ".".join(map(str, e["loc"])), "message": e["msg"]} for e in exc.errors()
            ]
        },
        status_code=422,
    )


@app.exception_handler(Exception)
async def unexpected_error(request, exc):
    return JSONResponse({"detail": "Request failed. Please try again."}, status_code=500)


@app.get("/api/health")
def health():
    return {"status": "ok", "version": "3.0.0"}


@app.get("/api/ready", dependencies=[Depends(db_slot, scope="function")])
def ready():
    try:
        with session_factory()() as db:
            db.execute(text("SELECT 1"))
        if assistant_failed():
            return JSONResponse({"status": "assistant unavailable"}, status_code=503)
        return {"status": "ready"}
    except Exception:
        return JSONResponse({"status": "database unavailable"}, status_code=503)


app.include_router(auth_router, prefix="/api")
app.include_router(household_router, prefix="/api")
app.include_router(profile_router, prefix="/api")
app.include_router(agent_router, prefix="/api")
