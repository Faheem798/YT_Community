# app/middleware/rate_limit.py
from fastapi import Request, Response, HTTPException, status
from starlette.middleware.base import BaseHTTPMiddleware
from typing import Dict, Tuple
import time
import hashlib

from app.services.redis_service import redis_client
from app.core.config import settings

class RateLimitMiddleware(BaseHTTPMiddleware):
    def __init__(self, app):
        super().__init__(app)
        self.default_requests = settings.RATE_LIMIT_REQUESTS
        self.default_window = settings.RATE_LIMIT_WINDOW
        
        # Different limits for different endpoints
        self.endpoint_limits = {
            "/api/v1/auth/register": (5, 3600),  # 5 per hour
            "/api/v1/auth/login": (10, 3600),    # 10 per hour
            "/api/v1/videos/": (20, 3600),       # 20 video submissions per hour
            "/api/v1/messages/send": (100, 3600),  # 100 messages per hour
            "/api/v1/videos/.*/start": (50, 3600),  # 50 video starts per hour
            "/api/v1/videos/.*/complete": (50, 3600),  # 50 video completions per hour
        }
    
    async def dispatch(self, request: Request, call_next):
        # Skip rate limiting for certain paths
        if self._should_skip_rate_limiting(request.url.path):
            return await call_next(request)
        
        # Get client identifier
        client_id = self._get_client_id(request)
        
        # Get rate limit for this endpoint
        requests_limit, window = self._get_rate_limit(request.url.path)
        
        # Check rate limit
        is_allowed, remaining, reset_time = await self._check_rate_limit(
            client_id, request.url.path, requests_limit, window
        )
        
        if not is_allowed:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Rate limit exceeded. Try again later.",
                headers={
                    "X-RateLimit-Limit": str(requests_limit),
                    "X-RateLimit-Remaining": str(remaining),
                    "X-RateLimit-Reset": str(reset_time),
                    "Retry-After": str(int(reset_time - time.time()))
                }
            )
        
        response = await call_next(request)
        
        # Add rate limit headers to response
        response.headers["X-RateLimit-Limit"] = str(requests_limit)
        response.headers["X-RateLimit-Remaining"] = str(remaining)
        response.headers["X-RateLimit-Reset"] = str(reset_time)
        
        return response
    
    def _should_skip_rate_limiting(self, path: str) -> bool:
        """Check if path should skip rate limiting"""
        skip_paths = [
            "/docs", "/redoc", "/openapi.json", "/health", "/",
            "/api/v1/videos", "/api/v1/users"  # GET requests
        ]
        return any(path.startswith(skip_path) for skip_path in skip_paths)
    
    def _get_client_id(self, request: Request) -> str:
        """Get unique client identifier"""
        # Try to get user ID from JWT token
        auth_header = request.headers.get("Authorization")
        if auth_header:
            try:
                from jose import jwt
                token = auth_header.replace("Bearer ", "")
                payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
                user_id = payload.get("sub")
                if user_id:
                    return f"user:{user_id}"
            except:
                pass
        
        # Fall back to IP address
        forwarded_for = request.headers.get("X-Forwarded-For")
        if forwarded_for:
            ip = forwarded_for.split(",")[0].strip()
        else:
            ip = request.client.host
        
        return f"ip:{ip}"
    
    def _get_rate_limit(self, path: str) -> Tuple[int, int]:
        """Get rate limit for specific endpoint"""
        import re
        
        for pattern, (requests, window) in self.endpoint_limits.items():
            if re.match(pattern.replace(".*", ".*"), path):
                return requests, window
        
        return self.default_requests, self.default_window
    
    async def _check_rate_limit(self, client_id: str, endpoint: str, requests: int, window: int) -> Tuple[bool, int, int]:
        """Check if client is within rate limit"""
        now = int(time.time())
        key = f"rate_limit:{client_id}:{endpoint}"
        
        try:
            # Get current request count
            current_requests = await redis_client.get(key)
            
            if current_requests is None:
                # First request
                await redis_client.setex(key, window, "1")
                return True, requests - 1, now + window
            
            current_count = int(current_requests)
            
            if current_count >= requests:
                # Rate limit exceeded
                ttl = await redis_client.get_client().ttl(key)
                reset_time = now + max(ttl, 0)
                return False, 0, reset_time
            
            # Increment counter
            new_count = await redis_client.incr(key)
            ttl = await redis_client.get_client().ttl(key)
            reset_time = now + max(ttl, 0)
            
            return True, requests - new_count, reset_time
            
        except Exception as e:
            # If Redis is down, allow the request
            print(f"Rate limiting error: {e}")
            return True, requests, now + window


# Additional rate limiting utilities
class AdvancedRateLimiter:
    """Advanced rate limiter with different strategies"""
    
    @staticmethod
    async def check_video_submission_limit(user_id: int) -> bool:
        """Check if user can submit video (max 5 per day)"""
        key = f"video_submissions:{user_id}:{int(time.time() // 86400)}"  # Daily key
        
        current_count = await redis_client.get(key)
        if current_count is None:
            await redis_client.setex(key, 86400, "1")
            return True
        
        if int(current_count) >= 5:
            return False
        
        await redis_client.incr(key)
        return True
    
    @staticmethod
    async def check_video_watch_limit(user_id: int) -> bool:
        """Check if user can watch video (max 100 per day)"""
        key = f"video_watches:{user_id}:{int(time.time() // 86400)}"
        
        current_count = await redis_client.get(key)
        if current_count is None:
            await redis_client.setex(key, 86400, "1")
            return True
        
        if int(current_count) >= 100:
            return False
        
        await redis_client.incr(key)
        return True
    
    @staticmethod
    async def check_message_limit(user_id: int) -> bool:
        """Check if user can send message (max 200 per day)"""
        key = f"messages:{user_id}:{int(time.time() // 86400)}"
        
        current_count = await redis_client.get(key)
        if current_count is None:
            await redis_client.setex(key, 86400, "1")
            return True
        
        if int(current_count) >= 200:
            return False
        
        await redis_client.incr(key)
        return True
    
    @staticmethod
    async def check_ip_registration_limit(ip_address: str) -> bool:
        """Check if IP can register (max 3 accounts per day)"""
        key = f"registrations:{ip_address}:{int(time.time() // 86400)}"
        
        current_count = await redis_client.get(key)
        if current_count is None:
            await redis_client.setex(key, 86400, "1")
            return True
        
        if int(current_count) >= 3:
            return False
        
        await redis_client.incr(key)
        return True