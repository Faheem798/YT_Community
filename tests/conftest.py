"""
Shared test fixtures and configuration
"""
import pytest
import asyncio
from typing import AsyncGenerator
from httpx import AsyncClient, ASGITransport
from sqlmodel import SQLModel, select
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker

from main import app
from app.core.config import settings
from app.core.database import get_session
from app.core.security import hash_password
from app.models.user import User, UserRole, UserStatus
from app.models.video import Video, VideoStatus

# Use test database
TEST_DATABASE_URL = settings.DATABASE_URL.replace("/YT-Community", "/YT-Community-Test")


@pytest.fixture(scope="session")
def event_loop():
    """Create event loop for async tests"""
    policy = asyncio.get_event_loop_policy()
    loop = policy.new_event_loop()
    yield loop
    loop.close()


@pytest.fixture(scope="session")
async def test_engine():
    """Create test database engine"""
    engine = create_async_engine(TEST_DATABASE_URL, echo=False, pool_pre_ping=True)
    
    # Create all tables
    async with engine.begin() as conn:
        await conn.run_sync(SQLModel.metadata.drop_all)
        await conn.run_sync(SQLModel.metadata.create_all)
    
    yield engine
    
    # Cleanup
    async with engine.begin() as conn:
        await conn.run_sync(SQLModel.metadata.drop_all)
    
    await engine.dispose()


@pytest.fixture(scope="function")
async def db_session(test_engine) -> AsyncGenerator[AsyncSession, None]:
    """Create database session for each test"""
    async_session_maker = async_sessionmaker(
        test_engine,
        class_=AsyncSession,
        expire_on_commit=False,
        autocommit=False,
        autoflush=False
    )
    
    async with async_session_maker() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()


@pytest.fixture(scope="function")
async def client(db_session) -> AsyncGenerator[AsyncClient, None]:
    """Create test HTTP client with database session override"""
    
    async def override_get_session() -> AsyncGenerator[AsyncSession, None]:
        yield db_session
    
    app.dependency_overrides[get_session] = override_get_session
    
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac
    
    app.dependency_overrides.clear()


@pytest.fixture(scope="function")
async def admin_user(db_session) -> User:
    """Create admin user for testing"""
    admin = User(
        username="admin_test",
        email="admin@test.com",
        password_hash=hash_password("admin123"),
        role=UserRole.ADMIN,
        status=UserStatus.ACTIVE,
        email_verified=True,
        total_points=10000,
        points_earned=10000
    )
    db_session.add(admin)
    await db_session.commit()
    await db_session.refresh(admin)
    return admin


@pytest.fixture(scope="function")
async def normal_user(db_session) -> User:
    """Create normal user for testing"""
    user = User(
        username="user_test",
        email="user@test.com",
        password_hash=hash_password("password123"),
        role=UserRole.USER,
        status=UserStatus.ACTIVE,
        email_verified=True,
        total_points=500,
        points_earned=500,
        youtube_channel_id="UC_test_channel_123",
        youtube_channel_name="Test Channel",
        youtube_channel_url="https://www.youtube.com/@testchannel",
        youtube_api_key="test_api_key_123",
        preferred_categories=["Gaming", "Technology"]
    )
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)
    return user


@pytest.fixture(scope="function")
async def admin_token(client: AsyncClient, admin_user: User) -> str:
    """Get admin JWT token"""
    response = await client.post(
        "/api/v1/auth/login",
        json={
            "email": admin_user.email,
            "password": "admin123"
        }
    )
    assert response.status_code == 200
    return response.json()["access_token"]


@pytest.fixture(scope="function")
async def user_token(client: AsyncClient, normal_user: User) -> str:
    """Get normal user JWT token"""
    response = await client.post(
        "/api/v1/auth/login",
        json={
            "email": normal_user.email,
            "password": "password123"
        }
    )
    assert response.status_code == 200
    return response.json()["access_token"]


@pytest.fixture(scope="function")
async def sample_video(db_session, normal_user: User) -> Video:
    """Create sample video for testing"""
    video = Video(
        youtube_video_id="dQw4w9WgXcQ",
        youtube_url="https://www.youtube.com/watch?v=dQw4w9WgXcQ",
        title="Test Video",
        description="This is a test video",
        thumbnail_url="https://i.ytimg.com/vi/dQw4w9WgXcQ/hqdefault.jpg",
        duration=213,
        channel_id=normal_user.youtube_channel_id,
        channel_name=normal_user.youtube_channel_name,
        author_id=normal_user.id,
        categories=["Music", "Entertainment"],
        points_to_spend=100,
        custom_queries=["Check this out!", "Great video!"],
        status=VideoStatus.APPROVED,
        require_view=True,
        require_like=True,
        require_comment=False,
        require_subscribe=False
    )
    db_session.add(video)
    await db_session.commit()
    await db_session.refresh(video)
    return video