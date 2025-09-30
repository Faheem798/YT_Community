# app/api/v1/dashboard.py - FIXED VERSION
from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import select, and_, or_, desc, asc, func
from typing import List, Dict, Any
from datetime import datetime, timedelta

from app.core.database import get_session
from app.core.security import verify_token
from app.models.user import User
from app.models.video import Video, VideoView, PointTransaction

router = APIRouter()

@router.get("/stats")
async def get_dashboard_stats(
    current_user: User = Depends(verify_token),
    session: AsyncSession = Depends(get_session)
):
    """Get comprehensive dashboard statistics for the current user"""
    
    # Basic user stats
    stats = {
        "user_info": {
            "username": current_user.username,
            "display_name": current_user.display_name,
            "total_points": current_user.total_points,
            "points_earned": current_user.points_earned,
            "points_spent": current_user.points_spent,
            "login_streak": current_user.login_streak,
            "member_since": current_user.created_at.isoformat() if current_user.created_at else None,
            "last_login": current_user.last_login.isoformat() if current_user.last_login else None
        }
    }
    
    # Video statistics
    try:
        video_stats_query = select(
            func.count(Video.id).label("total_videos"),
            func.coalesce(func.sum(Video.total_views), 0).label("total_video_views"),
            func.coalesce(func.sum(Video.total_likes), 0).label("total_video_likes"),
            func.coalesce(func.sum(Video.total_comments), 0).label("total_video_comments"),
            func.coalesce(func.sum(Video.total_subscribes), 0).label("total_video_subscribes"),
            func.coalesce(func.sum(Video.points_to_spend), 0).label("total_points_invested"),
            func.coalesce(func.sum(Video.total_points_distributed), 0).label("total_points_distributed")
        ).where(Video.author_id == current_user.id)
        
        video_stats_result = await session.execute(video_stats_query)
        video_stats = video_stats_result.first()
        
        stats["video_stats"] = {
            "total_videos": video_stats.total_videos or 0,
            "total_views": video_stats.total_video_views or 0,
            "total_likes": video_stats.total_video_likes or 0,
            "total_comments": video_stats.total_video_comments or 0,
            "total_subscribes": video_stats.total_video_subscribes or 0,
            "points_invested": video_stats.total_points_invested or 0,
            "points_distributed": video_stats.total_points_distributed or 0,
            "roi": (video_stats.total_points_distributed or 0) - (video_stats.total_points_invested or 0)
        }
    except Exception as e:
        print(f"Video stats error: {e}")
        stats["video_stats"] = {
            "total_videos": 0, "total_views": 0, "total_likes": 0,
            "total_comments": 0, "total_subscribes": 0, "points_invested": 0,
            "points_distributed": 0, "roi": 0
        }
    
    # Video status breakdown
    try:
        video_status_query = select(
            Video.status,
            func.count(Video.id).label("count")
        ).where(Video.author_id == current_user.id).group_by(Video.status)
        
        video_status_result = await session.execute(video_status_query)
        video_status_breakdown = {str(status): count for status, count in video_status_result}
        
        stats["video_status"] = {
            "pending": video_status_breakdown.get("pending", 0),
            "approved": video_status_breakdown.get("approved", 0),
            "rejected": video_status_breakdown.get("rejected", 0),
            "paused": video_status_breakdown.get("paused", 0)
        }
    except Exception as e:
        print(f"Video status error: {e}")
        stats["video_status"] = {"pending": 0, "approved": 0, "rejected": 0, "paused": 0}
    
    # Viewing activity stats - FIXED: Use started_at instead of created_at
    try:
        viewing_stats_query = select(
            func.count(VideoView.id).label("total_video_views"),
            func.coalesce(func.sum(VideoView.points_earned), 0).label("points_from_viewing"),
            func.coalesce(func.avg(VideoView.watch_percentage), 0).label("avg_watch_percentage")
        ).where(VideoView.user_id == current_user.id)
        
        viewing_stats_result = await session.execute(viewing_stats_query)
        viewing_stats = viewing_stats_result.first()
        
        stats["viewing_activity"] = {
            "videos_watched": viewing_stats.total_video_views or 0,
            "points_earned_from_viewing": viewing_stats.points_from_viewing or 0,
            "average_watch_percentage": round(float(viewing_stats.avg_watch_percentage or 0), 2)
        }
    except Exception as e:
        print(f"Viewing stats error: {e}")
        stats["viewing_activity"] = {
            "videos_watched": 0, "points_earned_from_viewing": 0, "average_watch_percentage": 0
        }
    
    # Recent activity (last 30 days) - FIXED: Use started_at
    try:
        thirty_days_ago = datetime.utcnow() - timedelta(days=30)
        
        recent_activity_query = select(
            func.count(VideoView.id).label("recent_views"),
            func.coalesce(func.sum(VideoView.points_earned), 0).label("recent_points")
        ).where(
            and_(
                VideoView.user_id == current_user.id,
                VideoView.started_at >= thirty_days_ago  # FIXED: Use started_at
            )
        )
        
        recent_activity_result = await session.execute(recent_activity_query)
        recent_activity = recent_activity_result.first()
        
        stats["recent_activity"] = {
            "videos_watched_30d": recent_activity.recent_views or 0,
            "points_earned_30d": recent_activity.recent_points or 0
        }
    except Exception as e:
        print(f"Recent activity error: {e}")
        stats["recent_activity"] = {"videos_watched_30d": 0, "points_earned_30d": 0}
    
    return stats

