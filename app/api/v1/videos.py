# app/api/v1/videos.py
from fastapi import APIRouter, HTTPException, status, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import select, and_, or_, desc, asc, func
from typing import List, Optional
from datetime import datetime
import random
import json

from app.core.database import get_session
from app.core.security import verify_token
from app.core.optional_security import optional_verify_token
from app.models.user import User
from app.models.video import Video, VideoView, VideoComment, PointTransaction, VideoStatus, ViewingMode
from app.schemas.video import VideoCreate, VideoInteraction, CommentCreate
from app.schemas.user import UserPublicProfile
from app.services.youtube_service import YouTubeService
from app.services.redis_service import redis_client
from app.core.config import settings

router = APIRouter()

@router.get("/categories")
async def get_video_categories():
    """Get list of available video categories"""
    categories = [
        "Gaming", "Music", "Education", "Technology", "Entertainment",
        "Comedy", "Sports", "News", "Lifestyle", "Travel", "Food",
        "Fashion", "Health", "Science", "Art", "Business", "DIY",
        "Tutorials", "Reviews", "Vlogs", "Animation", "Fitness"
    ]
    return {"categories": categories}

@router.post("/", response_model=dict, status_code=status.HTTP_201_CREATED)
async def create_video(
    video_data: VideoCreate,
    current_user: User = Depends(verify_token),
    session: AsyncSession = Depends(get_session)
):
    """Submit a video for approval"""
    
    # Check if user has enough points
    if current_user.total_points < video_data.points_to_spend:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Insufficient points to create video post"
        )
    
    # Check if user has set their YouTube channel
    if not current_user.youtube_channel_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Please set your YouTube channel in profile first"
        )
    
    # Extract video info from URL
    youtube_service = YouTubeService()
    video_info = await youtube_service.get_video_info(
        video_data.youtube_url,
        current_user.youtube_api_key
    )
    
    if not video_info:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unable to fetch video information from YouTube"
        )
    
    # Check if video belongs to user's channel
    if video_info.get("channel_id") != current_user.youtube_channel_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"You can only post videos from your channel: {current_user.youtube_channel_name}"
        )
    
    # Check for duplicate video submissions
    existing_video_result = await session.execute(
        select(Video).where(Video.youtube_video_id == video_info["video_id"])
    )
    existing_video = existing_video_result.scalar_one_or_none()
    
    if existing_video:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This video has already been submitted"
        )
    
    # Create video record
    new_video = Video(
        youtube_video_id=video_info["video_id"],
        youtube_url=video_data.youtube_url,
        title=video_info["title"],
        description=video_info.get("description"),
        thumbnail_url=video_info["thumbnail"],
        duration=video_info.get("duration"),
        channel_id=video_info["channel_id"],
        channel_name=video_info["channel_name"],
        channel_thumbnail=video_info.get("channel_thumbnail"),
        author_id=current_user.id,
        categories=video_data.categories,
        points_to_spend=video_data.points_to_spend,
        custom_queries=video_data.custom_queries,
        require_view=video_data.require_view,
        require_like=video_data.require_like,
        require_comment=video_data.require_comment,
        require_subscribe=video_data.require_subscribe,
        randomize_requirements=video_data.randomize_requirements
    )
    
    session.add(new_video)
    
    # Deduct points from user
    current_user.total_points -= video_data.points_to_spend
    current_user.points_spent += video_data.points_to_spend
    
    # Create point transaction
    transaction = PointTransaction(
        user_id=current_user.id,
        amount=-video_data.points_to_spend,
        transaction_type="video_post",
        description=f"Posted video: {video_info['title'][:50]}..."
    )
    session.add(transaction)
    
    await session.commit()
    await session.refresh(new_video)
    
    return {
        "id": new_video.id,
        "message": "Video submitted for approval",
        "title": new_video.title,
        "status": new_video.status,
        "points_invested": video_data.points_to_spend
    }

