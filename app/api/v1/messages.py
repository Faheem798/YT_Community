# app/api/v1/messages.py
from fastapi import APIRouter, HTTPException, status, Depends, Query, UploadFile, File
from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import select, and_, or_, desc
from typing import List, Optional
from datetime import datetime
import cloudinary
import cloudinary.uploader

from app.core.database import get_session
from app.core.security import verify_token
from app.core.config import settings
from app.models.user import User
from app.models.message import Message, Conversation, MessageType
from app.schemas.message import MessageCreate, MessageResponse, ConversationResponse

router = APIRouter()

# Configure Cloudinary
cloudinary.config(
    cloud_name=settings.CLOUDINARY_CLOUD_NAME,
    api_key=settings.CLOUDINARY_API_KEY,
    api_secret=settings.CLOUDINARY_API_SECRET
)

@router.get("/conversations", response_model=List[ConversationResponse])
async def get_conversations(
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    current_user: User = Depends(verify_token),
    session: AsyncSession = Depends(get_session)
):
    """Get user's conversations with last message info"""
    
    # Get conversations where user is participant
    conversations_result = await session.execute(
        select(Conversation).where(
            or_(
                Conversation.user1_id == current_user.id,
                Conversation.user2_id == current_user.id
            )
        ).order_by(desc(Conversation.last_message_at)).offset(skip).limit(limit)
    )
    conversations = conversations_result.scalars().all()
    
    conversations_data = []
    for conv in conversations:
        # Determine the other user
        other_user_id = conv.user2_id if conv.user1_id == current_user.id else conv.user1_id
        
        # Get other user info
        other_user_result = await session.execute(select(User).where(User.id == other_user_id))
        other_user = other_user_result.scalar_one_or_none()
        
        if not other_user:
            continue
        
        # Get last message
        last_message = None
        if conv.last_message_id:
            last_message_result = await session.execute(
                select(Message).where(Message.id == conv.last_message_id)
            )
            last_message_obj = last_message_result.scalar_one_or_none()
            if last_message_obj:
                last_message = (
                    last_message_obj.content[:50] + "..." 
                    if len(last_message_obj.content) > 50 
                    else last_message_obj.content
                )
        
        # Get unread count for current user
        unread_count = (
            conv.unread_count_user1 if conv.user1_id == current_user.id 
            else conv.unread_count_user2
        )
        
        conversations_data.append(ConversationResponse(
            id=conv.id,
            other_user_id=other_user.id,
            other_user_username=other_user.username,
            other_user_avatar=other_user.avatar_url,
            last_message=last_message,
            last_message_at=conv.last_message_at,
            unread_count=unread_count
        ))
    
    return conversations_data

@router.get("/conversations/{conversation_id}/messages", response_model=List[MessageResponse])
async def get_conversation_messages(
    conversation_id: int,
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    current_user: User = Depends(verify_token),
    session: AsyncSession = Depends(get_session)
):
    """Get messages in a conversation"""
    
    # Check if user is part of the conversation
    conv_result = await session.execute(
        select(Conversation).where(
            and_(
                Conversation.id == conversation_id,
                or_(
                    Conversation.user1_id == current_user.id,
                    Conversation.user2_id == current_user.id
                )
            )
        )
    )
    conversation = conv_result.scalar_one_or_none()
    
    if not conversation:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Conversation not found"
        )
    
    # Get messages with proper filtering for deleted messages
    messages_result = await session.execute(
        select(Message).where(
            and_(
                or_(
                    and_(
                        Message.sender_id == conversation.user1_id,
                        Message.receiver_id == conversation.user2_id
                    ),
                    and_(
                        Message.sender_id == conversation.user2_id,
                        Message.receiver_id == conversation.user1_id
                    )
                ),
                # Don't show deleted messages
                or_(
                    and_(
                        Message.sender_id == current_user.id,
                        Message.is_deleted_by_sender == False
                    ),
                    and_(
                        Message.receiver_id == current_user.id,
                        Message.is_deleted_by_receiver == False
                    )
                )
            )
        ).order_by(desc(Message.created_at)).offset(skip).limit(limit)
    )
    messages = list(reversed(messages_result.scalars().all()))  # Reverse to show oldest first
    
    # Mark messages as read
    unread_messages_result = await session.execute(
        select(Message).where(
            and_(
                Message.receiver_id == current_user.id,
                Message.is_read == False,
                or_(
                    and_(
                        Message.sender_id == conversation.user1_id,
                        Message.receiver_id == conversation.user2_id
                    ),
                    and_(
                        Message.sender_id == conversation.user2_id,
                        Message.receiver_id == conversation.user1_id
                    )
                )
            )
        )
    )
    unread_messages = unread_messages_result.scalars().all()
    
    for msg in unread_messages:
        msg.is_read = True
        msg.read_at = datetime.utcnow()
    
    # Reset unread count
    if conversation.user1_id == current_user.id:
        conversation.unread_count_user1 = 0
    else:
        conversation.unread_count_user2 = 0
    
    await session.commit()
    
    return [
        MessageResponse(
            id=msg.id,
            sender_id=msg.sender_id,
            receiver_id=msg.receiver_id,
            content=msg.content,
            message_type=msg.message_type,
            image_url=msg.image_url,
            is_read=msg.is_read,
            created_at=msg.created_at,
            expires_at=msg.expires_at
        ) for msg in messages
    ]

