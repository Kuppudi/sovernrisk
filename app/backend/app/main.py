import logging
import time
from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError
from starlette.exceptions import HTTPException as StarletteHTTPException

from backend.app.api.routes import router
from backend.app.api.debt_reports import router as debt_report_router
from backend.app.api.live_world_bank import router as live_world_bank_router
from backend.app.api.scenarios import router as scenario_router
from backend.app.api.invoices import add_invoice_routes
from backend.app.api.vega_chat import router as vega_chat_router
from backend.app.core.config import get_settings
from backend.app.core.logging import configure_logging
from backend.app.frontend import add_frontend_routes

configure_logging()
logger = logging.getLogger("sovereign.api")
app = FastAPI(
    title="Sovereign Credit Risk Intelligence Platform",
    version="0.1.0",
    description="Version 1 API. /api is the initial stable namespace; incompatible future APIs use /api/v2. Annual economic data with explicit source vintages; no fabricated predictions.",
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=get_settings().cors_origins,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
    allow_credentials=False,
)


@app.exception_handler(StarletteHTTPException)
async def http_error(request: Request, exc: StarletteHTTPException):
    detail = (
        exc.detail
        if isinstance(exc.detail, dict)
        else {"code": "HTTP_ERROR", "message": str(exc.detail)}
    )
    return JSONResponse(
        {"error": detail}, status_code=exc.status_code, headers=exc.headers
    )


@app.exception_handler(RequestValidationError)
async def invalid_request(request: Request, exc: RequestValidationError):
    return JSONResponse(
        {
            "error": {
                "code": "VALIDATION_ERROR",
                "message": "Invalid request parameters.",
                "details": [
                    {"field": ".".join(map(str, error["loc"])), "message": error["msg"]}
                    for error in exc.errors()
                ],
            }
        },
        status_code=422,
    )


@app.exception_handler(SQLAlchemyError)
async def database_error(request: Request, exc: SQLAlchemyError):
    logger.error("database_error type=%s", type(exc).__name__)
    return JSONResponse(
        {
            "error": {
                "code": "DATABASE_UNAVAILABLE",
                "message": "Database operation failed. Check database availability and migrations.",
            }
        },
        status_code=503,
    )


@app.exception_handler(Exception)
async def unexpected_error(request: Request, exc: Exception):
    logger.error("unexpected_error type=%s", type(exc).__name__)
    return JSONResponse(
        {
            "error": {
                "code": "INTERNAL_ERROR",
                "message": "An unexpected server error occurred.",
            }
        },
        status_code=500,
    )


@app.middleware("http")
async def request_log(request: Request, call_next):
    started = time.monotonic()
    request_id = str(uuid4())
    response = await call_next(request)
    response.headers["X-Request-ID"] = request_id
    logger.info(
        "request id=%s method=%s path=%s status=%s duration_ms=%.1f",
        request_id,
        request.method,
        request.url.path,
        response.status_code,
        (time.monotonic() - started) * 1000,
    )
    return response


app.include_router(router)
app.include_router(debt_report_router)
app.include_router(live_world_bank_router)
app.include_router(scenario_router)
app.include_router(vega_chat_router)
add_invoice_routes(app)
add_frontend_routes(app, get_settings().frontend_dir)