@router.get("/", response_model=dict)
async def get_videos(
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    category: Optional[str] = None,
    sort_by: str = Query("recent", regex="^(recent|top|most_relevant)$"),
    status: VideoStatus = Query(VideoStatus.APPROVED),
    current_user: Optional[User] = Depends(optional_verify_token),
    session: AsyncSession = Depends(get_session)
):
    """Get videos with filters and pagination"""
    
    # Only require authentication for non-approved videos
    if status != VideoStatus.APPROVED:
        if not current_user:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required for non-approved videos.")
        # Optionally, restrict to admin or author here
    
    # Base query
    query = select(Video).where(Video.status == status)
    
    # Filter by category
    if category:
        query = query.where(Video.categories.contains([category]))
    
    # Sorting
    if sort_by == "recent":
        query = query.order_by(desc(Video.created_at))
    elif sort_by == "top":
        query = query.order_by(desc(Video.total_views))
    elif sort_by == "most_relevant" and current_user:
        # Prioritize videos from preferred categories
        query = query.order_by(desc(Video.created_at))
    
    # Apply pagination
    query = query.offset(skip).limit(limit)
    
    result = await session.execute(query)
    videos = result.scalars().all()
    
    # Convert to response format
    videos_data = []
    for video in videos:
        # Get author info
        author_result = await session.execute(select(User).where(User.id == video.author_id))
        author = author_result.scalar_one_or_none()
        
        video_dict = {
            "id": video.id,
            "youtube_video_id": video.youtube_video_id,
            "youtube_url": video.youtube_url,
            "title": video.title,
            "thumbnail_url": video.thumbnail_url,
            "duration": video.duration,
            "channel_name": video.channel_name,
            "categories": video.categories,
            "points_to_spend": video.points_to_spend,
            "status": video.status.value,
            "total_views": video.total_views,
            "total_likes": video.total_likes,
            "total_comments": video.total_comments,
            "total_subscribes": video.total_subscribes,
            "upvotes": video.upvotes,
            "downvotes": video.downvotes,
            "created_at": video.created_at.isoformat(),
            "author": {
                "id": author.id if author else None,
                "username": author.username if author else "Unknown",
                "display_name": author.display_name if author else None,
                "avatar_url": author.avatar_url if author else None,
                "youtube_channel_name": author.youtube_channel_name if author else None
            } if author else None
        }
        videos_data.append(video_dict)
    
    return {
        "videos": videos_data,
        "total": len(videos_data),
        "skip": skip,
        "limit": limit
    }

@router.get("/{video_id}", response_model=dict)
async def get_video(
    video_id: int,
    current_user: Optional[User] = Depends(optional_verify_token),
    session: AsyncSession = Depends(get_session)
):
    """Get detailed video information"""
    
    video_result = await session.execute(select(Video).where(Video.id == video_id))
    video = video_result.scalar_one_or_none()
    
    if not video:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Video not found"
        )
    
    # Get author info
    author_result = await session.execute(select(User).where(User.id == video.author_id))
    author = author_result.scalar_one_or_none()
    
    return {
        "id": video.id,
        "youtube_video_id": video.youtube_video_id,
        "youtube_url": video.youtube_url,
        "title": video.title,
        "description": video.description,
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
        "status": video.status.value,
        "total_views": video.total_views,
        "total_likes": video.total_likes,
        "total_comments": video.total_comments,
        "total_subscribes": video.total_subscribes,
        "upvotes": video.upvotes,
        "downvotes": video.downvotes,
        "created_at": video.created_at.isoformat(),
        "author": {
            "id": author.id if author else None,
            "username": author.username if author else "Unknown",
            "display_name": author.display_name if author else None,
            "avatar_url": author.avatar_url if author else None,
            "youtube_channel_name": author.youtube_channel_name if author else None
        } if author else None
    }

