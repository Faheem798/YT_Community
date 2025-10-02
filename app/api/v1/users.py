# app/api/v1/users.py
from fastapi import APIRouter, HTTPException, status, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import select, desc
from typing import List
import json

from app.core.database import get_session
from app.core.security import verify_token
from app.models.user import User
from app.schemas.user import UserUpdate, UserResponse, UserPublicProfile
from app.services.youtube_service import YouTubeService
from app.services.redis_service import redis_client

router = APIRouter()

@router.get("/me", response_model=UserResponse)
async def get_current_user(current_user: User = Depends(verify_token)):
    return current_user

@router.put("/me", response_model=UserResponse)
async def update_current_user(
    user_update: UserUpdate,
    current_user: User = Depends(verify_token),
    session: AsyncSession = Depends(get_session)
):
    # Update user fields
    if user_update.display_name is not None:
        current_user.display_name = user_update.display_name
    
    if user_update.bio is not None:
        current_user.bio = user_update.bio
    
    if user_update.preferred_categories is not None:
        current_user.preferred_categories = user_update.preferred_categories
    
    if user_update.youtube_api_key is not None:
        # Validate YouTube API key
        youtube_service = YouTubeService()
        is_valid = await youtube_service.validate_api_key(user_update.youtube_api_key)
        if not is_valid:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid YouTube API key"
            )
        current_user.youtube_api_key = user_update.youtube_api_key
    
    if user_update.youtube_channel_url is not None:
        # Extract and validate YouTube channel
        youtube_service = YouTubeService()
        channel_info = await youtube_service.get_channel_info_from_url(
            user_update.youtube_channel_url,
            current_user.youtube_api_key or None
        )
        
        if not channel_info:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid YouTube channel URL or unable to fetch channel info"
            )
        
        current_user.youtube_channel_url = user_update.youtube_channel_url
        current_user.youtube_channel_id = channel_info.get("id")
        current_user.youtube_channel_name = channel_info.get("title")
        current_user.youtube_channel_logo = channel_info.get("thumbnail")
    
    await session.commit()
    await session.refresh(current_user)
    
    return current_user

@router.get("/{user_id}", response_model=UserPublicProfile)
async def get_user_profile(
    user_id: int,
    session: AsyncSession = Depends(get_session)
):
    user_result = await session.execute(select(User).where(User.id == user_id))
    user = user_result.scalar_one_or_none()
    
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found"
        )
    
    return UserPublicProfile(
        id=user.id,
        username=user.username,
        display_name=user.display_name,
        bio=user.bio,
        avatar_url=user.avatar_url,
        youtube_channel_name=user.youtube_channel_name,
        youtube_channel_logo=user.youtube_channel_logo,
        total_points=user.total_points,
        created_at=user.created_at
    )

@router.get("/", response_model=List[UserPublicProfile])
async def get_users(
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    search: str = Query(None),
    session: AsyncSession = Depends(get_session)
):
    query = select(User).where(User.status == "active").offset(skip).limit(limit)
    
    if search:
        from sqlalchemy import or_
        search_filter = or_(
            User.username.ilike(f"%{search}%"),
            User.display_name.ilike(f"%{search}%")
        )
        query = query.where(search_filter)
    
    result = await session.execute(query)
    users = result.scalars().all()
    
    return [
        UserPublicProfile(
            id=user.id,
            username=user.username,
            display_name=user.display_name,
            bio=user.bio,
            avatar_url=user.avatar_url,
            youtube_channel_name=user.youtube_channel_name,
            youtube_channel_logo=user.youtube_channel_logo,
            total_points=user.total_points,
            created_at=user.created_at
        ) for user in users
    ]

@router.get("/leaderboard/top", response_model=List[UserPublicProfile])
async def get_leaderboard(
    limit: int = Query(10, ge=1, le=50),
    session: AsyncSession = Depends(get_session)
):
    # Check cache first
    cache_key = f"leaderboard:top:{limit}"
    cached_result = await redis_client.get(cache_key)
    
    if cached_result:
        try:
            cached_data = json.loads(cached_result)
            return [UserPublicProfile(**user) for user in cached_data]
        except (json.JSONDecodeError, TypeError):
            # If cache is corrupted, continue to fetch from DB
            pass
    
    result = await session.execute(
        select(User)
        .where(User.status == "active")
        .order_by(desc(User.total_points))
        .limit(limit)
    )
    users = result.scalars().all()
    
    leaderboard = [
        UserPublicProfile(
            id=user.id,
            username=user.username,
            display_name=user.display_name,
            bio=user.bio,
            avatar_url=user.avatar_url,
            youtube_channel_name=user.youtube_channel_name,
            youtube_channel_logo=user.youtube_channel_logo,
            total_points=user.total_points,
            created_at=user.created_at
        ) for user in users
    ]
    
    # Cache for 5 minutes
    try:
        cache_data = [user.model_dump() for user in leaderboard]
        await redis_client.setex(cache_key, 300, json.dumps(cache_data, default=str))
    except Exception as e:
        print(f"Failed to cache leaderboard: {e}")
    
    return leaderboard


@router.post("/subscribe-channel")
async def subscribe_to_channel(
    channel_id: str,
    current_user: User = Depends(verify_token),
    session: AsyncSession = Depends(get_session)
):
    """Add a channel to user's subscribed channels list"""
    # Initialize subscribed_channels if None
    if current_user.subscribed_channels is None:
        current_user.subscribed_channels = []
    
    if channel_id not in current_user.subscribed_channels:
        current_user.subscribed_channels.append(channel_id)
        await session.commit()
    
    return {
        "message": "Channel added to subscriptions", 
        "subscribed_channels": current_user.subscribed_channels
    }

@router.delete("/subscribe-channel/{channel_id}")
async def unsubscribe_from_channel(
    channel_id: str,
    current_user: User = Depends(verify_token),
    session: AsyncSession = Depends(get_session)
):
    """Remove a channel from user's subscribed channels list"""
    # Initialize subscribed_channels if None
    if current_user.subscribed_channels is None:
        current_user.subscribed_channels = []
    
    if channel_id in current_user.subscribed_channels:
        current_user.subscribed_channels.remove(channel_id)
        
        # Track subscription fraud
        fraud_key = f"sub_fraud:{current_user.id}:{channel_id}"
        try:
            fraud_count = await redis_client.incr(fraud_key)
            await redis_client.expire(fraud_key, 86400)  # 24 hours
            
            if fraud_count >= 3:
                current_user.subscription_fraud_count += 1
                current_user.suspicious_activity_count += 1
                
                # If fraud count is high, suspend temporarily
                if current_user.subscription_fraud_count >= 3:
                    current_user.status = "suspended"
                    # Could also notify admin here
        except Exception as e:
            print(f"Redis error tracking subscription fraud: {e}")
        
        await session.commit()
    
    return {
        "message": "Channel removed from subscriptions", 
        "subscribed_channels": current_user.subscribed_channels
    }


@router.get("/subscriptions", response_model=List[str])
async def get_subscribed_channels(
    current_user: User = Depends(verify_token)
):
    """Get list of user's subscribed channels"""
    return current_user.subscribed_channels or []