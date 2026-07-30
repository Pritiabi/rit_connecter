import asyncio
import contextlib
import logging
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.router import api_router
from app.api.routes import ws
from app.core.config import settings
from app.core.logging_config import configure_logging
from app.services import timer_service
from app.websockets.manager import manager


configure_logging()
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_: FastAPI):
    manager.bind_loop()

    task = None

    # Pytest run ஆகும்போது background timer start ஆகாது
    if "PYTEST_CURRENT_TEST" not in os.environ:
        task = asyncio.create_task(timer_service.auto_close_loop())

    yield

    if task is not None:
        task.cancel()

        with contextlib.suppress(asyncio.CancelledError):
            await task


app = FastAPI(
    title=settings.APP_NAME,
    debug=settings.DEBUG,
    version="0.1.0",
    lifespan=lifespan,
)


# Laptop localhost + LAN phone access
allowed_origins = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "http://192.168.137.63:5173",
]

# .env FRONTEND_URL வேற value இருந்தாலும் அதையும் add பண்ணும்
if settings.FRONTEND_URL not in allowed_origins:
    allowed_origins.append(settings.FRONTEND_URL)


app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# API routes
app.include_router(api_router)

# WebSocket routes
app.include_router(ws.router)


@app.exception_handler(Exception)
async def unhandled_exception_handler(
    request: Request,
    exc: Exception,
) -> JSONResponse:
    """
    Unexpected backend errors-ஐ log பண்ணும்.
    Development DEBUG mode-ல் original traceback காட்டும்.
    Production-ல் generic error response மட்டும் அனுப்பும்.
    """

    if settings.DEBUG:
        raise exc

    logger.exception(
        "Unhandled exception on %s %s",
        request.method,
        request.url.path,
    )

    return JSONResponse(
        status_code=500,
        content={
            "detail": "An unexpected error occurred. Please try again."
        },
    )


@app.get("/", tags=["health"])
def root() -> dict[str, str]:
    return {
        "service": settings.APP_NAME,
        "status": "running",
    }