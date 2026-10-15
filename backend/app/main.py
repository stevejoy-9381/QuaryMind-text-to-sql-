from fastapi import FastAPI
from app.api.auth import router as auth_router

# WHY: Root FastAPI application instance serving API routes and health checks
app = FastAPI(title="QueryMind Backend")

# Mount API routers
app.include_router(auth_router)


@app.get("/health")
def health_check() -> dict[str, str]:
    """Return the health status of the QueryMind backend service."""
    return {"status": "ok"}
