"""Main FastAPI application entrypoint for QueryMind.

Mounts routers:
- /auth: Authentication, session management, and RBAC authorization.
- /chat: Natural language analytics query streaming and SQL explanation.
"""

from fastapi import FastAPI, HTTPException, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.api.auth import router as auth_router
from app.api.chat import router as chat_router
from app.api.datasources import router as datasources_router
from app.api.export import router as export_router
from app.api.feedback import router as feedback_router
from app.api.history import history_router, saved_router
from app.api.evals import router as evals_router
from app.api.ops import router as ops_router

from fastapi.middleware.cors import CORSMiddleware

# WHY: Root FastAPI application instance serving API routes, SSE streams, and health checks
app = FastAPI(title="QueryMind Backend")

# Enable CORS for local and dockerized browser interaction
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount API routers
app.include_router(auth_router)
app.include_router(chat_router)
app.include_router(history_router)
app.include_router(saved_router)
app.include_router(datasources_router)
app.include_router(export_router)
app.include_router(feedback_router)
app.include_router(evals_router)
app.include_router(ops_router)


# ------------------------------------------------------------------------------
# Consistent Error Format Handlers: {code, message, hint}
# ------------------------------------------------------------------------------

@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException) -> JSONResponse:
    """Format HTTPExceptions into uniform {code, message, hint, detail} structure."""
    if isinstance(exc.detail, dict):
        msg = exc.detail.get("message", "An HTTP error occurred.")
        content = {
            "code": exc.detail.get("code", "HTTP_ERROR"),
            "message": msg,
            "hint": exc.detail.get("hint", "Check request parameters and try again."),
            "detail": msg,
        }
    else:
        msg = str(exc.detail)
        content = {
            "code": "HTTP_ERROR",
            "message": msg,
            "hint": "Check request parameters and try again.",
            "detail": msg,
        }
    return JSONResponse(status_code=exc.status_code, content=content)


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
    """Format request payload validation errors into uniform {code, message, hint} structure."""
    errors = exc.errors()
    first_msg = errors[0].get("msg", "Invalid payload") if errors else "Invalid payload"
    content = {
        "code": "VALIDATION_ERROR",
        "message": f"Request validation failed: {first_msg}",
        "hint": "Ensure required fields are non-empty strings and conform to the API contract.",
    }
    return JSONResponse(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, content=content)


@app.get("/health")
def health_check() -> dict[str, str]:
    """Return the health status of the QueryMind backend service."""
    return {"status": "ok"}