@router.post("/send", response_model=MessageResponse, status_code=status.HTTP_201_CREATED)
async def send_message(
    message_data: MessageCreate,
    current_user: User = Depends(verify_token),
    session: AsyncSession = Depends(get_session)
):
    """Send a text or emoji message"""
    
    # Check if receiver exists
    receiver_result = await session.execute(select(User).where(User.id == message_data.receiver_id))
    receiver = receiver_result.scalar_one_or_none()
    
    if not receiver:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Receiver not found"
        )
    
    if receiver.id == current_user.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot send message to yourself"
        )
    
    # Create message
    message = Message(
        sender_id=current_user.id,
        receiver_id=message_data.receiver_id,
        content=message_data.content,
        message_type=message_data.message_type
    )
    
    session.add(message)
    await session.commit()
    await session.refresh(message)
    
    # Update or create conversation
    await update_conversation(current_user.id, message_data.receiver_id, message.id, session)
    
    # Send notification to receiver - ADD THIS SECTION
    from app.services.notification_service import NotificationService
    await NotificationService.notify_new_message(
        session=session,
        user_id=message_data.receiver_id,
        sender_username=current_user.username,
        sender_id=current_user.id
    )
    
    return MessageResponse(
        id=message.id,
        sender_id=message.sender_id,
        receiver_id=message.receiver_id,
        content=message.content,
        message_type=message.message_type,
        image_url=message.image_url,
        is_read=message.is_read,
        created_at=message.created_at,
        expires_at=message.expires_at
    )

@router.post("/send-image", response_model=MessageResponse, status_code=status.HTTP_201_CREATED)
async def send_image_message(
    receiver_id: int,
    image: UploadFile = File(...),
    current_user: User = Depends(verify_token),
    session: AsyncSession = Depends(get_session)
):
    """Send an image message"""
    
    # Check if receiver exists
    receiver_result = await session.execute(select(User).where(User.id == receiver_id))
    receiver = receiver_result.scalar_one_or_none()
    
    if not receiver:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Receiver not found"
        )
    
    if receiver.id == current_user.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot send message to yourself"
        )
    
    # Validate image file
    if not image.content_type or not image.content_type.startswith('image/'):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="File must be an image"
        )
    
    # Check file size (max 10MB)
    if image.size and image.size > 10 * 1024 * 1024:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Image too large. Maximum size is 10MB"
        )
    
    try:
        # Upload to Cloudinary
        upload_result = cloudinary.uploader.upload(
            image.file,
            folder="messages",
            resource_type="image",
            quality="auto:good",
            fetch_format="auto"
        )
        
        # Create message
        message = Message(
            sender_id=current_user.id,
            receiver_id=receiver_id,
            content=f"Image: {image.filename}",
            message_type=MessageType.IMAGE,
            image_url=upload_result['secure_url'],
            image_public_id=upload_result['public_id']
        )
        
        session.add(message)
        await session.commit()
        await session.refresh(message)
        
        # Update or create conversation
        await update_conversation(current_user.id, receiver_id, message.id, session)
        
        return MessageResponse(
            id=message.id,
            sender_id=message.sender_id,
            receiver_id=message.receiver_id,
            content=message.content,
            message_type=message.message_type,
            image_url=message.image_url,
            is_read=message.is_read,
            created_at=message.created_at,
            expires_at=message.expires_at
        )
        
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to upload image: {str(e)}"
        )

