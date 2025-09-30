# app/services/redis_service.py
import redis.asyncio as redis
from app.core.config import settings
import json
from typing import Any, Optional

class RedisService:
    def __init__(self):
        self.redis_client = None
    
    async def get_client(self):
        if self.redis_client is None:
            self.redis_client = redis.from_url(
                settings.REDIS_URL,
                encoding="utf-8",
                decode_responses=True
            )
        return self.redis_client
    
    async def get(self, key: str) -> Optional[str]:
        client = await self.get_client()
        return await client.get(key)
    
    async def set(self, key: str, value: Any, expire: Optional[int] = None):
        client = await self.get_client()
        if isinstance(value, (dict, list)):
            value = json.dumps(value)
        
        if expire:
            await client.setex(key, expire, value)
        else:
            await client.set(key, value)
    
    async def setex(self, key: str, expire: int, value: Any):
        await self.set(key, value, expire)
    
    async def delete(self, key: str):
        client = await self.get_client()
        await client.delete(key)
    
    async def incr(self, key: str) -> int:
        client = await self.get_client()
        return await client.incr(key)
    
    async def expire(self, key: str, seconds: int):
        client = await self.get_client()
        await client.expire(key, seconds)
    
    async def exists(self, key: str) -> bool:
        client = await self.get_client()
        return bool(await client.exists(key))
    
    async def hget(self, name: str, key: str) -> Optional[str]:
        client = await self.get_client()
        return await client.hget(name, key)
    
    async def hset(self, name: str, key: str, value: Any):
        client = await self.get_client()
        if isinstance(value, (dict, list)):
            value = json.dumps(value)
        await client.hset(name, key, value)
    
    async def hdel(self, name: str, key: str):
        client = await self.get_client()
        await client.hdel(name, key)

# Create global instance
redis_client = RedisService()