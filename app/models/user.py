# app/models/user.py - Database models only
from sqlmodel import SQLModel, Field, Relationship, Column, String, DateTime, Text, JSON
from typing import Optional, List, Dict, Any
from datetime import datetime
from enum import Enum
import uuid
from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from app.models.video import Video, PointTransaction, VideoView
    from app.models.message import Message
class UserRole(str, Enum):
    USER = "user"
    ADMIN = "admin"
    MODERATOR = "moderator"

class UserStatus(str, Enum):
    ACTIVE = "active"
    SUSPENDED = "suspended"
    BANNED = "banned"
    PENDING = "pending"

class User(SQLModel, table=True):
    __tablename__ = "users"
    
    id: Optional[int] = Field(default=None, primary_key=True)
    username: str = Field(index=True, unique=True)
    email: str = Field(index=True, unique=True)
    password_hash: str
    role: UserRole = Field(default=UserRole.USER)
    status: UserStatus = Field(default=UserStatus.ACTIVE)
    
    # Profile info
    display_name: Optional[str] = None
    bio: Optional[str] = None
    avatar_url: Optional[str] = None
    
    # YouTube Channel
    youtube_channel_url: Optional[str] = None
    youtube_channel_id: Optional[str] = None
    youtube_channel_name: Optional[str] = None
    youtube_channel_logo: Optional[str] = None
    youtube_api_key: Optional[str] = None
    
    # Points & Stats
    total_points: int = Field(default=100)  # Starting points
    points_earned: int = Field(default=0)
    points_spent: int = Field(default=0)
    
    # Preferences
    preferred_categories: List[str] = Field(default_factory=list, sa_column=Column(JSON))
    subscribed_channels: List[str] = Field(default_factory=list, sa_column=Column(JSON))
    
    # Authentication & Security
    email_verified: bool = Field(default=False)
    email_verification_token: Optional[str] = None
    password_reset_token: Optional[str] = None
    password_reset_expires: Optional[datetime] = None
    two_factor_secret: Optional[str] = None
    two_factor_enabled: bool = Field(default=False)
    
    # Tracking
    last_login: Optional[datetime] = None
    last_activity: Optional[datetime] = None
    login_streak: int = Field(default=0)
    last_daily_bonus: Optional[datetime] = None
    ip_address: Optional[str] = None
    device_fingerprint: Optional[str] = None
    
    # Fraud detection
    suspicious_activity_count: int = Field(default=0)
    subscription_fraud_count: int = Field(default=0)  # Track sub/unsub fraud
    
    # Timestamps
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: Optional[datetime] = Field(default_factory=datetime.utcnow)
    
    # Relationships
    videos: List["Video"] = Relationship(back_populates="author")
    point_transactions: List["PointTransaction"] = Relationship(back_populates="user")
    video_views: List["VideoView"] = Relationship(back_populates="user")
    sent_messages: List["Message"] = Relationship(back_populates="sender", sa_relationship_kwargs={"foreign_keys": "Message.sender_id"})
    received_messages: List["Message"] = Relationship(back_populates="receiver", sa_relationship_kwargs={"foreign_keys": "Message.receiver_id"})

class RefreshToken(SQLModel, table=True):
    __tablename__ = "refresh_tokens"
    
    id: Optional[int] = Field(default=None, primary_key=True)
    token: str = Field(index=True, unique=True)
    user_id: int = Field(foreign_key="users.id")
    expires_at: datetime
    created_at: datetime = Field(default_factory=datetime.utcnow)
    revoked: bool = Field(default=False)