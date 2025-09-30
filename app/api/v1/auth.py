# app/api/v1/auth.py
from fastapi import APIRouter, HTTPException, status, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import select
from datetime import datetime, timedelta
import uuid

from app.core.database import get_session
from app.core.security import (
    hash_password, verify_password, create_access_token, 
    create_refresh_token, verify_refresh_token, generate_verification_token,
    create_device_fingerprint
)
from app.models.user import User, RefreshToken
from app.schemas.user import UserCreate, UserLogin, TokenResponse
from app.services.email_service import send_verification_email
from app.services.redis_service import redis_client
from app.core.config import settings

router = APIRouter()

@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
async def register(
    user_data: UserCreate, 
    request: Request,
    session: AsyncSession = Depends(get_session)
):
    # Check if user already exists
    existing_user_result = await session.execute(
        select(User).where(
            (User.email == user_data.email) | (User.username == user_data.username)
        )
    )
    existing_user = existing_user_result.scalar_one_or_none()
    
    if existing_user:
        if existing_user.email == user_data.email:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Email already registered"
            )
        else:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Username already taken"
            )
    
    # Create new user
    hashed_password = hash_password(user_data.password)
    verification_token = generate_verification_token()
    
    # Get user IP and create device fingerprint
    ip_address = request.client.host if request.client else "127.0.0.1"
    user_agent = request.headers.get("user-agent", "")
    device_fingerprint = create_device_fingerprint(user_agent, ip_address)
    
    new_user = User(
        username=user_data.username,
        email=user_data.email,
        password_hash=hashed_password,
        email_verification_token=verification_token,
        ip_address=ip_address,
        device_fingerprint=device_fingerprint,
        last_activity=datetime.utcnow()
    )
    
    session.add(new_user)
    await session.commit()
    await session.refresh(new_user)
    
    # Send verification email
    try:
        await send_verification_email(new_user.email, verification_token)
    except Exception as e:
        # Log error but don't fail registration
        print(f"Failed to send verification email: {e}")
    
    # Create tokens
    access_token = create_access_token({"sub": str(new_user.id)})
    refresh_token_str = create_refresh_token(new_user.id)
    
    # Store refresh token in database
    refresh_token = RefreshToken(
        token=refresh_token_str,
        user_id=new_user.id,
        expires_at=datetime.utcnow() + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)
    )
    session.add(refresh_token)
    await session.commit()
    
    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token_str,
        expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60
    )

@router.post("/login", response_model=TokenResponse)
async def login(
    user_data: UserLogin,
    request: Request,
    session: AsyncSession = Depends(get_session)
):
    # Find user by email
    user_result = await session.execute(select(User).where(User.email == user_data.email))
    user = user_result.scalar_one_or_none()
    
    if not user or not verify_password(user_data.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password"
        )
    
    if user.status != "active":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is suspended or banned"
        )
    
    # Update user login info
    user.last_login = datetime.utcnow()
    user.last_activity = datetime.utcnow()
    user.ip_address = request.client.host if request.client else "127.0.0.1"
    
    # Check for daily login bonus
    now = datetime.utcnow()
    if user.last_daily_bonus is None or user.last_daily_bonus.date() < now.date():
        user.total_points += settings.DAILY_LOGIN_BONUS
        user.login_streak += 1
        user.last_daily_bonus = now
    else:
        # Reset streak if gap > 1 day
        if user.last_daily_bonus and (now - user.last_daily_bonus).days > 1:
            user.login_streak = 1
    
    await session.commit()
    
    # Create tokens
    access_token = create_access_token({"sub": str(user.id)})
    refresh_token_str = create_refresh_token(user.id)
    
    # Store refresh token in database
    refresh_token = RefreshToken(
        token=refresh_token_str,
        user_id=user.id,
        expires_at=datetime.utcnow() + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)
    )
    session.add(refresh_token)
    await session.commit()
    
    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token_str,
        expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60
    )

@router.post("/refresh", response_model=TokenResponse)
async def refresh_token(
    refresh_token: str,
    session: AsyncSession = Depends(get_session)
):
    user = await verify_refresh_token(refresh_token, session)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid refresh token"
        )
    
    # Revoke old refresh token
    old_token_result = await session.execute(
        select(RefreshToken).where(RefreshToken.token == refresh_token)
    )
    old_token = old_token_result.scalar_one_or_none()
    if old_token:
        old_token.revoked = True
    
    # Create new tokens
    access_token = create_access_token({"sub": str(user.id)})
    new_refresh_token = create_refresh_token(user.id)
    
    # Store new refresh token
    refresh_token_record = RefreshToken(
        token=new_refresh_token,
        user_id=user.id,
        expires_at=datetime.utcnow() + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)
    )
    session.add(refresh_token_record)
    await session.commit()
    
    return TokenResponse(
        access_token=access_token,
        refresh_token=new_refresh_token,
        expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60
    )

@router.post("/logout")
async def logout(
    refresh_token: str,
    session: AsyncSession = Depends(get_session)
):
    # Revoke refresh token
    token_result = await session.execute(
        select(RefreshToken).where(RefreshToken.token == refresh_token)
    )
    token_record = token_result.scalar_one_or_none()
    
    if token_record:
        token_record.revoked = True
        await session.commit()
    
    return {"message": "Successfully logged out"}

@router.get("/verify-email/{token}")
async def verify_email(
    token: str, 
    session: AsyncSession = Depends(get_session)
):
    user_result = await session.execute(
        select(User).where(User.email_verification_token == token)
    )
    user = user_result.scalar_one_or_none()
    
    if not user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid verification token"
        )
    
    user.email_verified = True
    user.email_verification_token = None
    await session.commit()
    
    return {"message": "Email verified successfully"}