# app/models/message.py - Database models only
from sqlmodel import SQLModel, Field, Relationship
from typing import Optional, List
from datetime import datetime, timedelta
from enum import Enum
from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from app.models.user import User
class MessageType(str, Enum):
    TEXT = "text"
    IMAGE = "image"
    EMOJI = "emoji"

class Message(SQLModel, table=True):
    __tablename__ = "messages"
    
    id: Optional[int] = Field(default=None, primary_key=True)
    sender_id: int = Field(foreign_key="users.id")
    receiver_id: int = Field(foreign_key="users.id")
    
    content: str
    message_type: MessageType = Field(default=MessageType.TEXT)
    
    # For images
    image_url: Optional[str] = None
    image_public_id: Optional[str] = None  # Cloudinary public ID
    
    # Status
    is_read: bool = Field(default=False)
    is_deleted_by_sender: bool = Field(default=False)
    is_deleted_by_receiver: bool = Field(default=False)
    
    # Auto-deletion for images (3 days)
    expires_at: Optional[datetime] = None
    
    created_at: datetime = Field(default_factory=datetime.utcnow)
    read_at: Optional[datetime] = None
    
    # Relationships
    sender: "User" = Relationship(back_populates="sent_messages", sa_relationship_kwargs={"foreign_keys": "Message.sender_id"})
    receiver: "User" = Relationship(back_populates="received_messages", sa_relationship_kwargs={"foreign_keys": "Message.receiver_id"})

    def __init__(self, **data):
        super().__init__(**data)
        # Set expiration for image messages
        if self.message_type == MessageType.IMAGE:
            self.expires_at = datetime.utcnow() + timedelta(days=3)

class Conversation(SQLModel, table=True):
    __tablename__ = "conversations"
    
    id: Optional[int] = Field(default=None, primary_key=True)
    user1_id: int = Field(foreign_key="users.id")
    user2_id: int = Field(foreign_key="users.id")
    
    last_message_id: Optional[int] = Field(default=None, foreign_key="messages.id")
    last_message_at: datetime = Field(default_factory=datetime.utcnow)
    
    # Unread counts
    unread_count_user1: int = Field(default=0)
    unread_count_user2: int = Field(default=0)
    
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)