@router.post("/{video_id}/start", response_model=dict)
async def start_video_session(
    video_id: int,
    current_user: User = Depends(verify_token),
    session: AsyncSession = Depends(get_session)
):
    """Start a video viewing session"""
    
    # Check if user has YouTube API key
    if not current_user.youtube_api_key:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="YouTube API key required. Please add it to your profile."
        )
    
    video_result = await session.execute(
        select(Video).where(Video.id == video_id, Video.status == VideoStatus.APPROVED)
    )
    video = video_result.scalar_one_or_none()
    
    if not video:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Video not found or not approved"
        )
    
    # Prevent self-views
    if video.author_id == current_user.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot watch your own video"
        )
    
    # Check if user already watched this video recently
    view_result = await session.execute(
        select(VideoView).where(
            VideoView.video_id == video_id,
            VideoView.user_id == current_user.id,
            VideoView.completed_at.is_not(None)
        )
    )
    existing_view = view_result.scalar_one_or_none()
    
    if existing_view:
        # Check cooldown period (24 hours)
        hours_since_last_view = (datetime.utcnow() - existing_view.completed_at).total_seconds() / 3600
        if hours_since_last_view < 24:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="You can only watch the same video once per day"
            )
    
    # Determine viewing mode based on admin settings
    rand = random.random() * 100
    if rand <= video.embed_percentage:
        viewing_mode = "embed"
    elif rand <= video.embed_percentage + video.direct_link_percentage:
        viewing_mode = "direct_link"
    else:
        viewing_mode = "copy_text"
    
    # Initialize subscribed_channels if None
    if current_user.subscribed_channels is None:
        current_user.subscribed_channels = []
    
    # Determine required interactions
    required_interactions = []
    if video.randomize_requirements:
        # Randomly assign 2-4 interactions based on percentages
        available_interactions = []
        if random.random() * 100 <= video.view_percentage:
            available_interactions.append("view")
        if random.random() * 100 <= video.like_percentage:
            available_interactions.append("like")
        if random.random() * 100 <= video.comment_percentage:
            available_interactions.append("comment")
        if (random.random() * 100 <= video.subscribe_percentage and 
            video.channel_id not in current_user.subscribed_channels):
            available_interactions.append("subscribe")
        
        # Select 2-4 random interactions
        num_interactions = min(random.randint(2, 4), len(available_interactions))
        required_interactions = (
            random.sample(available_interactions, num_interactions) 
            if available_interactions else []
        )
    else:
        # Use video requirements
        if video.require_view:
            required_interactions.append("view")
        if video.require_like:
            required_interactions.append("like")
        if video.require_comment:
            required_interactions.append("comment")
        if (video.require_subscribe and 
            video.channel_id not in current_user.subscribed_channels):
            required_interactions.append("subscribe")
    
    # Create video view session
    video_view = VideoView(
        video_id=video_id,
        user_id=current_user.id,
        viewing_mode=(
            ViewingMode.EMBED if viewing_mode == "embed" 
            else (ViewingMode.DIRECT_LINK if viewing_mode == "direct_link" 
                  else ViewingMode.COPY_TEXT)
        ),
        ip_address=current_user.ip_address,
        started_at=datetime.utcnow()
    )
    session.add(video_view)
    await session.commit()
    await session.refresh(video_view)
    
    # Store session in Redis for tracking
    session_key = f"video_session:{current_user.id}:{video_id}"
    session_data = {
        "video_view_id": video_view.id,
        "viewing_mode": viewing_mode,
        "required_interactions": required_interactions,
        "started_at": datetime.utcnow().isoformat()
    }
    
    try:
        await redis_client.setex(session_key, 3600, json.dumps(session_data))
    except Exception as e:
        print(f"Redis error storing session: {e}")
    
    # Prepare response
    response_data = {
        "video_id": video_id,
        "viewing_mode": viewing_mode,
        "required_interactions": required_interactions,
        "query_text": None,
        "embed_url": None
    }
    
    if viewing_mode == "copy_text":
        # Select random query and format text to copy
        random_query = (
            random.choice(video.custom_queries) if video.custom_queries 
            else "Check out this video"
        )
        title_words = " ".join(video.title.split()[:5])
        response_data["query_text"] = f"{random_query} {title_words} {video.channel_name}"
    elif viewing_mode == "embed":
        response_data["embed_url"] = f"https://www.youtube.com/embed/{video.youtube_video_id}"
    
    return response_data

