"""
SIH26009 — Module E: Redis Response Caching & In-Memory Fallback Service
Provides 15-minute (900s) TTL caching for spatial GeoJSON grids, risk summaries,
and model metadata with transparent fallback to an in-memory TTL cache when Redis is unavailable.
"""
import json
import logging
import time
from datetime import datetime, date
from typing import Any, Optional, Dict, Tuple
import redis

from app import config

logger = logging.getLogger("sih26009.cache")

# Default TTL: 15 minutes (900 seconds)
DEFAULT_CACHE_TTL_SECONDS: int = 900


class _JSONEncoder(json.JSONEncoder):
    """Custom JSON encoder handling datetime, date, and other common structures."""
    def default(self, obj):
        if isinstance(obj, (datetime, date)):
            return obj.isoformat()
        if hasattr(obj, "to_dict"):
            return obj.to_dict()
        if hasattr(obj, "__dict__"):
            return obj.__dict__
        return super().default(obj)


class _InMemoryCache:
    """
    In-memory fallback cache with per-key expiration timestamps.
    Used when Redis connection fails or in test/standalone environments.
    """
    def __init__(self):
        self._store: Dict[str, Tuple[str, float]] = {}

    def get(self, key: str) -> Optional[str]:
        now = time.time()
        if key in self._store:
            val, expiry = self._store[key]
            if expiry > now:
                return val
            # Expired
            del self._store[key]
        return None

    def set(self, key: str, value: str, ttl_seconds: int = DEFAULT_CACHE_TTL_SECONDS) -> None:
        expiry = time.time() + ttl_seconds
        self._store[key] = (value, expiry)

    def delete(self, key: str) -> bool:
        if key in self._store:
            del self._store[key]
            return True
        return False

    def delete_pattern(self, pattern: str) -> int:
        import fnmatch
        now = time.time()
        to_delete = [k for k in self._store.keys() if fnmatch.fnmatch(k, pattern)]
        for k in to_delete:
            del self._store[k]
        return len(to_delete)

    def clear(self) -> None:
        self._store.clear()

    def size(self) -> int:
        # Cleanup expired keys first
        now = time.time()
        expired = [k for k, (_, exp) in self._store.items() if exp <= now]
        for k in expired:
            del self._store[k]
        return len(self._store)


class CacheService:
    """
    Unified Caching Service managing Redis with graceful in-memory fallback.
    """
    def __init__(self, redis_url: Optional[str] = None):
        self.redis_url = redis_url or config.REDIS_URL
        self._redis_client: Optional[redis.Redis] = None
        self._in_memory = _InMemoryCache()
        self._redis_available: bool = False
        self._init_redis()

    def _init_redis(self) -> None:
        """Attempt to connect to Redis server."""
        try:
            client = redis.from_url(
                self.redis_url,
                decode_responses=True,
                socket_timeout=2.0,
                socket_connect_timeout=2.0
            )
            client.ping()
            self._redis_client = client
            self._redis_available = True
            logger.info("Redis cache connected successfully: %s", self.redis_url)
        except Exception as e:
            self._redis_client = None
            self._redis_available = False
            logger.warning("Redis cache unavailable (%s). Falling back to in-memory TTL cache.", e)

    @property
    def is_connected(self) -> bool:
        """Check if Redis connection is active."""
        if not self._redis_available or self._redis_client is None:
            return False
        try:
            self._redis_client.ping()
            return True
        except Exception:
            self._redis_available = False
            return False

    def get(self, key: str) -> Optional[Any]:
        """
        Get value from cache (Redis or in-memory fallback).
        Returns deserialized JSON data or None.
        """
        raw_val = None
        if self._redis_available and self._redis_client is not None:
            try:
                raw_val = self._redis_client.get(key)
            except Exception as e:
                logger.warning("Redis get error on key '%s': %s. Checking in-memory cache.", key, e)
                self._redis_available = False

        if raw_val is None:
            raw_val = self._in_memory.get(key)

        if raw_val is not None:
            try:
                return json.loads(raw_val)
            except Exception as e:
                logger.error("Failed to deserialize cached JSON for key '%s': %s", key, e)
                return None
        return None

    def set(self, key: str, value: Any, ttl_seconds: int = DEFAULT_CACHE_TTL_SECONDS) -> bool:
        """
        Serialize value to JSON and store in cache with TTL.
        """
        try:
            serialized = json.dumps(value, cls=_JSONEncoder)
        except Exception as e:
            logger.error("Failed to serialize cache value for key '%s': %s", key, e)
            return False

        # Always store in in-memory cache as backup
        self._in_memory.set(key, serialized, ttl_seconds)

        if self._redis_available and self._redis_client is not None:
            try:
                self._redis_client.setex(key, ttl_seconds, serialized)
                return True
            except Exception as e:
                logger.warning("Redis set error on key '%s': %s. Cached in memory only.", key, e)
                self._redis_available = False
                return True
        return True

    def delete(self, key: str) -> bool:
        """
        Delete a key from both Redis and in-memory cache.
        """
        mem_deleted = self._in_memory.delete(key)
        redis_deleted = False
        if self._redis_available and self._redis_client is not None:
            try:
                redis_deleted = bool(self._redis_client.delete(key))
            except Exception as e:
                logger.warning("Redis delete error on key '%s': %s", key, e)
                self._redis_available = False
        return mem_deleted or redis_deleted

    def invalidate_pattern(self, pattern: str) -> int:
        """
        Delete all keys matching a wildcard pattern (e.g. 'exploration:map:*').
        """
        deleted_count = self._in_memory.delete_pattern(pattern)
        if self._redis_available and self._redis_client is not None:
            try:
                keys = self._redis_client.keys(pattern)
                if keys:
                    deleted_count = max(deleted_count, self._redis_client.delete(*keys))
            except Exception as e:
                logger.warning("Redis invalidate_pattern error on '%s': %s", pattern, e)
                self._redis_available = False
        return deleted_count

    def clear(self) -> None:
        """Clear all entries."""
        self._in_memory.clear()
        if self._redis_available and self._redis_client is not None:
            try:
                self._redis_client.flushdb()
            except Exception:
                pass


# Global singleton instance
cache_service = CacheService()


def get_redis_client() -> Optional[redis.Redis]:
    """Return active Redis client instance if connected, otherwise None."""
    if cache_service._redis_available and cache_service._redis_client is not None:
        return cache_service._redis_client
    return None


def get_cache(key: str) -> Optional[Any]:
    return cache_service.get(key)


def set_cache(key: str, value: Any, ttl_seconds: int = DEFAULT_CACHE_TTL_SECONDS) -> bool:
    return cache_service.set(key, value, ttl_seconds)


def delete_cache(key: str) -> bool:
    return cache_service.delete(key)


def invalidate_cache(pattern: str) -> int:
    return cache_service.invalidate_pattern(pattern)


def invalidate_pattern(pattern: str) -> int:
    return cache_service.invalidate_pattern(pattern)
