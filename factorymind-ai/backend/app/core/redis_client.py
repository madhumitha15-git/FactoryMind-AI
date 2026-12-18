import json
from typing import Any

import redis

from app.core.config import settings
from app.core.logging import logger


class RedisManager:
    """Manages Redis connections for caching, rate limiting, and job/workflow coordination."""

    def __init__(self, url: str = settings.REDIS_URL) -> None:
        self._url = url
        self._client: redis.Redis | None = None

    def get_client(self) -> redis.Redis | None:
        if self._client is not None:
            return self._client
        try:
            client = redis.Redis.from_url(
                self._url,
                decode_responses=True,
                socket_connect_timeout=2,
                socket_timeout=2,
            )
            client.ping()
            self._client = client
            return self._client
        except Exception as exc:
            logger.debug("Redis unavailable (%s); continuing without Redis cache.", exc)
            return None

    def set_client(self, client: Any) -> None:
        """Allow dependency injection (e.g., fakeredis in tests)."""
        self._client = client

    def ping(self) -> bool:
        client = self.get_client()
        if not client:
            return False
        try:
            return bool(client.ping())
        except Exception:
            return False

    def cache_get(self, key: str) -> Any | None:
        client = self.get_client()
        if not client:
            return None
        try:
            raw = client.get(key)
            return json.loads(raw) if raw else None
        except Exception:
            return None

    def cache_set(self, key: str, value: Any, ttl_seconds: int = settings.CACHE_TTL_SECONDS) -> None:
        client = self.get_client()
        if not client:
            return
        try:
            client.setex(key, ttl_seconds, json.dumps(value, default=str))
        except Exception:
            pass

    def cache_delete_prefix(self, prefix: str) -> None:
        client = self.get_client()
        if not client:
            return
        try:
            keys = list(client.scan_iter(match=f"{prefix}*"))
            if keys:
                client.delete(*keys)
        except Exception:
            pass

    def check_rate_limit(self, identifier: str, limit: int, window_seconds: int = 60) -> tuple[bool, int]:
        """Increment and check rate-limit counter. Returns (allowed, remaining)."""
        client = self.get_client()
        if not client:
            return True, limit
        try:
            key = f"rl:{identifier}"
            current = client.incr(key)
            if current == 1:
                client.expire(key, window_seconds)
            remaining = max(0, limit - int(current))
            return int(current) <= limit, remaining
        except Exception:
            return True, limit

    def set_job_status(self, job_id: str, payload: dict[str, Any], ttl_seconds: int = 3600) -> None:
        self.cache_set(f"job:{job_id}", payload, ttl_seconds=ttl_seconds)

    def get_job_status(self, job_id: str) -> dict[str, Any] | None:
        return self.cache_get(f"job:{job_id}")


redis_manager = RedisManager()