@router.post("/{video_id}/complete", response_model=dict)
async def complete_video_session(
    video_id: int,
    interaction_data: VideoInteraction,
    current_user: User = Depends(verify_token),
    session: AsyncSession = Depends(get_session)
):
    """Complete video viewing session and earn points"""
    
    # Get session data from Redis
    session_key = f"video_session:{current_user.id}:{video_id}"
    try:
        session_data_str = await redis_client.get(session_key)
    except Exception as e:
        print(f"Redis error getting session: {e}")
        session_data_str = None
    
    if not session_data_str:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No active video session found"
        )
    
    try:
        session_info = json.loads(session_data_str)
    except json.JSONDecodeError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid session data"
        )
    
    # Get video view record
    view_result = await session.execute(
        select(VideoView).where(VideoView.id == session_info["video_view_id"])
    )
    video_view = view_result.scalar_one_or_none()
    
    if not video_view:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Video view session not found"
        )
    
    # Get video info
    video_result = await session.execute(select(Video).where(Video.id == video_id))
    video = video_result.scalar_one_or_none()
    
    if not video:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Video not found"
        )
    
    # Update video view with completion data
    video_view.watch_time_seconds = interaction_data.watch_time_seconds
    video_view.watch_percentage = (
        (interaction_data.watch_time_seconds / video.duration * 100) 
        if video.duration else 0
    )
    video_view.completed_at = datetime.utcnow()
    
    # Calculate points earned based on watch percentage and interactions
    points_earned = 0
    
    # Convert interaction types to strings for comparison
    completed_interactions = [
        interaction.value if hasattr(interaction, 'value') else str(interaction) 
        for interaction in interaction_data.interactions_completed
    ]
    
    # Points for viewing based on watch percentage
    if "view" in completed_interactions:
        if video_view.watch_percentage >= 100:
            points_earned += settings.POINTS_PER_VIEW_100
        elif video_view.watch_percentage >= 75:
            points_earned += settings.POINTS_PER_VIEW_75
        elif video_view.watch_percentage >= 50:
            points_earned += settings.POINTS_PER_VIEW_50
        elif video_view.watch_percentage >= 25:
            points_earned += settings.POINTS_PER_VIEW_25
        
        video_view.viewed = True
        video.total_views += 1
    
    # Points for other interactions
    if "like" in completed_interactions:
        points_earned += settings.POINTS_PER_LIKE
        video_view.liked = True
        video.total_likes += 1
    
    if "comment" in completed_interactions:
        points_earned += settings.POINTS_PER_COMMENT
        video_view.commented = True
        video.total_comments += 1
    
    if "subscribe" in completed_interactions:
        points_earned += settings.POINTS_PER_SUBSCRIBE
        video_view.subscribed = True
        video.total_subscribes += 1
        # Add channel to user's subscribed list
        if current_user.subscribed_channels is None:
            current_user.subscribed_channels = []
        if video.channel_id not in current_user.subscribed_channels:
            current_user.subscribed_channels.append(video.channel_id)
    
    # Special points for viewing modes
    viewing_mode = session_info["viewing_mode"]
    if viewing_mode == "direct_link":
        points_earned += settings.POINTS_FOR_DIRECT_LINK
    elif viewing_mode == "copy_text":
        points_earned += settings.POINTS_FOR_COPY_TEXT
    
    # Update user points
    video_view.points_earned = points_earned
    current_user.total_points += points_earned
    current_user.points_earned += points_earned
    
    # Create point transaction
    transaction = PointTransaction(
        user_id=current_user.id,
        amount=points_earned,
        transaction_type="video_view",
        description=f"Watched: {video.title[:50]}...",
        video_id=video_id,
        video_view_id=video_view.id
    )
    session.add(transaction)
    
    # Update video stats
    video.total_points_distributed += points_earned
    
    await session.commit()
    
    # Send notification for points earned - ADD THIS SECTION
    if points_earned > 0:
        from app.services.notification_service import NotificationService
        await NotificationService.notify_points_earned(
            session=session,
            user_id=current_user.id,
            points=points_earned,
            reason=f"Watched and engaged with video: {video.title[:50]}...",
            video_id=video_id
        )
    
    # Check for milestones and notify video author - ADD THIS SECTION
    if video.total_views in [100, 500, 1000, 5000, 10000]:
        from app.services.notification_service import NotificationService
        await NotificationService.notify_video_milestone(
            session=session,
            user_id=video.author_id,
            video=video,
            milestone="views",
            value=video.total_views
        )
    
    # Clean up session
    try:
        await redis_client.delete(session_key)
    except Exception as e:
        print(f"Redis error deleting session: {e}")
    
    return {
        "message": "Video session completed successfully",
        "points_earned": points_earned,
        "watch_percentage": round(video_view.watch_percentage, 2),
        "interactions_completed": completed_interactions
    }

