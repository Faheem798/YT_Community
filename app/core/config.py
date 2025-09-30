# app/core/config.py
from pydantic_settings import BaseSettings
from pydantic import Field
from typing import List

class Settings(BaseSettings):
    # Database
    DATABASE_URL: str = Field(default="postgresql+asyncpg://postgres:rana@localhost:5432/YT-Community")
    
    # JWT Settings
    SECRET_KEY: str = Field(default="ytadWIhNMxXRWpWIi_V7VnZB0iPfoSS1aSvF0RZxmhY")
    ALGORITHM: str = Field(default="HS256")
    ACCESS_TOKEN_EXPIRE_MINUTES: int = Field(default=30)
    REFRESH_TOKEN_EXPIRE_DAYS: int = Field(default=7)
    
    # YouTube API
    YOUTUBE_API_KEYS: List[str] = Field(default=[
        "AIzaSyAYkG0aXrk_t0rQAHz3Ezpru0KQwqbyzNM",
        "AIzaSyCi0zPUD4RoYTGksLSK9MqIwsT8yaRWkvs"
    ])
    
    # Email Settings
    SMTP_SERVER: str = Field(default="smtp.gmail.com")
    SMTP_PORT: int = Field(default=587)
    SMTP_LOGIN: str = Field(default="itericz121@gmail.com")
    SMTP_PASSWORD: str = Field(default="gngvdbgjcdadsxru")
    
    # Redis Settings
    REDIS_HOST: str = Field(default="redis-13313.crce177.me-south-1-1.ec2.redns.redis-cloud.com")
    REDIS_PORT: int = Field(default=13313)
    REDIS_USERNAME: str = Field(default="default")
    REDIS_PASSWORD: str = Field(default="nACeCCjWOl8PD1Ykt8xzB79RYQj55V8O")
    REDIS_URL: str = Field(default="redis://default:nACeCCjWOl8PD1Ykt8xzB79RYQj55V8O@redis-13313.crce177.me-south-1-1.ec2.redns.redis-cloud.com:13313")
    
    # External APIs
    IPINFO_TOKEN: str = Field(default="a2d0f73b176223")
    
    # Cloudinary
    CLOUDINARY_CLOUD_NAME: str = Field(default="dsn1dsmpb")
    CLOUDINARY_API_KEY: str = Field(default="328848661151544")
    CLOUDINARY_API_SECRET: str = Field(default="d80creIk3Wc2PUD4lwyHgxDqITk")
    
    # Rate Limiting
    RATE_LIMIT_REQUESTS: int = Field(default=100)
    RATE_LIMIT_WINDOW: int = Field(default=3600)  # 1 hour
    
    # Point System
    POINTS_PER_VIEW_25: int = Field(default=5)
    POINTS_PER_VIEW_50: int = Field(default=10)
    POINTS_PER_VIEW_75: int = Field(default=15)
    POINTS_PER_VIEW_100: int = Field(default=25)
    POINTS_PER_LIKE: int = Field(default=3)
    POINTS_PER_COMMENT: int = Field(default=5)
    POINTS_PER_SUBSCRIBE: int = Field(default=50)
    POINTS_FOR_DIRECT_LINK: int = Field(default=15)
    POINTS_FOR_COPY_TEXT: int = Field(default=25)
    
    # Daily rewards
    DAILY_LOGIN_BONUS: int = Field(default=10)
    
    # Environment
    ENVIRONMENT: str = Field(default="development")
    DEBUG: bool = Field(default=True)
    
    class Config:
        env_file = ".env"
        case_sensitive = True

settings = Settings()