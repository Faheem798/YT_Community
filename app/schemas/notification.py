# app/schemas/notification.py
from pydantic import BaseModel, Field
from datetime import datetime
from typing import Optional, Dict, Any
from app.models.notification import NotificationType


class NotificationResponse(BaseModel):
    id: int
    user_id: int
    type: NotificationType
    title: str
    message: str
    is_read: bool
    read_at: Optional[datetime]
    action_url: Optional[str]
    extra_metadata: Optional[Dict[str, Any]]  # instead of metadata
    created_at: datetime
    
    class Config:
        from_attributes = True


class NotificationCreate(BaseModel):
    user_id: int
    type: NotificationType
    title: str = Field(max_length=200)
    message: str = Field(max_length=1000)
    action_url: Optional[str] = None
    extra_metadata: Optional[Dict[str, Any]]  # instead of metadata


class NotificationMarkRead(BaseModel):
    notification_ids: list[int]


class NotificationStats(BaseModel):
    total: int
    unread: int
    read: int