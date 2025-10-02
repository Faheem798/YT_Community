# app/api/v1/admin.py
from fastapi import APIRouter, HTTPException, status, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import select, and_, or_, desc, asc, func
from typing import List, Optional
from sqlalchemy import or_, case
from datetime import datetime, timedelta
from sqlalchemy import cast, String
import json

from app.core.database import get_session
from app.core.security import require_admin
from app.models.user import User, UserStatus
from app.models.video import Video, VideoStatus, PointTransaction
from app.schemas.video import AdminVideoUpdate
from app.services.email_service import send_account_suspension_email

router = APIRouter()

@router.get("/dashboard")
async def get_admin_dashboard(
    admin_user: User = Depends(require_admin),
    session: AsyncSession = Depends(get_session)
):
    """Get comprehensive admin dashboard statistics"""
    
    # User statistics
    user_stats_query = select(
        func.count(User.id).label("total_users"),
        func.sum(case((User.status == "active", 1), else_=0)).label("active_users"),
        func.sum(case((User.status == "suspended", 1), else_=0)).label("suspended_users"),
        func.sum(case((User.status == "banned", 1), else_=0)).label("banned_users"),
        func.sum(case((User.email_verified == True, 1), else_=0)).label("verified_users")
    )
    user_stats_result = await session.execute(user_stats_query)
    user_stats = user_stats_result.one()  # Use one() for single row aggregates
    
    # Video statistics
    video_stats_query = select(
        func.count(Video.id).label("total_videos"),
        func.sum(case((Video.status == "pending", 1), else_=0)).label("pending_videos"),
        func.sum(case((Video.status == "approved", 1), else_=0)).label("approved_videos"),
        func.sum(case((Video.status == "rejected", 1), else_=0)).label("rejected_videos"),
        func.coalesce(func.sum(Video.total_views), 0).label("total_views"),
        func.coalesce(func.sum(Video.total_points_distributed), 0).label("total_points_distributed")
    )
    video_stats_result = await session.execute(video_stats_query)
    video_stats = video_stats_result.one()
    
    # Recent activity (last 24 hours)
    yesterday = datetime.utcnow() - timedelta(days=1)
    
    recent_users_result = await session.execute(
        select(func.count(User.id)).where(User.created_at >= yesterday)
    )
    new_users_24h = recent_users_result.scalar() or 0
    
    recent_videos_result = await session.execute(
        select(func.count(Video.id)).where(Video.created_at >= yesterday)
    )
    new_videos_24h = recent_videos_result.scalar() or 0
    
    # Point economy stats
    points_stats_query = select(
        func.coalesce(func.sum(User.total_points), 0).label("total_points_in_system"),
        func.coalesce(func.sum(User.points_earned), 0).label("total_points_earned"),
        func.coalesce(func.sum(User.points_spent), 0).label("total_points_spent")
    ).where(User.status == "active")
    
    points_stats_result = await session.execute(points_stats_query)
    points_stats = points_stats_result.one()
    
    return {
        "users": {
            "total": user_stats.total_users or 0,
            "active": user_stats.active_users or 0,
            "suspended": user_stats.suspended_users or 0,
            "banned": user_stats.banned_users or 0,
            "verified": user_stats.verified_users or 0,
            "new_24h": new_users_24h
        },
        "videos": {
            "total": video_stats.total_videos or 0,
            "pending": video_stats.pending_videos or 0,
            "approved": video_stats.approved_videos or 0,
            "rejected": video_stats.rejected_videos or 0,
            "new_24h": new_videos_24h,
            "total_views": video_stats.total_views or 0
        },
        "economy": {
            "total_points_in_system": points_stats.total_points_in_system or 0,
            "total_points_earned": points_stats.total_points_earned or 0,
            "total_points_spent": points_stats.total_points_spent or 0,
            "total_points_distributed": video_stats.total_points_distributed or 0
        }
    }