@router.post("/{video_id}/vote", response_model=dict)
async def vote_video(
    video_id: int,
    upvote: bool,
    current_user: User = Depends(verify_token),
    session: AsyncSession = Depends(get_session)
):
    """Vote on a video (upvote/downvote)"""
    
    video_result = await session.execute(select(Video).where(Video.id == video_id))
    video = video_result.scalar_one_or_none()
    
    if not video:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Video not found"
        )
    
    # Check if user already voted (using Redis to track votes)
    vote_key = f"vote:{current_user.id}:{video_id}"
    try:
        existing_vote = await redis_client.get(vote_key)
        
        if existing_vote:
            # Remove previous vote
            if existing_vote == "up":
                video.upvotes -= 1
            else:
                video.downvotes -= 1
        
        # Add new vote
        if upvote:
            video.upvotes += 1
            await redis_client.set(vote_key, "up")
        else:
            video.downvotes += 1
            await redis_client.set(vote_key, "down")
            
    except Exception as e:
        print(f"Redis error handling vote: {e}")
        # Fallback: just update the vote without checking previous
        if upvote:
            video.upvotes += 1
        else:
            video.downvotes += 1
    
    await session.commit()
    
    return {
        "message": "Vote recorded",
        "upvotes": video.upvotes,
        "downvotes": video.downvotes
    }

@router.post("/{video_id}/comments", response_model=dict, status_code=status.HTTP_201_CREATED)
async def add_video_comment(
    video_id: int,
    content: str,
    parent_id: Optional[int] = None,
    current_user: User = Depends(verify_token),
    session: AsyncSession = Depends(get_session)
):
    """Add a comment to a video"""
    
    # Check if video exists
    video_result = await session.execute(select(Video).where(Video.id == video_id))
    video = video_result.scalar_one_or_none()
    
    if not video:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Video not found"
        )
    
    # Check if parent comment exists (for replies)
    if parent_id:
        parent_result = await session.execute(select(VideoComment).where(VideoComment.id == parent_id))
        parent = parent_result.scalar_one_or_none()
        
        if not parent or parent.video_id != video_id:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Parent comment not found"
            )
    
    # Create comment
    comment = VideoComment(
        video_id=video_id,
        user_id=current_user.id,
        content=content,
        parent_id=parent_id
    )
    
    session.add(comment)
    await session.commit()
    await session.refresh(comment)
    
    return {
        "id": comment.id,
        "content": comment.content,
        "parent_id": comment.parent_id,
        "created_at": comment.created_at.isoformat(),
        "user": {
            "id": current_user.id,
            "username": current_user.username,
            "display_name": current_user.display_name
        }
    }

@router.get("/{video_id}/comments", response_model=dict)
async def get_video_comments(
    video_id: int,
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    session: AsyncSession = Depends(get_session)
):
    """Get comments for a video"""
    
    # Check if video exists
    video_result = await session.execute(select(Video).where(Video.id == video_id))
    video = video_result.scalar_one_or_none()
    
    if not video:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Video not found"
        )
    
    # Get top-level comments
    comments_result = await session.execute(
        select(VideoComment).where(
            and_(
                VideoComment.video_id == video_id,
                VideoComment.parent_id.is_(None)
            )
        ).order_by(desc(VideoComment.created_at)).offset(skip).limit(limit)
    )
    comments = comments_result.scalars().all()
    
    comments_data = []
    for comment in comments:
        # Get comment author
        author_result = await session.execute(select(User).where(User.id == comment.user_id))
        author = author_result.scalar_one_or_none()
        
        # Get replies for this comment
        replies_result = await session.execute(
            select(VideoComment).where(VideoComment.parent_id == comment.id)
            .order_by(VideoComment.created_at).limit(5)
        )
        replies = replies_result.scalars().all()
        
        replies_data = []
        for reply in replies:
            # Get reply author
            reply_author_result = await session.execute(select(User).where(User.id == reply.user_id))
            reply_author = reply_author_result.scalar_one_or_none()
            
            replies_data.append({
                "id": reply.id,
                "content": reply.content,
                "created_at": reply.created_at.isoformat(),
                "user": {
                    "id": reply_author.id if reply_author else None,
                    "username": reply_author.username if reply_author else "Unknown",
                    "display_name": reply_author.display_name if reply_author else None
                }
            })
        
        comments_data.append({
            "id": comment.id,
            "content": comment.content,
            "created_at": comment.created_at.isoformat(),
            "user": {
                "id": author.id if author else None,
                "username": author.username if author else "Unknown",
                "display_name": author.display_name if author else None
            },
            "replies": replies_data,
            "reply_count": len(replies)
        })
    
    return {
        "comments": comments_data,
        "total": len(comments_data),
        "skip": skip,
        "limit": limit
    }