@router.get("/videos")
async def get_user_videos(
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    status: str = Query(None, regex="^(pending|approved|rejected|paused)$"),
    current_user: User = Depends(verify_token),
    session: AsyncSession = Depends(get_session)
):
    """Get user's submitted videos with detailed analytics"""
    
    try:
        query = select(Video).where(Video.author_id == current_user.id)
        
        if status:
            query = query.where(Video.status == status)
        
        query = query.order_by(desc(Video.created_at)).offset(skip).limit(limit)
        
        result = await session.execute(query)
        videos = result.all()
        
        videos_data = []
        for video in videos:
            # Get analytics for each video - FIXED: Use started_at
            try:
                analytics_query = select(
                    func.count(VideoView.id).label("unique_viewers"),
                    func.coalesce(func.avg(VideoView.watch_percentage), 0).label("avg_watch_percentage"),
                    func.coalesce(func.sum(VideoView.points_earned), 0).label("total_points_earned")
                ).where(VideoView.video_id == video.id)
                
                analytics_result = await session.execute(analytics_query)
                analytics = analytics_result.first()
                
                videos_data.append({
                    "id": video.id,
                    "title": video.title,
                    "youtube_url": video.youtube_url,
                    "thumbnail_url": video.thumbnail_url,
                    "categories": video.categories,
                    "status": video.status.value if hasattr(video.status, 'value') else str(video.status),
                    "points_invested": video.points_to_spend,
                    "created_at": video.created_at.isoformat() if video.created_at else None,
                    "analytics": {
                        "total_views": video.total_views,
                        "unique_viewers": analytics.unique_viewers or 0,
                        "total_likes": video.total_likes,
                        "total_comments": video.total_comments,
                        "total_subscribes": video.total_subscribes,
                        "points_distributed": video.total_points_distributed,
                        "avg_watch_percentage": round(float(analytics.avg_watch_percentage or 0), 2),
                        "upvotes": video.upvotes,
                        "downvotes": video.downvotes,
                        "engagement_rate": round(
                            ((video.total_likes + video.total_comments + video.upvotes) / max(video.total_views, 1)) * 100, 2
                        )
                    }
                })
            except Exception as e:
                print(f"Video analytics error for video {video.id}: {e}")
                videos_data.append({
                    "id": video.id,
                    "title": video.title,
                    "youtube_url": video.youtube_url,
                    "thumbnail_url": video.thumbnail_url,
                    "categories": video.categories,
                    "status": str(video.status),
                    "points_invested": video.points_to_spend,
                    "created_at": video.created_at.isoformat() if video.created_at else None,
                    "analytics": {
                        "total_views": video.total_views,
                        "unique_viewers": 0,
                        "total_likes": video.total_likes,
                        "total_comments": video.total_comments,
                        "total_subscribes": video.total_subscribes,
                        "points_distributed": video.total_points_distributed,
                        "avg_watch_percentage": 0,
                        "upvotes": video.upvotes,
                        "downvotes": video.downvotes,
                        "engagement_rate": 0
                    }
                })
        
        return {
            "videos": videos_data,
            "total": len(videos_data),
            "skip": skip,
            "limit": limit
        }
    except Exception as e:
        print(f"Get user videos error: {e}")
        return {"videos": [], "total": 0, "skip": skip, "limit": limit}

@router.get("/point-history")
async def get_point_history(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    transaction_type: str = Query(None),
    current_user: User = Depends(verify_token),
    session: AsyncSession = Depends(get_session)
):
    """Get user's point transaction history"""
    
    try:
        query = select(PointTransaction).where(PointTransaction.user_id == current_user.id)
        
        if transaction_type:
            query = query.where(PointTransaction.transaction_type == transaction_type)
        
        query = query.order_by(desc(PointTransaction.created_at)).offset(skip).limit(limit)
        
        result = await session.execute(query)
        transactions = result.all()
        
        transactions_data = []
        for transaction in transactions:
            # Get related video info if applicable
            video_info = None
            if transaction.video_id:
                try:
                    video_query = select(Video).where(Video.id == transaction.video_id)
                    video_result = await session.execute(video_query)
                    video = video_result.first()
                    if video:
                        video_info = {
                            "id": video.id,
                            "title": video.title,
                            "thumbnail_url": video.thumbnail_url
                        }
                except Exception as e:
                    print(f"Video info error: {e}")
            
            transactions_data.append({
                "id": transaction.id,
                "amount": transaction.amount,
                "transaction_type": transaction.transaction_type,
                "description": transaction.description,
                "created_at": transaction.created_at.isoformat() if transaction.created_at else None,
                "video": video_info
            })
        
        return {
            "transactions": transactions_data,
            "total": len(transactions_data),
            "skip": skip,
            "limit": limit
        }
    except Exception as e:
        print(f"Point history error: {e}")
        return {"transactions": [], "total": 0, "skip": skip, "limit": limit}