@router.delete("/messages/{message_id}")
async def delete_message(
    message_id: int,
    current_user: User = Depends(verify_token),
    session: AsyncSession = Depends(get_session)
):
    """Delete a message (soft delete)"""
    
    message_result = await session.execute(select(Message).where(Message.id == message_id))
    message = message_result.scalar_one_or_none()
    
    if not message:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Message not found"
        )
    
    # Check if user can delete this message
    if message.sender_id != current_user.id and message.receiver_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You can only delete your own messages or messages sent to you"
        )
    
    # Soft delete based on user role
    if message.sender_id == current_user.id:
        message.is_deleted_by_sender = True
    else:
        message.is_deleted_by_receiver = True
    
    await session.commit()
    
    return {"message": "Message deleted successfully"}

@router.get("/unread-count")
async def get_unread_count(
    current_user: User = Depends(verify_token),
    session: AsyncSession = Depends(get_session)
):
    """Get total unread message count for user"""
    
    unread_result = await session.execute(
        select(Conversation).where(
            or_(
                and_(Conversation.user1_id == current_user.id, Conversation.unread_count_user1 > 0),
                and_(Conversation.user2_id == current_user.id, Conversation.unread_count_user2 > 0)
            )
        )
    )
    conversations = unread_result.scalars().all()
    
    total_unread = sum(
        conv.unread_count_user1 if conv.user1_id == current_user.id else conv.unread_count_user2
        for conv in conversations
    )
    
    return {"unread_count": total_unread}

async def update_conversation(user1_id: int, user2_id: int, message_id: int, session: AsyncSession):
    """Update or create conversation record"""
    
    # Ensure user1_id is always the smaller ID for consistency
    if user1_id > user2_id:
        user1_id, user2_id = user2_id, user1_id
    
    # Check if conversation exists
    conv_result = await session.execute(
        select(Conversation).where(
            and_(
                Conversation.user1_id == user1_id,
                Conversation.user2_id == user2_id
            )
        )
    )
    conversation = conv_result.scalar_one_or_none()
    
    if conversation:
        # Update existing conversation
        conversation.last_message_id = message_id
        conversation.last_message_at = datetime.utcnow()
        conversation.updated_at = datetime.utcnow()
        
        # Increment unread count for receiver
        message_result = await session.execute(select(Message).where(Message.id == message_id))
        message = message_result.scalar_one_or_none()
        if message:
            if message.receiver_id == user1_id:
                conversation.unread_count_user1 += 1
            else:
                conversation.unread_count_user2 += 1
    else:
        # Create new conversation
        message_result = await session.execute(select(Message).where(Message.id == message_id))
        message = message_result.scalar_one_or_none()
        unread_count_user1 = 1 if message and message.receiver_id == user1_id else 0
        unread_count_user2 = 1 if message and message.receiver_id == user2_id else 0
        
        conversation = Conversation(
            user1_id=user1_id,
            user2_id=user2_id,
            last_message_id=message_id,
            last_message_at=datetime.utcnow(),
            unread_count_user1=unread_count_user1,
            unread_count_user2=unread_count_user2
        )
        session.add(conversation)
    
    await session.commit()

# Background task to clean up expired images
@router.post("/cleanup-expired-images")
async def cleanup_expired_images(
    session: AsyncSession = Depends(get_session)
):
    """Clean up expired image messages (run via cron job)"""
    
    # Find expired image messages
    expired_result = await session.execute(
        select(Message).where(
            and_(
                Message.message_type == MessageType.IMAGE,
                Message.expires_at < datetime.utcnow(),
                Message.image_public_id.is_not(None)
            )
        )
    )
    expired_messages = expired_result.scalars().all()
    
    deleted_count = 0
    for message in expired_messages:
        try:
            # Delete from Cloudinary
            if message.image_public_id:
                cloudinary.uploader.destroy(message.image_public_id)
            
            # Clear image data from message
            message.image_url = None
            message.image_public_id = None
            message.content = "[Image expired]"
            
            deleted_count += 1
            
        except Exception as e:
            print(f"Error deleting expired image {message.image_public_id}: {e}")
    
    await session.commit()
    
    return {"message": f"Cleaned up {deleted_count} expired images"}