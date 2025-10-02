"""
Comprehensive API Tests for YouTube Community Platform
Run with: pytest tests/test_api.py -v -s
"""
import pytest
import asyncio
from httpx import AsyncClient, ASGITransport
from sqlmodel import SQLModel, select
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker

from main import app
from app.core.config import settings
from app.core.security import hash_password
from app.models.user import User, UserRole, UserStatus
from app.models.video import Video, VideoStatus

# Test database URL (use separate test database)
TEST_DATABASE_URL = settings.DATABASE_URL.replace("/YT-Community", "/YT-Community-Test")

@pytest.fixture(scope="session")
def event_loop():
    """Create event loop for async tests"""
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()

@pytest.fixture(scope="session")
async def test_db():
    """Setup test database"""
    engine = create_async_engine(TEST_DATABASE_URL, echo=False)
    
    async with engine.begin() as conn:
        await conn.run_sync(SQLModel.metadata.drop_all)
        await conn.run_sync(SQLModel.metadata.create_all)
    
    yield engine
    
    await engine.dispose()

@pytest.fixture(scope="function")
async def db_session(test_db):
    """Create database session for each test"""
    async_session_maker = async_sessionmaker(
        test_db, class_=AsyncSession, expire_on_commit=False
    )
    
    async with async_session_maker() as session:
        yield session
        await session.rollback()

@pytest.fixture(scope="function")
async def client():
    """Create test client"""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac

@pytest.fixture(scope="function")
async def admin_user(db_session):
    """Create admin user"""
    admin = User(
        username="admin_test",
        email="admin_test@test.com",
        password_hash=hash_password("admin123"),
        role=UserRole.ADMIN,
        status=UserStatus.ACTIVE,
        email_verified=True,
        total_points=10000
    )
    db_session.add(admin)
    await db_session.commit()
    await db_session.refresh(admin)
    return admin

@pytest.fixture(scope="function")
async def normal_user(db_session):
    """Create normal user"""
    user = User(
        username="user_test",
        email="user_test@test.com",
        password_hash=hash_password("password123"),
        role=UserRole.USER,
        status=UserStatus.ACTIVE,
        email_verified=True,
        total_points=500,
        youtube_channel_id="UC_test_123",
        youtube_channel_name="Test Channel",
        youtube_channel_url="https://youtube.com/@test"
    )
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)
    return user

@pytest.fixture(scope="function")
async def admin_token(client, admin_user):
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
async def user_token(client, normal_user):
    """Get user JWT token"""
    response = await client.post(
        "/api/v1/auth/login",
        json={
            "email": normal_user.email,
            "password": "password123"
        }
    )
    assert response.status_code == 200
    return response.json()["access_token"]


# ==================== AUTHENTICATION TESTS ====================

@pytest.mark.asyncio
async def test_health_check(client):
    """Test health check endpoint"""
    response = await client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"

@pytest.mark.asyncio
async def test_register_user(client):
    """Test user registration"""
    response = await client.post(
        "/api/v1/auth/register",
        json={
            "username": "newuser",
            "email": "newuser@test.com",
            "password": "password123"
        }
    )
    assert response.status_code == 201
    data = response.json()
    assert "access_token" in data
    assert "refresh_token" in data

@pytest.mark.asyncio
async def test_register_duplicate_email(client, normal_user):
    """Test registration with duplicate email"""
    response = await client.post(
        "/api/v1/auth/register",
        json={
            "username": "different_username",
            "email": normal_user.email,
            "password": "password123"
        }
    )
    assert response.status_code == 400
    assert "already registered" in response.json()["detail"].lower()

@pytest.mark.asyncio
async def test_login_success(client, normal_user):
    """Test successful login"""
    response = await client.post(
        "/api/v1/auth/login",
        json={
            "email": normal_user.email,
            "password": "password123"
        }
    )
    assert response.status_code == 200
    data = response.json()
    assert "access_token" in data
    assert "refresh_token" in data
    assert data["token_type"] == "bearer"

