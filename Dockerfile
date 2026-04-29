# Stage 1: Builder - Install dependencies and download models
FROM python:3.11-slim AS builder

WORKDIR /build

# Install build dependencies (gcc for certain packages)
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    g++ \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements
COPY requirements.txt .

# Create virtual environment and install dependencies
RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

# Upgrade pip and install dependencies
RUN pip install --no-cache-dir --upgrade pip setuptools wheel && \
    pip install --no-cache-dir -r requirements.txt

# Pre-download and install spaCy model during build
RUN python -m spacy download en_core_web_lg && \
    python -c "import spacy; spacy.load('en_core_web_lg')" && \
    echo "✓ Spacy model en_core_web_lg loaded successfully"


# Stage 2: Runtime - Lightweight production image
FROM python:3.11-slim

# Install only runtime dependencies (no build tools)
RUN apt-get update && apt-get install -y --no-install-recommends \
    libgomp1 \
    && rm -rf /var/lib/apt/lists/*

# Create non-root user for security compliance
RUN useradd -m -u 1000 -s /sbin/nologin appuser

WORKDIR /app

# Copy virtual environment from builder (contains all dependencies and pre-downloaded Spacy model)
COPY --from=builder /opt/venv /opt/venv

# Copy application code with proper permissions
COPY --chown=appuser:appuser . .

# Set PATH to use virtual environment
ENV PATH="/opt/venv/bin:$PATH" \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

# Switch to non-root user
USER appuser

# Expose port
EXPOSE 8000

# Health check - verify API and dependencies are ready
HEALTHCHECK --interval=30s --timeout=10s --start-period=10s --retries=3 \
    CMD python -c "import httpx; import spacy; spacy.load('en_core_web_lg'); print('healthy')" || exit 1

# Run with uvicorn and CPU-optimized workers
# Uses --workers to spawn multiple worker processes for production throughput
# Default: 2 workers, override with WORKERS environment variable
CMD ["sh", "-c", "uvicorn main:app --host 0.0.0.0 --port 8000 --workers ${WORKERS:-2} --access-log"]
