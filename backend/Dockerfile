# ==============================================================================
# Stage 1: Builder - Build dependencies in isolated virtual environment
# ==============================================================================
FROM python:3.11-slim AS builder

WORKDIR /build

# Install build dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Create virtual environment
RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

# Copy pyproject and app directory to build wheels/package
COPY pyproject.toml ./
COPY app ./app

# Install dependencies into virtual environment
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir .

# ==============================================================================
# Stage 2: Runner - Minimal production runtime with non-root user
# ==============================================================================
FROM python:3.11-slim AS runner

WORKDIR /app

# Install runtime curl for healthcheck
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Create dedicated non-root user and group
RUN groupadd -g 10001 querymind && \
    useradd -u 10001 -g querymind -s /bin/sh -d /app querymind

# Copy virtual environment from builder stage
COPY --from=builder /opt/venv /opt/venv

ENV PATH="/opt/venv/bin:$PATH" \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

# Copy application code and configuration
COPY --chown=querymind:querymind . /app

# Ensure entrypoint is executable
RUN chmod +x /app/entrypoint.sh

# Run as dedicated non-root user
USER querymind

EXPOSE 8000

# Healthcheck targeting /health endpoint
HEALTHCHECK --interval=15s --timeout=5s --start-period=10s --retries=3 \
    CMD curl -f http://localhost:8000/health || exit 1

ENTRYPOINT ["/app/entrypoint.sh"]
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
