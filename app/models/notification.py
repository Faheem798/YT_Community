# app/models/notification.py
from sqlmodel import SQLModel, Field, Column, JSON
from datetime import datetime
from typing import Optional, Dict, Any
from enum import Enum


class NotificationType(str, Enum):
    VIDEO_APPROVED = "video_approved"
    VIDEO_REJECTED = "video_rejected"
    POINTS_EARNED = "points_earned"
    POINTS_SPENT = "points_spent"
    NEW_FOLLOWER = "new_follower"
    NEW_MESSAGE = "new_message"
    VIDEO_MILESTONE = "video_milestone"
    ACCOUNT_WARNING = "account_warning"
    ACCOUNT_SUSPENDED = "account_suspended"
    SYSTEM_ANNOUNCEMENT = "system_announcement"
    DAILY_BONUS = "daily_bonus"
    ADMIN_MESSAGE = "admin_message"


class Notification(SQLModel, table=True):
    __tablename__ = "notifications"

    id: Optional[int] = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="users.id", index=True)

    type: NotificationType = Field(index=True)
    title: str = Field(max_length=200)
    message: str = Field(max_length=1000)

    is_read: bool = Field(default=False, index=True)
    read_at: Optional[datetime] = None

    action_url: Optional[str] = Field(default=None, max_length=500)

    # Renamed attribute → still maps to "metadata" column in DB
    extra_metadata: Optional[Dict[str, Any]] = Field(
        default=None, sa_column=Column("metadata", JSON)
    )

    created_at: datetime = Field(default_factory=datetime.utcnow)

    class Config:
        json_schema_extra = {
            "example": {
                "user_id": 1,
                "type": "video_approved",
                "title": "Video Approved",
                "message": "Your video has been approved!",
                "is_read": False,
                "action_url": "/dashboard/videos",
                "extra_metadata": {"video_id": 123},
            }
        }
