# app/schemas/user.py - Pydantic models for API
from pydantic import BaseModel, Field, EmailStr
from typing import Optional, List
from datetime import datetime
from app.models.user import UserRole, UserStatus

# Request schemas
class UserCreate(BaseModel):
    username: str = Field(..., min_length=3, max_length=50)
    email: EmailStr
    password: str = Field(..., min_length=8)

class UserLogin(BaseModel):
    email: EmailStr
    password: str

class UserUpdate(BaseModel):
    display_name: Optional[str] = Field(None, max_length=100)
    bio: Optional[str] = Field(None, max_length=500)
    preferred_categories: Optional[List[str]] = None
    youtube_channel_url: Optional[str] = None
    youtube_api_key: Optional[str] = None

class PasswordReset(BaseModel):
    email: EmailStr

class PasswordResetConfirm(BaseModel):
    token: str
    new_password: str = Field(..., min_length=8)

# Response schemas
class UserPublicProfile(BaseModel):
    id: int
    username: str
    display_name: Optional[str] = None
    bio: Optional[str] = None
    avatar_url: Optional[str] = None
    youtube_channel_name: Optional[str] = None
    youtube_channel_logo: Optional[str] = None
    total_points: int
    created_at: datetime

    class Config:
        from_attributes = True

class UserResponse(BaseModel):
    id: int
    username: str
    email: str
    display_name: Optional[str] = None
    bio: Optional[str] = None
    avatar_url: Optional[str] = None
    youtube_channel_name: Optional[str] = None
    youtube_channel_logo: Optional[str] = None
    youtube_channel_url: Optional[str] = None
    youtube_api_key: Optional[str] = None
    total_points: int
    points_earned: int
    points_spent: int
    preferred_categories: List[str]
    subscribed_channels: List[str]
    email_verified: bool
    role: UserRole
    status: UserStatus
    login_streak: int
    last_login: Optional[datetime] = None
    created_at: datetime

    class Config:
        from_attributes = True

class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int

class UserStats(BaseModel):
    total_points: int
    points_earned: int
    points_spent: int
    videos_submitted: int
    videos_watched: int
    login_streak: int
    member_since: datetime