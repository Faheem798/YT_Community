# app/schemas/message.py - Pydantic models for API
from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime
from app.models.message import MessageType

# Request schemas
class MessageCreate(BaseModel):
    receiver_id: int
    content: str = Field(..., min_length=1, max_length=2000)
    message_type: MessageType = MessageType.TEXT

class ImageMessageCreate(BaseModel):
    receiver_id: int

# Response schemas
class MessageResponse(BaseModel):
    id: int
    sender_id: int
    receiver_id: int
    content: str
    message_type: MessageType
    image_url: Optional[str] = None
    is_read: bool
    created_at: datetime
    expires_at: Optional[datetime] = None

    class Config:
        from_attributes = True

class ConversationResponse(BaseModel):
    id: int
    other_user_id: int
    other_user_username: str
    other_user_avatar: Optional[str] = None
    last_message: Optional[str] = None
    last_message_at: datetime
    unread_count: int

    class Config:
        from_attributes = True

class ConversationListResponse(BaseModel):
    conversations: List[ConversationResponse]
    total: int
    skip: int
    limit: int

class MessageListResponse(BaseModel):
    messages: List[MessageResponse]
    total: int
    skip: int
    limit: int

class UnreadCountResponse(BaseModel):
    unread_count: int