@router.get("/users")
async def get_users_admin(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    status: Optional[str] = Query(None),
    search: Optional[str] = Query(None),
    sort_by: str = Query("created_at", regex="^(created_at|total_points|last_login)$"),
    order: str = Query("desc", regex="^(asc|desc)$"),
    admin_user: User = Depends(require_admin),
    session: AsyncSession = Depends(get_session)
):
    """Get users with admin details"""
    
    query = select(User)
    
    if status:
        query = query.where(User.status == status)
    
    if search:
        search_filter = or_(
            User.username.ilike(f"%{search}%"),
            User.email.ilike(f"%{search}%"),
            User.display_name.ilike(f"%{search}%")
        )
        query = query.where(search_filter)
    
    # Sorting
    sort_column = getattr(User, sort_by)
    if order == "desc":
        query = query.order_by(desc(sort_column))
    else:
        query = query.order_by(asc(sort_column))
    
    query = query.offset(skip).limit(limit)
    
    result = await session.execute(query)
    users = result.scalars().all()
    
    users_data = []
    for user in users:
        # Get user's video count and total views using coalesce for null safety
        video_stats_query = select(
            func.count(Video.id).label("video_count"),
            func.coalesce(func.sum(Video.total_views), 0).label("total_views")
        ).where(Video.author_id == user.id)
        
        video_stats_result = await session.execute(video_stats_query)
        video_stats = video_stats_result.one()
        
        users_data.append({
            "id": user.id,
            "username": user.username,
            "email": user.email,
            "display_name": user.display_name,
            "status": user.status,
            "role": user.role,
            "total_points": user.total_points,
            "points_earned": user.points_earned,
            "points_spent": user.points_spent,
            "email_verified": user.email_verified,
            "last_login": user.last_login,
            "created_at": user.created_at,
            "suspicious_activity_count": user.suspicious_activity_count,
            "subscription_fraud_count": user.subscription_fraud_count,
            "video_count": video_stats.video_count,
            "total_video_views": video_stats.total_views,
            "youtube_channel_name": user.youtube_channel_name,
            "ip_address": user.ip_address
        })
    
    return {
        "users": users_data,
        "total": len(users_data),
        "skip": skip,
        "limit": limit
    }

@router.put("/users/{user_id}/status")
async def update_user_status(
    user_id: int,
    new_status: UserStatus,
    reason: Optional[str] = None,
    admin_user: User = Depends(require_admin),
    session: AsyncSession = Depends(get_session)
):
    """Update user status (suspend, ban, activate)"""
    
    user_result = await session.execute(select(User).where(User.id == user_id))
    user = user_result.scalar_one_or_none()
    
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found"
        )
    
    # Don't allow changing admin status
    if user.role == "admin" and admin_user.id != user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cannot change admin user status"
        )
    
    old_status = user.status
    user.status = new_status
    
    await session.commit()
    
    # Send notification email if suspended or banned
    if new_status in ["suspended", "banned"] and old_status == "active":
        try:
            await send_account_suspension_email(
                user.email, 
                user.username, 
                reason or f"Account {new_status} by administrator"
            )
        except Exception as e:
            print(f"Failed to send suspension email: {e}")
    
    return {
        "message": f"User status updated to {new_status}",
        "user_id": user_id,
        "old_status": old_status,
        "new_status": new_status
    }

@router.post("/users/{user_id}/points")
async def adjust_user_points(
    user_id: int,
    amount: int,
    reason: str,
    admin_user: User = Depends(require_admin),
    session: AsyncSession = Depends(get_session)
):
    """Add or remove points from user account"""
    
    user_result = await session.execute(select(User).where(User.id == user_id))
    user = user_result.scalar_one_or_none()
    
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found"
        )
    
    # Check if this would make points negative
    if user.total_points + amount < 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot reduce points below zero"
        )
    
    # Update user points
    user.total_points += amount
    if amount > 0:
        user.points_earned += amount
    else:
        user.points_spent += abs(amount)
    
    # Create transaction record
    transaction = PointTransaction(
        user_id=user_id,
        amount=amount,
        transaction_type="admin_adjustment",
        description=f"Admin adjustment by {admin_user.username}: {reason}"
    )
    session.add(transaction)
    
    await session.commit()
    
    return {
        "message": f"Points adjusted by {amount}",
        "user_id": user_id,
        "new_balance": user.total_points,
        "amount": amount,
        "reason": reason
    }


