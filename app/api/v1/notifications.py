# app/api/v1/notifications.py
from fastapi import APIRouter, HTTPException, status, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import select, and_, desc, func
from typing import Optional
from datetime import datetime

from app.core.database import get_session
from app.core.security import verify_token
from app.models.user import User
from app.models.notification import Notification
from app.schemas.notification import (
    NotificationResponse,
    NotificationMarkRead,
    NotificationStats
)
from app.services.notification_service import NotificationService

router = APIRouter()


@router.get("/", response_model=list[NotificationResponse])
async def get_notifications(
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    filter: Optional[str] = Query(None, regex="^(all|unread|read)$"),
    current_user: User = Depends(verify_token),
    session: AsyncSession = Depends(get_session)
):
    """
    Get user's notifications with optional filtering
    
    - **filter**: 'all', 'unread', or 'read'
    - **skip**: Number of notifications to skip (pagination)
    - **limit**: Maximum number of notifications to return
    """
    query = select(Notification).where(Notification.user_id == current_user.id)
    
    # Apply filter
    if filter == "unread":
        query = query.where(Notification.is_read == False)
    elif filter == "read":
        query = query.where(Notification.is_read == True)
    
    # Order by creation date (newest first)
    query = query.order_by(desc(Notification.created_at))
    
    # Apply pagination
    query = query.offset(skip).limit(limit)
    
    result = await session.execute(query)
    notifications = result.scalars().all()
    
    return notifications


@router.get("/stats", response_model=NotificationStats)
async def get_notification_stats(
    current_user: User = Depends(verify_token),
    session: AsyncSession = Depends(get_session)
):
    """Get notification statistics for current user"""
    
    # Get total count
    total_result = await session.execute(
        select(func.count(Notification.id))
        .where(Notification.user_id == current_user.id)
    )
    total = total_result.scalar() or 0
    
    # Get unread count
    unread_result = await session.execute(
        select(func.count(Notification.id))
        .where(and_(
            Notification.user_id == current_user.id,
            Notification.is_read == False
        ))
    )
    unread = unread_result.scalar() or 0
    
    return NotificationStats(
        total=total,
        unread=unread,
        read=total - unread
    )


@router.get("/unread-count")
async def get_unread_count(
    current_user: User = Depends(verify_token),
    session: AsyncSession = Depends(get_session)
):
    """Get count of unread notifications (for badge/icon)"""
    unread_count = await NotificationService.get_unread_count(session, current_user.id)
    return {"unread_count": unread_count}


@router.post("/mark-read")
async def mark_notifications_as_read(
    data: NotificationMarkRead,
    current_user: User = Depends(verify_token),
    session: AsyncSession = Depends(get_session)
):
    """Mark specific notifications as read"""
    if not data.notification_ids:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No notification IDs provided"
        )
    
    marked_count = await NotificationService.mark_as_read(
        session,
        data.notification_ids,
        current_user.id
    )
    
    return {
        "message": f"Marked {marked_count} notification(s) as read",
        "marked_count": marked_count
    }


@router.post("/mark-all-read")
async def mark_all_notifications_as_read(
    current_user: User = Depends(verify_token),
    session: AsyncSession = Depends(get_session)
):
    """Mark all notifications as read for current user"""
    marked_count = await NotificationService.mark_all_as_read(session, current_user.id)
    
    return {
        "message": f"Marked {marked_count} notification(s) as read",
        "marked_count": marked_count
    }


@router.delete("/{notification_id}")
async def delete_notification(
    notification_id: int,
    current_user: User = Depends(verify_token),
    session: AsyncSession = Depends(get_session)
):
    """Delete a specific notification"""
    deleted = await NotificationService.delete_notification(
        session,
        notification_id,
        current_user.id
    )
    
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Notification not found"
        )
    
    return {"message": "Notification deleted successfully"}


@router.delete("/")
async def delete_all_read_notifications(
    current_user: User = Depends(verify_token),
    session: AsyncSession = Depends(get_session)
):
    """Delete all read notifications for current user"""
    result = await session.execute(
        select(Notification).where(
            and_(
                Notification.user_id == current_user.id,
                Notification.is_read == True
            )
        )
    )
    notifications = result.scalars().all()
    
    for notification in notifications:
        await session.delete(notification)
    
    await session.commit()
    
    return {
        "message": f"Deleted {len(notifications)} read notification(s)",
        "deleted_count": len(notifications)
    }


@router.get("/{notification_id}", response_model=NotificationResponse)
async def get_notification(
    notification_id: int,
    current_user: User = Depends(verify_token),
    session: AsyncSession = Depends(get_session)
):
    """Get a specific notification by ID"""
    result = await session.execute(
        select(Notification).where(
            and_(
                Notification.id == notification_id,
                Notification.user_id == current_user.id
            )
        )
    )
    notification = result.scalar_one_or_none()
    
    if not notification:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Notification not found"
        )
    
    # Mark as read if unread
    if not notification.is_read:
        notification.is_read = True
        notification.read_at = datetime.utcnow()
        await session.commit()
        await session.refresh(notification)
    
    return notification


# Admin-only endpoint to send system announcements
from app.core.security import require_admin

@router.post("/admin/announcement", dependencies=[Depends(require_admin)])
async def send_system_announcement(
    title: str,
    message: str,
    user_ids: Optional[list[int]] = None,
    admin_user: User = Depends(verify_token),
    session: AsyncSession = Depends(get_session)
):
    """
    Send system announcement to users (Admin only)
    
    - **title**: Announcement title
    - **message**: Announcement message
    - **user_ids**: Optional list of specific user IDs (if None, sends to all active users)
    """
    await NotificationService.notify_system_announcement(
        session=session,
        title=title,
        message=message,
        user_ids=user_ids
    )
    
    recipient_count = len(user_ids) if user_ids else "all active users"
    
    return {
        "message": f"Announcement sent to {recipient_count}",
        "title": title
    }


# Cleanup endpoint (should be called by cron job)
@router.post("/cleanup-old", dependencies=[Depends(require_admin)])
async def cleanup_old_notifications(
    days: int = Query(30, ge=7, le=365),
    admin_user: User = Depends(verify_token),
    session: AsyncSession = Depends(get_session)
):
    """
    Delete read notifications older than specified days (Admin only)
    
    Should be run periodically via cron job or Celery task
    """
    deleted_count = await NotificationService.delete_old_notifications(session, days)
    
    return {
        "message": f"Deleted {deleted_count} old notification(s)",
        "deleted_count": deleted_count,
        "older_than_days": days
    }

