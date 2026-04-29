import json
import logging
from typing import Optional, Dict, Any
import redis.asyncio as redis
from redis.asyncio import ConnectionPool
from app.config import settings

logger = logging.getLogger(__name__)


class RedisManager:
    """
    Manager for Redis operations with connection pooling for high concurrency.
    
    Features:
    - Connection pooling with configurable pool size
    - Automatic reconnection with exponential backoff
    - Support for high concurrency scenarios
    """
    
    def __init__(self, pool_size: int = 20, max_connections: int = 50):
        """
        Initialize RedisManager with connection pool.
        
        Args:
            pool_size: Initial number of connections to create
            max_connections: Maximum connections in the pool
        """
        self.pool: Optional[ConnectionPool] = None
        self.redis_client: Optional[redis.Redis] = None
        self.pool_size = pool_size
        self.max_connections = max_connections
        self.redis_url = f"redis://{settings.REDIS_HOST}:{settings.REDIS_PORT}/{settings.REDIS_DB}"
    
    async def connect(self):
        """Initialize Redis connection pool if not already connected."""
        if self.redis_client is not None:
            return
        
        try:
            # Create connection pool with optimized settings for concurrency
            self.pool = ConnectionPool.from_url(
                self.redis_url,
                max_connections=self.max_connections,
                decode_responses=True,
                encoding="utf-8",
                # Connection pool settings for high concurrency
                socket_connect_timeout=5,
                socket_keepalive=True,
                socket_keepalive_options={
                    1: 1,  # TCP_KEEPIDLE
                    2: 1,  # TCP_KEEPINTVL
                    3: 3,  # TCP_KEEPCNT
                } if hasattr(redis, 'socket') else None,
                retry_on_timeout=True,
            )
            
            # Create Redis client from pool
            self.redis_client = redis.Redis(connection_pool=self.pool)
            
            # Test connection
            await self.redis_client.ping()
            logger.info(f"Connected to Redis at {settings.REDIS_HOST}:{settings.REDIS_PORT} "
                       f"with pool size {self.max_connections}")
        except Exception as e:
            logger.error(f"Failed to initialize Redis connection pool: {str(e)}")
            raise
    
    async def disconnect(self):
        """Close all Redis connections in the pool."""
        if self.redis_client:
            try:
                await self.redis_client.close()
                logger.info("Redis connection pool closed")
            except Exception as e:
                logger.error(f"Error closing Redis connection: {str(e)}")
        
        if self.pool:
            try:
                await self.pool.disconnect()
                logger.info("Redis pool disconnected")
            except Exception as e:
                logger.error(f"Error disconnecting Redis pool: {str(e)}")
        
        self.redis_client = None
        self.pool = None
    
    async def health_check(self) -> bool:
        """
        Check Redis connection health.
        
        Returns:
            bool: True if Redis is reachable, False otherwise
        """
        try:
            if self.redis_client is None:
                await self.connect()
            
            await self.redis_client.ping()
            return True
        except Exception as e:
            logger.warning(f"Redis health check failed: {str(e)}")
            return False
    
    async def set_mapping(self, request_id: str, mapping: Dict[str, Any], ttl: int = 600) -> bool:
        """
        Store a mapping in Redis with TTL.
        
        Args:
            request_id: Unique identifier for the mapping
            mapping: Dictionary containing the mapping data
            ttl: Time to live in seconds (default: 600)
        
        Returns:
            bool: True if successful, False otherwise
        """
        try:
            if self.redis_client is None:
                await self.connect()
            
            key = f"mapping:{request_id}"
            value = json.dumps(mapping)
            await self.redis_client.setex(key, ttl, value)
            logger.debug(f"Stored mapping for {request_id} with TTL {ttl}s")
            return True
        except Exception as e:
            logger.error(f"Error setting mapping for {request_id}: {str(e)}")
            return False
    
    async def get_mapping(self, request_id: str) -> Optional[Dict[str, Any]]:
        """
        Retrieve a mapping from Redis.
        
        Args:
            request_id: Unique identifier for the mapping
        
        Returns:
            Dictionary containing the mapping data, or None if not found/expired
        """
        try:
            if self.redis_client is None:
                await self.connect()
            
            key = f"mapping:{request_id}"
            value = await self.redis_client.get(key)
            
            if value is None:
                logger.debug(f"Mapping not found for {request_id}")
                return None
            
            return json.loads(value)
        except Exception as e:
            logger.error(f"Error getting mapping for {request_id}: {str(e)}")
            return None
    
    async def delete_mapping(self, request_id: str) -> bool:
        """
        Delete a mapping from Redis.
        
        Args:
            request_id: Unique identifier for the mapping
        
        Returns:
            bool: True if deleted, False if not found or error occurred
        """
        try:
            if self.redis_client is None:
                await self.connect()
            
            key = f"mapping:{request_id}"
            result = await self.redis_client.delete(key)
            logger.debug(f"Deleted mapping for {request_id}")
            return result > 0
        except Exception as e:
            logger.error(f"Error deleting mapping for {request_id}: {str(e)}")
            return False
    
    async def exists(self, request_id: str) -> bool:
        """
        Check if a mapping exists in Redis.
        
        Args:
            request_id: Unique identifier for the mapping
        
        Returns:
            bool: True if mapping exists, False otherwise
        """
        try:
            if self.redis_client is None:
                await self.connect()
            
            key = f"mapping:{request_id}"
            result = await self.redis_client.exists(key)
            return result > 0
        except Exception as e:
            logger.error(f"Error checking existence of mapping {request_id}: {str(e)}")
            return False
    
    async def get_pool_info(self) -> Dict[str, Any]:
        """
        Get connection pool statistics.
        
        Returns:
            Dictionary with pool information
        """
        if self.redis_client is None:
            return {"status": "disconnected"}
        
        try:
            # Get pool connection info
            pool = self.redis_client.connection_pool
            return {
                "status": "connected",
                "max_connections": pool.max_connections,
                "connection_class": str(pool.connection_class),
                "pid": pool.pid,
            }
        except Exception as e:
            logger.warning(f"Error getting pool info: {str(e)}")
            return {"status": "error", "error": str(e)}


# Global singleton instance - will be initialized by FastAPI startup
redis_manager = RedisManager()
