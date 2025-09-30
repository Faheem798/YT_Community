# app/core/security.py
from passlib.context import CryptContext
from jose import JWTError, jwt
from fastapi import HTTPException, status, Depends
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import select
from datetime import datetime, timedelta
from typing import Optional
import secrets
import hashlib

from app.core.config import settings
from app.core.database import get_session
from app.models.user import User, RefreshToken

# Password hashing
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
security = HTTPBearer()

def hash_password(password: str) -> str:
    return pwd_context.hash(password)

def verify_password(plain_password: str, hashed_password: str) -> bool:
    return pwd_context.verify(plain_password, hashed_password)

def create_access_token(data: dict, expires_delta: Optional[timedelta] = None):
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, settings.SECRET_KEY, algorithm=settings.ALGORITHM)
    return encoded_jwt

def create_refresh_token(user_id: int) -> str:
    data = {
        "sub": str(user_id),
        "type": "refresh",
        "exp": datetime.utcnow() + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)
    }
    return jwt.encode(data, settings.SECRET_KEY, algorithm=settings.ALGORITHM)

async def verify_token(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    session: AsyncSession = Depends(get_session)
) -> User:
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    
    try:
        payload = jwt.decode(credentials.credentials, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
        user_id: str = payload.get("sub")
        if user_id is None:
            raise credentials_exception
    except JWTError:
        raise credentials_exception
    
    # Get user from database - FIXED: Use session.execute() instead of session.exec()
    try:
        result = await session.execute(select(User).where(User.id == int(user_id)))
        user = result.scalar_one_or_none()  # FIXED: Use scalar_one_or_none() instead of first()
    except ValueError:
        raise credentials_exception
    except Exception as e:
        print(f"Database error in verify_token: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Database connection error"
        )
    
    if user is None:
        raise credentials_exception
    
    # Check if user is active
    if user.status != "active":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is suspended or banned"
        )
    
    return user

async def verify_refresh_token(token: str, session: AsyncSession) -> Optional[User]:
    try:
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
        user_id: str = payload.get("sub")
        token_type: str = payload.get("type")
        
        if user_id is None or token_type != "refresh":
            return None
            
        # Check if refresh token exists in database and is not revoked
        # FIXED: Use session.execute() and proper result handling
        refresh_token_result = await session.execute(
            select(RefreshToken).where(
                RefreshToken.token == token,
                RefreshToken.user_id == int(user_id),
                RefreshToken.revoked == False,
                RefreshToken.expires_at > datetime.utcnow()
            )
        )
        refresh_token_record = refresh_token_result.scalar_one_or_none()
        
        if refresh_token_record is None:
            return None
            
        # Get user - FIXED: Use consistent session.execute() pattern
        user_result = await session.execute(select(User).where(User.id == int(user_id)))
        user = user_result.scalar_one_or_none()
        
        return user
        
    except (JWTError, ValueError):
        return None
    except Exception as e:
        print(f"Database error in verify_refresh_token: {e}")
        return None

def generate_verification_token() -> str:
    return secrets.token_urlsafe(32)

def generate_reset_token() -> str:
    return secrets.token_urlsafe(32)

def create_device_fingerprint(user_agent: str, ip: str) -> str:
    """Create a device fingerprint for fraud detection"""
    combined = f"{user_agent}:{ip}"
    return hashlib.sha256(combined.encode()).hexdigest()

async def check_user_permissions(user: User, required_role: str = "user") -> bool:
    """Check if user has required permissions"""
    role_hierarchy = {"user": 0, "moderator": 1, "admin": 2}
    user_level = role_hierarchy.get(user.role, 0)
    required_level = role_hierarchy.get(required_role, 0)
    return user_level >= required_level

async def require_admin(current_user: User = Depends(verify_token)) -> User:
    """Dependency to require admin role"""
    if current_user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin access required"
        )
    return current_user

async def require_active_user(current_user: User = Depends(verify_token)) -> User:
    """Dependency to require active user status"""
    if current_user.status != "active":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is not active"
        )
    return current_user