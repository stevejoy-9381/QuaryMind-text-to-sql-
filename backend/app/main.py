from fastapi import FastAPI

# WHY: Root FastAPI application instance serving API routes and health checks
app = FastAPI(title="QueryMind Backend")


@app.get("/health")
def health_check() -> dict[str, str]:
    """Return the health status of the QueryMind backend service."""
    return {"status": "ok"}
