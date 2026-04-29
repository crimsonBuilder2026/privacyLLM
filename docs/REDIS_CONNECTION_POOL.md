# Redis Connection Pool Configuration

This document explains the high-concurrency Redis connection pool setup in PII Proxy.

## Overview

The PII Proxy microservice uses Redis connection pooling to handle high concurrency efficiently. The connection pool is initialized during application startup and properly cleaned up during shutdown.

## Architecture

### Connection Pool Settings

```python
ConnectionPool(
    max_connections=50,  # Maximum concurrent connections
    socket_connect_timeout=5,  # Connection timeout in seconds
    socket_keepalive=True,  # Enable TCP keepalive
    retry_on_timeout=True  # Auto-retry on timeout
)
```

**Key Parameters:**
- **max_connections**: Maximum number of concurrent Redis connections (default: 50)
  - Increase if expecting very high concurrency (e.g., 100+ concurrent requests)
  - Decrease if Redis server has connection limits
- **socket_connect_timeout**: How long to wait for a Redis connection (default: 5s)
- **socket_keepalive**: Keeps idle connections alive to detect network issues early
- **retry_on_timeout**: Automatically retries operations on timeout

## Lifecycle Management

### Startup (FastAPI Lifespan)
```
App starts → Redis pool initialized → Ready for requests
```

### Request Flow
```
Request arrives → Get connection from pool → Execute Redis operation → Release connection
```

### Shutdown (FastAPI Lifespan)
```
App shutdown signal → Close all pool connections → Cleanup resources
```

## Usage

### Default Configuration
```bash
# Uses default pool size (50 max connections)
python main.py
```

### Custom Pool Configuration
Edit `app/services/storage.py`:
```python
redis_manager = RedisManager(
    pool_size=20,          # Initial connections
    max_connections=100    # Max connections for high load
)
```

## Health Checks

### Endpoint: `/health`
```bash
curl http://localhost:8000/health
# Returns: {"status": "healthy", "redis": "connected"}
```

### Endpoint: `/api/v1/status`
```bash
curl http://localhost:8000/api/v1/status
# Returns detailed pool information
```

## Performance Tuning

### For Low Concurrency (< 10 concurrent requests)
```python
RedisManager(pool_size=5, max_connections=10)
```

### For Medium Concurrency (10-100 concurrent requests)
```python
RedisManager(pool_size=20, max_connections=50)  # Default
```

### For High Concurrency (> 100 concurrent requests)
```python
RedisManager(pool_size=30, max_connections=100)
```

## Monitoring

### Connection Pool Stats
Access via the status endpoint to monitor:
- Current connection pool status
- Max connections configured
- Active connections in use

### Logging
The system logs pool initialization and disconnection:
```
INFO: Connected to Redis at localhost:6379 with pool size 50
INFO: Redis connection pool closed
```

## Docker Compose Configuration

The `docker-compose.yml` already configures:
- Redis service with health checks
- FastAPI app that manages pool lifecycle
- Auto-restart on failure

```bash
docker-compose up
# Pool will be initialized automatically
```

## Troubleshooting

### Connection Pool Exhausted
**Error:** All connections are busy
**Solution:**
- Increase `max_connections` in RedisManager
- Check for slow Redis operations
- Monitor concurrent request rate

### Connection Timeouts
**Error:** Socket connect timeout
**Solution:**
- Increase `socket_connect_timeout`
- Check Redis server status
- Verify network connectivity

### Memory Usage High
**Error:** Redis memory high with many connections
**Solution:**
- Reduce `max_connections`
- Reduce `ttl` values for shorter data retention
- Implement data cleanup strategies

## Best Practices

1. **Let it auto-manage**: Don't call `connect()` manually, the pool handles it
2. **Monitor pool stats**: Use `/api/v1/status` endpoint regularly
3. **Set appropriate TTL**: Default 600s (10 minutes) for PII mappings
4. **Clean shutdown**: Always let FastAPI handle graceful shutdown
5. **Load test**: Test with expected concurrent request rate

## Thread Safety

The async connection pool is fully thread-safe and optimized for:
- Multiple concurrent async tasks
- Efficient connection reuse
- Automatic connection recycling
- Timeout handling

All operations are non-blocking and leverage asyncio properly.