@router.get("/videos/pending")
async def get_pending_videos(
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    admin_user: User = Depends(require_admin),
    session: AsyncSession = Depends(get_session)
):
    """Get videos pending approval"""
    
    query = (
        select(Video)
        .where(Video.status == VideoStatus.PENDING)
        .order_by(asc(Video.created_at))
        .offset(skip)
        .limit(limit)
    )
    
    result = await session.execute(query)
    videos = result.scalars().all()
    
    videos_data = []
    for video in videos:
        # Get author info
        author_result = await session.execute(select(User).where(User.id == video.author_id))
        author = author_result.scalar_one_or_none()
        
        videos_data.append({
            "id": video.id,
            "title": video.title,
            "description": video.description,
            "youtube_url": video.youtube_url,
            "youtube_video_id": video.youtube_video_id,
            "thumbnail_url": video.thumbnail_url,
            "duration": video.duration,
            "channel_name": video.channel_name,
            "categories": video.categories,
            "points_to_spend": video.points_to_spend,
            "custom_queries": video.custom_queries,
            "require_view": video.require_view,
            "require_like": video.require_like,
            "require_comment": video.require_comment,
            "require_subscribe": video.require_subscribe,
            "randomize_requirements": video.randomize_requirements,
            "created_at": video.created_at,
            "author": {
                "id": author.id if author else None,
                "username": author.username if author else "Unknown",
                "email": author.email if author else "Unknown",
                "total_points": author.total_points if author else 0
            }
        })
    
    return {
        "videos": videos_data,
        "total": len(videos_data),
        "skip": skip,
        "limit": limit
    }

# @router.put("/videos/{video_id}")
# async def update_video_admin(
#     video_id: int,
#     update_data: AdminVideoUpdate,
#     admin_user: User = Depends(require_admin),
#     session: AsyncSession = Depends(get_session)
# ):
#     """Update video with admin controls"""
    
#     video_result = await session.execute(select(Video).where(Video.id == video_id))
#     video = video_result.scalar_one_or_none()
    
#     if not video:
#         raise HTTPException(
#             status_code=status.HTTP_404_NOT_FOUND,
#             detail="Video not found"
#         )
    
#     # Update fields
#     if update_data.status is not None:
#         video.status = update_data.status
#         if update_data.status == VideoStatus.APPROVED:
#             video.approved_at = datetime.utcnow()
    
#     if update_data.admin_notes is not None:
#         video.admin_notes = update_data.admin_notes
    
#     # Update percentage fields with validation
#     percentage_fields = [
#         ('view_percentage', update_data.view_percentage),
#         ('like_percentage', update_data.like_percentage),
#         ('comment_percentage', update_data.comment_percentage),
#         ('subscribe_percentage', update_data.subscribe_percentage),
#         ('embed_percentage', update_data.embed_percentage),
#         ('direct_link_percentage', update_data.direct_link_percentage),
#         ('copy_text_percentage', update_data.copy_text_percentage)
#     ]
    
#     for field_name, new_value in percentage_fields:
#         if new_value is not None:
#             setattr(video, field_name, new_value)
    
#     video.updated_at = datetime.utcnow()
    
#     await session.commit()
    
#     return {
#         "message": "Video updated successfully",
#         "video_id": video_id,
#         "status": video.status,
#         "admin_notes": video.admin_notes
#     }

@router.put("/videos/{video_id}")
async def update_video_admin(
    video_id: int,
    update_data: AdminVideoUpdate,
    admin_user: User = Depends(require_admin),
    session: AsyncSession = Depends(get_session)
):
    """Update video with admin controls"""
    
    video_result = await session.execute(select(Video).where(Video.id == video_id))
    video = video_result.scalar_one_or_none()
    
    if not video:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Video not found"
        )
    
    # Track old status for notifications
    old_status = video.status
    
    # Update fields
    if update_data.status is not None:
        video.status = update_data.status
        if update_data.status == VideoStatus.APPROVED:
            video.approved_at = datetime.utcnow()
    
    if update_data.admin_notes is not None:
        video.admin_notes = update_data.admin_notes
    
    # Update percentage fields with validation
    percentage_fields = [
        ('view_percentage', update_data.view_percentage),
        ('like_percentage', update_data.like_percentage),
        ('comment_percentage', update_data.comment_percentage),
        ('subscribe_percentage', update_data.subscribe_percentage),
        ('embed_percentage', update_data.embed_percentage),
        ('direct_link_percentage', update_data.direct_link_percentage),
        ('copy_text_percentage', update_data.copy_text_percentage)
    ]
    
    for field_name, new_value in percentage_fields:
        if new_value is not None:
            setattr(video, field_name, new_value)
    
    video.updated_at = datetime.utcnow()
    
    await session.commit()
    
    # Send notification if status changed
    if old_status != video.status:
        from app.services.notification_service import NotificationService
        
        if video.status == VideoStatus.APPROVED:
            await NotificationService.notify_video_approved(
                session=session,
                user_id=video.author_id,
                video=video
            )
        elif video.status == VideoStatus.REJECTED:
            await NotificationService.notify_video_rejected(
                session=session,
                user_id=video.author_id,
                video=video,
                reason=update_data.admin_notes
            )
    
    return {
        "message": "Video updated successfully",
        "video_id": video_id,
        "status": video.status,
        "admin_notes": video.admin_notes
    }

