# app/services/youtube_service.py
import asyncio
import aiohttp
import re
from typing import Optional, Dict, Any, List
from urllib.parse import urlparse, parse_qs
import random

from app.core.config import settings

class YouTubeService:
    def __init__(self):
        self.api_keys = settings.YOUTUBE_API_KEYS
        self.base_url = "https://www.googleapis.com/youtube/v3"
        self.current_key_index = 0
    
    def _get_api_key(self, user_api_key: Optional[str] = None) -> str:
        """Get API key, preferring user's key if provided"""
        if user_api_key:
            return user_api_key
        
        # Rotate through available API keys
        key = self.api_keys[self.current_key_index]
        self.current_key_index = (self.current_key_index + 1) % len(self.api_keys)
        return key
    
    def extract_video_id(self, url: str) -> Optional[str]:
        """Extract video ID from various YouTube URL formats"""
        patterns = [
            r'(?:https?://)?(?:www\.)?youtube\.com/watch\?v=([^&\n?#]+)',
            r'(?:https?://)?(?:www\.)?youtube\.com/embed/([^&\n?#]+)',
            r'(?:https?://)?(?:www\.)?youtube\.com/v/([^&\n?#]+)',
            r'(?:https?://)?youtu\.be/([^&\n?#]+)',
            r'(?:https?://)?(?:www\.)?youtube\.com/shorts/([^&\n?#]+)',
        ]
        
        for pattern in patterns:
            match = re.search(pattern, url)
            if match:
                return match.group(1)
        
        return None
    
    def extract_channel_id_from_url(self, url: str) -> Optional[str]:
        """Extract channel ID from YouTube channel URL"""
        patterns = [
            r'(?:https?://)?(?:www\.)?youtube\.com/channel/([^/?&\n]+)',
            r'(?:https?://)?(?:www\.)?youtube\.com/c/([^/?&\n]+)',
            r'(?:https?://)?(?:www\.)?youtube\.com/user/([^/?&\n]+)',
            r'(?:https?://)?(?:www\.)?youtube\.com/@([^/?&\n]+)',
        ]
        
        for pattern in patterns:
            match = re.search(pattern, url)
            if match:
                return match.group(1)
        
        return None
    
    async def validate_api_key(self, api_key: str) -> bool:
        """Validate YouTube API key"""
        try:
            async with aiohttp.ClientSession() as session:
                url = f"{self.base_url}/videos"
                params = {
                    'part': 'snippet',
                    'id': 'dQw4w9WgXcQ',  # Rick Roll video ID for testing
                    'key': api_key
                }
                
                async with session.get(url, params=params) as response:
                    return response.status == 200
        except Exception:
            return False
    
    async def get_video_info(self, video_url: str, user_api_key: Optional[str] = None) -> Optional[Dict[str, Any]]:
        """Get video information from YouTube API"""
        video_id = self.extract_video_id(video_url)
        if not video_id:
            return None
        
        api_key = self._get_api_key(user_api_key)
        
        try:
            async with aiohttp.ClientSession() as session:
                # Get video details
                url = f"{self.base_url}/videos"
                params = {
                    'part': 'snippet,contentDetails,statistics',
                    'id': video_id,
                    'key': api_key
                }
                
                async with session.get(url, params=params) as response:
                    if response.status != 200:
                        return None
                    
                    data = await response.json()
                    
                    if not data.get('items'):
                        return None
                    
                    video_data = data['items'][0]
                    snippet = video_data['snippet']
                    content_details = video_data['contentDetails']
                    
                    # Parse duration (PT4M13S -> seconds)
                    duration_str = content_details.get('duration', '')
                    duration_seconds = self._parse_duration(duration_str)
                    
                    # Get channel thumbnail
                    channel_thumbnail = None
                    channel_url = f"{self.base_url}/channels"
                    channel_params = {
                        'part': 'snippet',
                        'id': snippet['channelId'],
                        'key': api_key
                    }
                    
                    async with session.get(channel_url, params=channel_params) as channel_response:
                        if channel_response.status == 200:
                            channel_data = await channel_response.json()
                            if channel_data.get('items'):
                                channel_thumbnail = channel_data['items'][0]['snippet']['thumbnails']['default']['url']
                    
                    return {
                        'video_id': video_id,
                        'title': snippet['title'],
                        'description': snippet.get('description', ''),
                        'thumbnail': snippet['thumbnails']['high']['url'],
                        'duration': duration_seconds,
                        'channel_id': snippet['channelId'],
                        'channel_name': snippet['channelTitle'],
                        'channel_thumbnail': channel_thumbnail,
                        'published_at': snippet['publishedAt'],
                        'view_count': video_data.get('statistics', {}).get('viewCount', 0),
                        'like_count': video_data.get('statistics', {}).get('likeCount', 0),
                        'comment_count': video_data.get('statistics', {}).get('commentCount', 0)
                    }
                    
        except Exception as e:
            print(f"Error fetching video info: {e}")
            return None
    
    async def get_channel_info_from_url(self, channel_url: str, user_api_key: Optional[str] = None) -> Optional[Dict[str, Any]]:
        """Get channel information from YouTube API"""
        channel_identifier = self.extract_channel_id_from_url(channel_url)
        if not channel_identifier:
            return None
        
        api_key = self._get_api_key(user_api_key)
        
        try:
            async with aiohttp.ClientSession() as session:
                # Try different methods to get channel info
                methods = [
                    ('id', channel_identifier),
                    ('forUsername', channel_identifier),
                    ('forHandle', channel_identifier)
                ]
                
                for method_type, identifier in methods:
                    url = f"{self.base_url}/channels"
                    params = {
                        'part': 'snippet,statistics',
                        method_type: identifier,
                        'key': api_key
                    }
                    
                    async with session.get(url, params=params) as response:
                        if response.status == 200:
                            data = await response.json()
                            if data.get('items'):
                                channel_data = data['items'][0]
                                snippet = channel_data['snippet']
                                statistics = channel_data.get('statistics', {})
                                
                                return {
                                    'id': channel_data['id'],
                                    'title': snippet['title'],
                                    'description': snippet.get('description', ''),
                                    'thumbnail': snippet['thumbnails']['default']['url'],
                                    'subscriber_count': statistics.get('subscriberCount', 0),
                                    'video_count': statistics.get('videoCount', 0),
                                    'view_count': statistics.get('viewCount', 0),
                                    'published_at': snippet['publishedAt']
                                }
                
                return None
                
        except Exception as e:
            print(f"Error fetching channel info: {e}")
            return None
    
    def _parse_duration(self, duration_str: str) -> int:
        """Parse ISO 8601 duration to seconds (PT4M13S -> 253)"""
        if not duration_str.startswith('PT'):
            return 0
        
        duration_str = duration_str[2:]  # Remove 'PT'
        
        hours = minutes = seconds = 0
        
        # Extract hours
        h_match = re.search(r'(\d+)H', duration_str)
        if h_match:
            hours = int(h_match.group(1))
        
        # Extract minutes
        m_match = re.search(r'(\d+)M', duration_str)
        if m_match:
            minutes = int(m_match.group(1))
        
        # Extract seconds
        s_match = re.search(r'(\d+)S', duration_str)
        if s_match:
            seconds = int(s_match.group(1))
        
        return hours * 3600 + minutes * 60 + seconds
    
    async def search_videos(self, query: str, max_results: int = 10, user_api_key: Optional[str] = None) -> List[Dict[str, Any]]:
        """Search for videos on YouTube"""
        api_key = self._get_api_key(user_api_key)
        
        try:
            async with aiohttp.ClientSession() as session:
                url = f"{self.base_url}/search"
                params = {
                    'part': 'snippet',
                    'q': query,
                    'type': 'video',
                    'maxResults': max_results,
                    'order': 'relevance',
                    'key': api_key
                }
                
                async with session.get(url, params=params) as response:
                    if response.status != 200:
                        return []
                    
                    data = await response.json()
                    videos = []
                    
                    for item in data.get('items', []):
                        snippet = item['snippet']
                        videos.append({
                            'video_id': item['id']['videoId'],
                            'title': snippet['title'],
                            'description': snippet['description'],
                            'thumbnail': snippet['thumbnails']['high']['url'],
                            'channel_id': snippet['channelId'],
                            'channel_name': snippet['channelTitle'],
                            'published_at': snippet['publishedAt']
                        })
                    
                    return videos
                    
        except Exception as e:
            print(f"Error searching videos: {e}")
            return []