@pytest.mark.asyncio
async def test_login_wrong_password(client, normal_user):
    """Test login with wrong password"""
    response = await client.post(
        "/api/v1/auth/login",
        json={
            "email": normal_user.email,
            "password": "wrongpassword"
        }
    )
    assert response.status_code == 401

@pytest.mark.asyncio
async def test_login_nonexistent_user(client):
    """Test login with non-existent user"""
    response = await client.post(
        "/api/v1/auth/login",
        json={
            "email": "nonexistent@test.com",
            "password": "password123"
        }
    )
    assert response.status_code == 401

@pytest.mark.asyncio
async def test_refresh_token(client, normal_user):
    """Test token refresh"""
    # First login
    login_response = await client.post(
        "/api/v1/auth/login",
        json={
            "email": normal_user.email,
            "password": "password123"
        }
    )
    refresh_token = login_response.json()["refresh_token"]
    
    # Refresh token
    response = await client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": refresh_token}
    )
    assert response.status_code == 200
    data = response.json()
    assert "access_token" in data
    assert "refresh_token" in data


# ==================== USER TESTS ====================

@pytest.mark.asyncio
async def test_get_current_user(client, user_token, normal_user):
    """Test getting current user profile"""
    response = await client.get(
        "/api/v1/users/me",
        headers={"Authorization": f"Bearer {user_token}"}
    )
    assert response.status_code == 200
    data = response.json()
    assert data["email"] == normal_user.email
    assert data["username"] == normal_user.username

@pytest.mark.asyncio
async def test_get_current_user_unauthorized(client):
    """Test getting user without token"""
    response = await client.get("/api/v1/users/me")
    assert response.status_code == 403  # No Authorization header

@pytest.mark.asyncio
async def test_update_user_profile(client, user_token):
    """Test updating user profile"""
    response = await client.put(
        "/api/v1/users/me",
        headers={"Authorization": f"Bearer {user_token}"},
        json={
            "display_name": "Updated Name",
            "bio": "This is my bio",
            "preferred_categories": ["Gaming", "Technology"]
        }
    )
    assert response.status_code == 200
    data = response.json()
    assert data["display_name"] == "Updated Name"
    assert data["bio"] == "This is my bio"

@pytest.mark.asyncio
async def test_get_user_profile(client, normal_user):
    """Test getting public user profile"""
    response = await client.get(f"/api/v1/users/{normal_user.id}")
    assert response.status_code == 200
    data = response.json()
    assert data["username"] == normal_user.username
    assert "email" not in data  # Email should not be in public profile

@pytest.mark.asyncio
async def test_get_leaderboard(client, user_token):
    """Test getting leaderboard"""
    response = await client.get(
        "/api/v1/users/leaderboard/top",
        headers={"Authorization": f"Bearer {user_token}"}
    )
    assert response.status_code == 200
    data = response.json()
    assert isinstance(data, list)


# ==================== VIDEO TESTS ====================

@pytest.mark.asyncio
async def test_get_categories(client):
    """Test getting video categories"""
    response = await client.get("/api/v1/videos/categories")
    assert response.status_code == 200
    data = response.json()
    assert "categories" in data
    assert isinstance(data["categories"], list)
    assert len(data["categories"]) > 0

@pytest.mark.asyncio
async def test_create_video_without_token(client):
    """Test creating video without authentication"""
    response = await client.post(
        "/api/v1/videos/",
        json={
            "youtube_url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
            "categories": ["Music"],
            "points_to_spend": 100,
            "custom_queries": ["Check this out!"]
        }
    )
    assert response.status_code == 403

@pytest.mark.asyncio
async def test_get_videos(client):
    """Test getting videos list"""
    response = await client.get("/api/v1/videos/")
    assert response.status_code == 200
    data = response.json()
    assert "videos" in data
    assert "total" in data


