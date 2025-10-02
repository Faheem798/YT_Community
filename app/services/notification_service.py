# app/services/notification_service.py
from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import select, and_, func
from datetime import datetime, timedelta
from typing import Optional, List, Dict, Any

from app.models.notification import Notification, NotificationType
from app.models.user import User
from app.models.video import Video


class NotificationService:
    """Service for creating and managing notifications"""
    
    @staticmethod
    async def create_notification(
        session: AsyncSession,
        user_id: int,
        notification_type: NotificationType,
        title: str,
        message: str,
        action_url: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None
    ) -> Notification:
        """Create a new notification"""
        notification = Notification(
            user_id=user_id,
            type=notification_type,
            title=title,
            message=message,
            action_url=action_url,
            metadata=metadata or {}
        )
        
        session.add(notification)
        await session.commit()
        await session.refresh(notification)
        
        return notification
    
    @staticmethod
    async def notify_video_approved(
        session: AsyncSession,
        user_id: int,
        video: Video
    ):
        """Notify user that their video was approved"""
        await NotificationService.create_notification(
            session=session,
            user_id=user_id,
            notification_type=NotificationType.VIDEO_APPROVED,
            title="Video Approved! 🎉",
            message=f'Your video "{video.title[:50]}..." has been approved and is now live!',
            action_url=f"/dashboard/videos/{video.id}",
            metadata={"video_id": video.id, "video_title": video.title}
        )
    
    @staticmethod
    async def notify_video_rejected(
        session: AsyncSession,
        user_id: int,
        video: Video,
        reason: Optional[str] = None
    ):
        """Notify user that their video was rejected"""
        message = f'Your video "{video.title[:50]}..." was not approved.'
        if reason:
            message += f" Reason: {reason}"
        
        await NotificationService.create_notification(
            session=session,
            user_id=user_id,
            notification_type=NotificationType.VIDEO_REJECTED,
            title="Video Not Approved",
            message=message,
            action_url=f"/dashboard/videos/{video.id}",
            metadata={"video_id": video.id, "reason": reason}
        )
    
    @staticmethod
    async def notify_points_earned(
        session: AsyncSession,
        user_id: int,
        points: int,
        reason: str,
        video_id: Optional[int] = None
    ):
        """Notify user they earned points"""
        await NotificationService.create_notification(
            session=session,
            user_id=user_id,
            notification_type=NotificationType.POINTS_EARNED,
            title=f"You Earned {points} Points! 💰",
            message=reason,
            action_url="/dashboard/points",
            metadata={"points": points, "video_id": video_id}
        )
    
    @staticmethod
    async def notify_points_spent(
        session: AsyncSession,
        user_id: int,
        points: int,
        reason: str,
        video_id: Optional[int] = None
    ):
        """Notify user they spent points"""
        await NotificationService.create_notification(
            session=session,
            user_id=user_id,
            notification_type=NotificationType.POINTS_SPENT,
            title=f"Spent {points} Points",
            message=reason,
            action_url="/dashboard/points",
            metadata={"points": points, "video_id": video_id}
        )
    
    @staticmethod
    async def notify_new_message(
        session: AsyncSession,
        user_id: int,
        sender_username: str,
        sender_id: int
    ):
        """Notify user of new message"""
        await NotificationService.create_notification(
            session=session,
            user_id=user_id,
            notification_type=NotificationType.NEW_MESSAGE,
            title="New Message 💬",
            message=f"You have a new message from {sender_username}",
            action_url=f"/messages/{sender_id}",
            metadata={"sender_id": sender_id, "sender_username": sender_username}
        )
    
    @staticmethod
    async def notify_video_milestone(
        session: AsyncSession,
        user_id: int,
        video: Video,
        milestone: str,
        value: int
    ):
        """Notify user of video milestone (100 views, 500 views, etc.)"""
        await NotificationService.create_notification(
            session=session,
            user_id=user_id,
            notification_type=NotificationType.VIDEO_MILESTONE,
            title=f"Video Milestone: {milestone}! 🎯",
            message=f'Your video "{video.title[:50]}..." reached {value} {milestone.lower()}!',
            action_url=f"/dashboard/videos/{video.id}",
            metadata={"video_id": video.id, "milestone": milestone, "value": value}
        )
    
    @staticmethod
    async def notify_account_warning(
        session: AsyncSession,
        user_id: int,
        reason: str
    ):
        """Notify user of account warning"""
        await NotificationService.create_notification(
            session=session,
            user_id=user_id,
            notification_type=NotificationType.ACCOUNT_WARNING,
            title="Account Warning ⚠️",
            message=f"Your account has received a warning: {reason}",
            action_url="/profile/settings",
            metadata={"reason": reason}
        )
    
    @staticmethod
    async def notify_account_suspended(
        session: AsyncSession,
        user_id: int,
        reason: str
    ):
        """Notify user of account suspension"""
        await NotificationService.create_notification(
            session=session,
            user_id=user_id,
            notification_type=NotificationType.ACCOUNT_SUSPENDED,
            title="Account Suspended 🚫",
            message=f"Your account has been suspended: {reason}",
            action_url="/support",
            metadata={"reason": reason}
        )
    
    @staticmethod
    async def notify_daily_bonus(
        session: AsyncSession,
        user_id: int,
        points: int,
        streak: int
    ):
        """Notify user of daily login bonus"""
        await NotificationService.create_notification(
            session=session,
            user_id=user_id,
            notification_type=NotificationType.DAILY_BONUS,
            title=f"Daily Bonus: {points} Points! 🎁",
            message=f"You earned {points} points for your {streak}-day login streak!",
            action_url="/dashboard",
            metadata={"points": points, "streak": streak}
        )
    
    @staticmethod
    async def notify_system_announcement(
        session: AsyncSession,
        title: str,
        message: str,
        user_ids: Optional[List[int]] = None
    ):
        """Send system announcement to users"""
        if user_ids is None:
            # Get all active users
            result = await session.execute(
                select(User.id).where(User.status == "active")
            )
            user_ids = [row[0] for row in result.all()]
        
        # Create notifications for all users
        notifications = [
            Notification(
                user_id=user_id,
                type=NotificationType.SYSTEM_ANNOUNCEMENT,
                title=title,
                message=message,
                action_url=None,
                metadata={}
            )
            for user_id in user_ids
        ]
        
        session.add_all(notifications)
        await session.commit()
    
    @staticmethod
    async def get_unread_count(session: AsyncSession, user_id: int) -> int:
        """Get count of unread notifications for user"""
        result = await session.execute(
            select(func.count(Notification.id))
            .where(and_(
                Notification.user_id == user_id,
                Notification.is_read == False
            ))
        )
        return result.scalar() or 0
    
    @staticmethod
    async def mark_as_read(
        session: AsyncSession,
        notification_ids: List[int],
        user_id: int
    ) -> int:
        """Mark notifications as read"""
        result = await session.execute(
            select(Notification).where(
                and_(
                    Notification.id.in_(notification_ids),
                    Notification.user_id == user_id,
                    Notification.is_read == False
                )
            )
        )
        notifications = result.scalars().all()
        
        for notification in notifications:
            notification.is_read = True
            notification.read_at = datetime.utcnow()
        
        await session.commit()
        return len(notifications)
    
    @staticmethod
    async def mark_all_as_read(session: AsyncSession, user_id: int) -> int:
        """Mark all notifications as read for user"""
        result = await session.execute(
            select(Notification).where(
                and_(
                    Notification.user_id == user_id,
                    Notification.is_read == False
                )
            )
        )
        notifications = result.scalars().all()
        
        for notification in notifications:
            notification.is_read = True
            notification.read_at = datetime.utcnow()
        
        await session.commit()
        return len(notifications)
    
    @staticmethod
    async def delete_notification(
        session: AsyncSession,
        notification_id: int,
        user_id: int
    ) -> bool:
        """Delete a notification"""
        result = await session.execute(
            select(Notification).where(
                and_(
                    Notification.id == notification_id,
                    Notification.user_id == user_id
                )
            )
        )
        notification = result.scalar_one_or_none()
        
        if notification:
            await session.delete(notification)
            await session.commit()
            return True
        return False
    
    @staticmethod
    async def delete_old_notifications(
        session: AsyncSession,
        days: int = 30
    ) -> int:
        """Delete read notifications older than specified days"""
        cutoff_date = datetime.utcnow() - timedelta(days=days)
        
        result = await session.execute(
            select(Notification).where(
                and_(
                    Notification.is_read == True,
                    Notification.created_at < cutoff_date
                )
            )
        )
        notifications = result.scalars().all()
        
        for notification in notifications:
            await session.delete(notification)
        
        await session.commit()
        return len(notifications)