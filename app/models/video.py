# app/models/video.py - Database models only
from sqlmodel import SQLModel, Field, Relationship, Column, String, DateTime, Text, JSON
from typing import Optional, List, Dict, Any
from datetime import datetime
from enum import Enum
from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from app.models.user import User
    from app.models.video import Video, VideoView

class VideoStatus(str, Enum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    PAUSED = "paused"

class ViewingMode(str, Enum):
    EMBED = "embed"  # Watch embedded video
    DIRECT_LINK = "direct_link"  # Click YouTube link
    COPY_TEXT = "copy_text"  # Copy video info

class Video(SQLModel, table=True):
    __tablename__ = "videos"
    
    id: Optional[int] = Field(default=None, primary_key=True)
    
    # YouTube Info
    youtube_video_id: str = Field(index=True)
    youtube_url: str
    title: str
    description: Optional[str] = None
    thumbnail_url: str
    duration: Optional[int] = None  # in seconds
    channel_id: str
    channel_name: str
    channel_thumbnail: Optional[str] = None
    
    # Platform Info
    author_id: int = Field(foreign_key="users.id")
    categories: List[str] = Field(default_factory=list, sa_column=Column(JSON))
    points_to_spend: int = Field(default=0)
    custom_queries: List[str] = Field(default_factory=list, sa_column=Column(JSON))  # Up to 5 queries
    
    # Interaction Requirements
    require_view: bool = Field(default=True)
    require_like: bool = Field(default=True) 
    require_comment: bool = Field(default=True)
    require_subscribe: bool = Field(default=True)
    randomize_requirements: bool = Field(default=False)
    
    # Admin Controls
    status: VideoStatus = Field(default=VideoStatus.PENDING)
    admin_notes: Optional[str] = None
    
    # Engagement percentages (set by admin)
    view_percentage: int = Field(default=100)  # % of users who can get points for viewing
    like_percentage: int = Field(default=100)
    comment_percentage: int = Field(default=100)
    subscribe_percentage: int = Field(default=100)
    
    # Viewing mode distribution (set by admin)
    embed_percentage: int = Field(default=70)  # % who can watch embedded
    direct_link_percentage: int = Field(default=20)  # % who must click link
    copy_text_percentage: int = Field(default=10)  # % who must copy text
    
    # Stats
    total_views: int = Field(default=0)
    total_likes: int = Field(default=0)
    total_comments: int = Field(default=0)
    total_subscribes: int = Field(default=0)
    total_points_distributed: int = Field(default=0)
    
    # Engagement tracking
    upvotes: int = Field(default=0)
    downvotes: int = Field(default=0)
    
    # Metadata
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: Optional[datetime] = Field(default_factory=datetime.utcnow)
    approved_at: Optional[datetime] = None
    
    # Relationships
    author: "User" = Relationship(back_populates="videos")
    video_views: List["VideoView"] = Relationship(back_populates="video")
    comments: List["VideoComment"] = Relationship(back_populates="video")

class VideoView(SQLModel, table=True):
    __tablename__ = "video_views"
    
    id: Optional[int] = Field(default=None, primary_key=True)
    video_id: int = Field(foreign_key="videos.id")
    user_id: int = Field(foreign_key="users.id")
    
    # Viewing details
    viewing_mode: ViewingMode
    watch_time_seconds: int = Field(default=0)
    watch_percentage: float = Field(default=0.0)
    
    # Interactions completed
    viewed: bool = Field(default=False)
    liked: bool = Field(default=False)
    commented: bool = Field(default=False)
    subscribed: bool = Field(default=False)
    
    # Points earned
    points_earned: int = Field(default=0)
    
    # Tracking
    ip_address: Optional[str] = None
    user_agent: Optional[str] = None
    started_at: datetime = Field(default_factory=datetime.utcnow)
    completed_at: Optional[datetime] = None
    
    # Relationships
    video: "Video" = Relationship(back_populates="video_views")
    user: "User" = Relationship(back_populates="video_views")

class VideoComment(SQLModel, table=True):
    __tablename__ = "video_comments"
    
    id: Optional[int] = Field(default=None, primary_key=True)
    video_id: int = Field(foreign_key="videos.id")
    user_id: int = Field(foreign_key="users.id")
    content: str
    parent_id: Optional[int] = Field(default=None, foreign_key="video_comments.id")
    
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: Optional[datetime] = Field(default_factory=datetime.utcnow)
    
    # Relationships
    video: Video = Relationship(back_populates="comments")
    replies: List["VideoComment"] = Relationship(back_populates="parent")
    parent: Optional["VideoComment"] = Relationship(back_populates="replies", sa_relationship_kwargs={"remote_side": "VideoComment.id"})

class PointTransaction(SQLModel, table=True):
    __tablename__ = "point_transactions"
    
    id: Optional[int] = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="users.id")
    amount: int  # Positive for earning, negative for spending
    transaction_type: str  # "view", "like", "comment", "subscribe", "daily_bonus", "admin_grant", "video_post"
    description: str
    
    # Related entities
    video_id: Optional[int] = Field(default=None, foreign_key="videos.id")
    video_view_id: Optional[int] = Field(default=None, foreign_key="video_views.id")
    
    created_at: datetime = Field(default_factory=datetime.utcnow)
    
    # Relationships
    user: "User" = Relationship(back_populates="point_transactions")