# ==================== DASHBOARD TESTS ====================

@pytest.mark.asyncio
async def test_get_dashboard_stats(client, user_token):
    """Test getting dashboard statistics"""
    response = await client.get(
        "/api/v1/dashboard/stats",
        headers={"Authorization": f"Bearer {user_token}"}
    )
    assert response.status_code == 200
    data = response.json()
    assert "user_info" in data
    assert "video_stats" in data
    assert "viewing_activity" in data

@pytest.mark.asyncio
async def test_get_user_videos(client, user_token):
    """Test getting user's videos"""
    response = await client.get(
        "/api/v1/dashboard/videos",
        headers={"Authorization": f"Bearer {user_token}"}
    )
    assert response.status_code == 200
    data = response.json()
    assert "videos" in data
    assert isinstance(data["videos"], list)

@pytest.mark.asyncio
async def test_get_point_history(client, user_token):
    """Test getting point transaction history"""
    response = await client.get(
        "/api/v1/dashboard/point-history",
        headers={"Authorization": f"Bearer {user_token}"}
    )
    assert response.status_code == 200
    data = response.json()
    assert "transactions" in data
    assert isinstance(data["transactions"], list)


# ==================== ADMIN TESTS ====================

@pytest.mark.asyncio
async def test_admin_dashboard(client, admin_token):
    """Test admin dashboard access"""
    response = await client.get(
        "/api/v1/admin/dashboard",
        headers={"Authorization": f"Bearer {admin_token}"}
    )
    assert response.status_code == 200
    data = response.json()
    assert "users" in data
    assert "videos" in data
    assert "economy" in data

@pytest.mark.asyncio
async def test_admin_dashboard_forbidden_for_user(client, user_token):
    """Test admin dashboard forbidden for normal user"""
    response = await client.get(
        "/api/v1/admin/dashboard",
        headers={"Authorization": f"Bearer {user_token}"}
    )
    assert response.status_code == 403

@pytest.mark.asyncio
async def test_admin_get_users(client, admin_token):
    """Test admin getting users list"""
    response = await client.get(
        "/api/v1/admin/users",
        headers={"Authorization": f"Bearer {admin_token}"}
    )
    assert response.status_code == 200
    data = response.json()
    assert "users" in data
    assert isinstance(data["users"], list)

@pytest.mark.asyncio
async def test_admin_get_pending_videos(client, admin_token):
    """Test admin getting pending videos"""
    response = await client.get(
        "/api/v1/admin/videos/pending",
        headers={"Authorization": f"Bearer {admin_token}"}
    )
    assert response.status_code == 200
    data = response.json()
    assert "videos" in data


# ==================== MESSAGE TESTS ====================

@pytest.mark.asyncio
async def test_get_conversations(client, user_token):
    """Test getting user conversations"""
    response = await client.get(
        "/api/v1/messages/conversations",
        headers={"Authorization": f"Bearer {user_token}"}
    )
    assert response.status_code == 200
    data = response.json()
    assert isinstance(data, list)

@pytest.mark.asyncio
async def test_get_unread_count(client, user_token):
    """Test getting unread message count"""
    response = await client.get(
        "/api/v1/messages/unread-count",
        headers={"Authorization": f"Bearer {user_token}"}
    )
    assert response.status_code == 200
    data = response.json()
    assert "unread_count" in data


# ==================== EDGE CASE TESTS ====================

@pytest.mark.asyncio
async def test_invalid_token(client):
    """Test request with invalid token"""
    response = await client.get(
        "/api/v1/users/me",
        headers={"Authorization": "Bearer invalid_token"}
    )
    assert response.status_code == 401

@pytest.mark.asyncio
async def test_expired_token(client):
    """Test request with malformed token"""
    response = await client.get(
        "/api/v1/users/me",
        headers={"Authorization": "Bearer "}
    )
    assert response.status_code == 401


if __name__ == "__main__":
    pytest.main([__file__, "-v", "-s"])