@router.get("/analytics/system")
async def get_system_analytics(
    days: int = Query(30, ge=7, le=365),
    admin_user: User = Depends(require_admin),
    session: AsyncSession = Depends(get_session)
):
    """Get system-wide analytics"""
    
    start_date = datetime.utcnow() - timedelta(days=days)
    
    # Daily user registrations
    daily_registrations_query = select(
        func.date(User.created_at).label("date"),
        func.count(User.id).label("registrations")
    ).where(
        User.created_at >= start_date
    ).group_by(
        func.date(User.created_at)
    ).order_by(
        func.date(User.created_at)
    )
    
    daily_registrations_result = await session.execute(daily_registrations_query)
    daily_registrations = [
        {"date": str(date), "count": count} 
        for date, count in daily_registrations_result.all()
    ]
    
    # Daily video submissions
    daily_videos_query = select(
        func.date(Video.created_at).label("date"),
        func.count(Video.id).label("videos")
    ).where(
        Video.created_at >= start_date
    ).group_by(
        func.date(Video.created_at)
    ).order_by(
        func.date(Video.created_at)
    )
    
    daily_videos_result = await session.execute(daily_videos_query)
    daily_videos = [
        {"date": str(date), "count": count} 
        for date, count in daily_videos_result.all()
    ]
    
    # Point economy over time
    daily_points_query = select(
        func.date(PointTransaction.created_at).label("date"),
        func.coalesce(
            func.sum(case((PointTransaction.amount > 0, PointTransaction.amount), else_=0)), 
            0
        ).label("earned"),
        func.coalesce(
            func.sum(case((PointTransaction.amount < 0, func.abs(PointTransaction.amount)), else_=0)), 
            0
        ).label("spent")
    ).where(
        PointTransaction.created_at >= start_date
    ).group_by(
        func.date(PointTransaction.created_at)
    ).order_by(
        func.date(PointTransaction.created_at)
    )
    
    daily_points_result = await session.execute(daily_points_query)
    daily_points = [
        {"date": str(date), "earned": earned, "spent": spent} 
        for date, earned, spent in daily_points_result.all()
    ]
    
    # Top categories - handle JSON array properly
    videos_result = await session.execute(
        select(
            cast(Video.categories, String), 
            func.count(Video.id).label("count")
        ).group_by(
            cast(Video.categories, String)
        )
    )

    category_stats = {}
    for categories_str, count in videos_result.all():
        if categories_str:  # stringified JSON array
            try:
                categories = json.loads(categories_str)
                for category in categories:
                    category_stats[category] = category_stats.get(category, 0) + count
            except Exception:
                pass
            top_categories = sorted(category_stats.items(), key=lambda x: x[1], reverse=True)[:10]
    
    return {
        "daily_registrations": daily_registrations,
        "daily_videos": daily_videos,
        "daily_points": daily_points,
        "top_categories": [{"category": cat, "count": count} for cat, count in top_categories],
        "date_range": {
            "start": start_date.strftime("%Y-%m-%d"),
            "end": datetime.utcnow().strftime("%Y-%m-%d")
        }
    }

@router.get("/fraud-reports")
async def get_fraud_reports(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    admin_user: User = Depends(require_admin),
    session: AsyncSession = Depends(get_session)
):
    """Get users with suspicious activity"""
    
    query = select(User).where(
        or_(
            User.suspicious_activity_count > 0,
            User.subscription_fraud_count >= 2
        )
    ).order_by(desc(User.suspicious_activity_count)).offset(skip).limit(limit)
    
    result = await session.execute(query)
    users = result.scalars().all()
    
    fraud_reports = []
    for user in users:
        fraud_reports.append({
            "id": user.id,
            "username": user.username,
            "email": user.email,
            "status": user.status,
            "suspicious_activity_count": user.suspicious_activity_count,
            "subscription_fraud_count": user.subscription_fraud_count,
            "ip_address": user.ip_address,
            "device_fingerprint": user.device_fingerprint,
            "last_activity": user.last_activity,
            "created_at": user.created_at
        })
    
    return {
        "fraud_reports": fraud_reports,
        "total": len(fraud_reports),
        "skip": skip,
        "limit": limit
    }

