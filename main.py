from fastapi import FastAPI
from contextlib import asynccontextmanager
from app.routes import api
from app.services.storage import redis_manager
import logging

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    FastAPI lifespan context manager for startup and shutdown events.
    Manages Redis connection pool lifecycle.
    """
    # Startup
    logger.info("Starting PII Proxy microservice...")
    try:
        await redis_manager.connect()
        logger.info("✓ Redis connection pool initialized")
    except Exception as e:
        logger.error(f"✗ Failed to initialize Redis: {str(e)}")
        raise
    
    yield
    
    # Shutdown
    logger.info("Shutting down PII Proxy microservice...")
    try:
        await redis_manager.disconnect()
        logger.info("✓ Redis connection pool closed")
    except Exception as e:
        logger.error(f"✗ Error during shutdown: {str(e)}")


app = FastAPI(
    title="PII Proxy",
    description="Microservice for detecting and anonymizing PII",
    lifespan=lifespan
)

app.include_router(api.router, prefix="/api/v1", tags=["pii"])


@app.get("/health")
async def health_check():
    """Health check endpoint with Redis status."""
    redis_healthy = await redis_manager.health_check()
    return {
        "status": "healthy" if redis_healthy else "degraded",
        "redis": "connected" if redis_healthy else "disconnected"
    }


@app.get("/api/v1/status")
async def status():
    """Get detailed service status."""
    redis_healthy = await redis_manager.health_check()
    pool_info = await redis_manager.get_pool_info()
    
    return {
        "service": "pii-proxy",
        "status": "healthy" if redis_healthy else "degraded",
        "redis": {
            "status": pool_info.get("status"),
            "max_connections": pool_info.get("max_connections")
        }
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