@router.get("/analytics/chart-data")
async def get_analytics_chart_data(
    days: int = Query(30, ge=7, le=365),
    current_user: User = Depends(verify_token),
    session: AsyncSession = Depends(get_session)
):
    """Get chart data for dashboard analytics - FIXED VERSION"""
    
    try:
        start_date = datetime.utcnow() - timedelta(days=days)
        
        # Daily points earned from viewing - FIXED: Use created_at from PointTransaction
        daily_points_query = select(
            func.date(PointTransaction.created_at).label("date"),
            func.coalesce(func.sum(PointTransaction.amount), 0).label("points")
        ).where(
            and_(
                PointTransaction.user_id == current_user.id,
                PointTransaction.amount > 0,
                PointTransaction.created_at >= start_date
            )
        ).group_by(func.date(PointTransaction.created_at)).order_by(func.date(PointTransaction.created_at))
        
        daily_points_result = await session.execute(daily_points_query)
        daily_points_data = [
            {"date": str(date), "points": int(points)} 
            for date, points in daily_points_result
        ]
        
        # Video performance over time - FIXED: Use started_at from VideoView
        video_performance_query = select(
            func.date(VideoView.started_at).label("date"),  # FIXED: Use started_at
            func.count(VideoView.id).label("views")
        ).join(Video, VideoView.video_id == Video.id).where(
            and_(
                Video.author_id == current_user.id,
                VideoView.started_at >= start_date  # FIXED: Use started_at
            )
        ).group_by(func.date(VideoView.started_at)).order_by(func.date(VideoView.started_at))
        
        video_performance_result = await session.execute(video_performance_query)
        video_performance_data = [
            {"date": str(date), "views": int(views)} 
            for date, views in video_performance_result
        ]
        
        # Category breakdown for user's videos
        category_stats = {}
        try:
            videos_query = select(Video).where(Video.author_id == current_user.id)
            videos_result = await session.execute(videos_query)
            videos = videos_result.all()
            
            for video in videos:
                for category in video.categories:
                    if category not in category_stats:
                        category_stats[category] = {"videos": 0, "views": 0}
                    category_stats[category]["videos"] += 1
                    category_stats[category]["views"] += video.total_views or 0
        except Exception as e:
            print(f"Category stats error: {e}")
        
        category_data = [
            {"category": category, "videos": stats["videos"], "views": stats["views"]}
            for category, stats in category_stats.items()
        ]
        
        return {
            "daily_points": daily_points_data,
            "video_performance": video_performance_data,
            "category_breakdown": category_data,
            "date_range": {
                "start": start_date.strftime("%Y-%m-%d"),
                "end": datetime.utcnow().strftime("%Y-%m-%d")
            }
        }
        
    except Exception as e:
        print(f"Analytics chart data error: {e}")
        return {
            "daily_points": [],
            "video_performance": [],
            "category_breakdown": [],
            "date_range": {
                "start": (datetime.utcnow() - timedelta(days=days)).strftime("%Y-%m-%d"),
                "end": datetime.utcnow().strftime("%Y-%m-%d")
            }
        }

@router.get("/leaderboard-position")
async def get_leaderboard_position(
    current_user: User = Depends(verify_token),
    session: AsyncSession = Depends(get_session)
):
    """Get user's position in the global leaderboard"""
    
    try:
        # Count users with more points
        higher_points_query = select(func.count(User.id)).where(
            and_(
                User.total_points > current_user.total_points,
                User.status == "active"
            )
        )
        
        higher_points_result = await session.execute(higher_points_query)
        position = (higher_points_result.first() or 0) + 1
        
        # Get total active users
        total_users_query = select(func.count(User.id)).where(User.status == "active")
        total_users_result = await session.execute(total_users_query)
        total_users = total_users_result.first() or 1
        
        # Calculate percentile
        percentile = round(((total_users - position + 1) / total_users) * 100, 1) if total_users > 0 else 0
        
        return {
            "position": position,
            "total_users": total_users,
            "percentile": percentile,
            "points": current_user.total_points
        }
    except Exception as e:
        print(f"Leaderboard position error: {e}")
        return {
            "position": 1,
            "total_users": 1,
            "percentile": 100,
            "points": current_user.total_points
        }