@router.get("/analytics/{video_id}", response_model=dict)
async def get_video_analytics(
    video_id: int,
    current_user: User = Depends(verify_token),
    session: AsyncSession = Depends(get_session)
):
    """Get detailed analytics for a video (only for video author)"""
    
    video_result = await session.execute(select(Video).where(Video.id == video_id))
    video = video_result.scalar_one_or_none()
    
    if not video:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Video not found"
        )
    
    # Check if user is the author
    if video.author_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only video author can view analytics"
        )
    
    # Get detailed view analytics
    views_result = await session.execute(select(VideoView).where(VideoView.video_id == video_id))
    views = views_result.scalars().all()
    
    # Calculate analytics
    total_views = len(views)
    completed_views = len([v for v in views if v.completed_at])
    average_watch_time = sum(v.watch_time_seconds or 0 for v in views) / total_views if total_views > 0 else 0
    average_watch_percentage = sum(v.watch_percentage or 0 for v in views) / total_views if total_views > 0 else 0
    
    # Interaction breakdown
    total_likes = len([v for v in views if v.liked])
    total_comments = len([v for v in views if v.commented])
    total_subscribes = len([v for v in views if v.subscribed])
    
    # Viewing mode distribution
    embed_views = len([v for v in views if v.viewing_mode == ViewingMode.EMBED])
    direct_link_views = len([v for v in views if v.viewing_mode == ViewingMode.DIRECT_LINK])
    copy_text_views = len([v for v in views if v.viewing_mode == ViewingMode.COPY_TEXT])
    
    # Points distributed
    total_points_earned_by_viewers = sum(v.points_earned or 0 for v in views)
    
    return {
        "video_info": {
            "id": video.id,
            "title": video.title,
            "status": video.status.value,
            "points_invested": video.points_to_spend,
            "created_at": video.created_at.isoformat()
        },
        "engagement_stats": {
            "total_views": total_views,
            "completed_views": completed_views,
            "completion_rate": round((completed_views / total_views * 100) if total_views > 0 else 0, 2),
            "average_watch_time_seconds": round(average_watch_time, 2),
            "average_watch_percentage": round(average_watch_percentage, 2),
            "total_likes": total_likes,
            "total_comments": total_comments,
            "total_subscribes": total_subscribes,
            "upvotes": video.upvotes,
            "downvotes": video.downvotes
        },
        "viewing_modes": {
            "embed": embed_views,
            "direct_link": direct_link_views,
            "copy_text": copy_text_views
        },
        "economics": {
            "points_invested": video.points_to_spend,
            "points_distributed_to_viewers": total_points_earned_by_viewers,
            "roi": total_points_earned_by_viewers - video.points_to_spend
        }
    }

# @router.get("/categories", response_model=dict)
# async def get_video_categories():
#     """Get list of available video categories"""
    
#     categories = [
#         "Gaming", "Music", "Education", "Technology", "Entertainment",
#         "Comedy", "Sports", "News", "Lifestyle", "Travel", "Food",
#         "Fashion", "Health", "Science", "Art", "Business", "DIY",
#         "Tutorials", "Reviews", "Vlogs", "Animation", "Fitness"
#     ]
    
#     return {"categories": categories}