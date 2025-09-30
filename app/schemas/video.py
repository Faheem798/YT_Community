# app/schemas/video.py - Pydantic models for API
from pydantic import BaseModel, Field, HttpUrl
from typing import Optional, List
from datetime import datetime
from enum import Enum
from app.models.video import VideoStatus, ViewingMode
from app.schemas.user import UserPublicProfile

class InteractionType(str, Enum):
    VIEW = "view"
    LIKE = "like"
    COMMENT = "comment"
    SUBSCRIBE = "subscribe"

# Request schemas
class VideoCreate(BaseModel):
    youtube_url: str
    categories: List[str] = Field(..., max_items=5)
    points_to_spend: int = Field(..., gt=0)
    custom_queries: List[str] = Field(..., min_items=1, max_items=5)
    require_view: bool = True
    require_like: bool = True
    require_comment: bool = True
    require_subscribe: bool = True
    randomize_requirements: bool = False

class VideoUpdate(BaseModel):
    categories: Optional[List[str]] = Field(None, max_items=5)
    points_to_spend: Optional[int] = Field(None, gt=0)
    custom_queries: Optional[List[str]] = Field(None, min_items=1, max_items=5)

class AdminVideoUpdate(BaseModel):
    status: Optional[VideoStatus] = None
    admin_notes: Optional[str] = None
    view_percentage: Optional[int] = Field(None, ge=0, le=100)
    like_percentage: Optional[int] = Field(None, ge=0, le=100)
    comment_percentage: Optional[int] = Field(None, ge=0, le=100)
    subscribe_percentage: Optional[int] = Field(None, ge=0, le=100)
    embed_percentage: Optional[int] = Field(None, ge=0, le=100)
    direct_link_percentage: Optional[int] = Field(None, ge=0, le=100)
    copy_text_percentage: Optional[int] = Field(None, ge=0, le=100)

class VideoInteraction(BaseModel):
    watch_time_seconds: int = Field(..., ge=0)
    interactions_completed: List[InteractionType] = Field(default_factory=list)

class VideoVote(BaseModel):
    upvote: bool

class CommentCreate(BaseModel):
    content: str = Field(..., min_length=1, max_length=1000)
    parent_id: Optional[int] = None

# Response schemas
class VideoResponse(BaseModel):
    id: int
    youtube_video_id: str
    youtube_url: str
    title: str
    thumbnail_url: str
    duration: Optional[int] = None
    channel_name: str
    categories: List[str]
    points_to_spend: int
    status: VideoStatus
    total_views: int
    total_likes: int
    total_comments: int
    total_subscribes: int
    upvotes: int
    downvotes: int
    created_at: datetime
    author: Optional[UserPublicProfile] = None

    class Config:
        from_attributes = True

class VideoDetailResponse(VideoResponse):
    description: Optional[str] = None
    custom_queries: List[str]
    require_view: bool
    require_like: bool
    require_comment: bool
    require_subscribe: bool

    class Config:
        from_attributes = True

class VideoWatchSession(BaseModel):
    video_id: int
    viewing_mode: str  # "embed", "direct_link", "copy_text"
    required_interactions: List[str]
    query_text: Optional[str] = None  # For copy_text mode
    embed_url: Optional[str] = None  # For embed mode

class VideoAnalytics(BaseModel):
    video_info: dict
    engagement_stats: dict
    viewing_modes: dict
    economics: dict

class CommentResponse(BaseModel):
    id: int
    content: str
    parent_id: Optional[int] = None
    created_at: datetime
    user: UserPublicProfile
    replies: Optional[List["CommentResponse"]] = []
    reply_count: int = 0

    class Config:
        from_attributes = True

class VideoListResponse(BaseModel):
    videos: List[VideoResponse]
    total: int
    skip: int
    limit: int

class CategoriesResponse(BaseModel):
    categories: List[str]

# Update forward references
CommentResponse.model_rebuild()