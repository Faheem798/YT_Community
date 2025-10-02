"""
Script to initialize the database and create initial data
"""
import asyncio
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from sqlmodel import SQLModel, select

from app.core.config import settings
from app.core.security import hash_password
from app.models.user import User, UserRole, UserStatus
from app.models.video import Video
from app.models.message import Message


async def create_tables():
    """Create all database tables"""
    engine = create_async_engine(settings.DATABASE_URL, echo=True)

    async with engine.begin() as conn:
        # Drop all tables first (optional, for clean setup)
        # await conn.run_sync(SQLModel.metadata.drop_all)
        await conn.run_sync(SQLModel.metadata.create_all)

    await engine.dispose()
    print("✅ Database tables created successfully!")


async def create_admin_user():
    """Create initial admin user"""
    engine = create_async_engine(settings.DATABASE_URL)
    async_session_maker = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

    async with async_session_maker() as session:
        # Check if admin already exists
        result = await session.execute(
            select(User).where(User.email == "admin@ytcommunity.com")
        )
        existing_admin = result.scalar_one_or_none()

        if existing_admin:
            print("⚠️  Admin user already exists!")
            print(f"   Email: {existing_admin.email}")
            print(f"   Username: {existing_admin.username}")
            await engine.dispose()
            return

        # Create admin user
        admin_user = User(
            username="admin",
            email="admin@ytcommunity.com",
            password_hash=hash_password("admin123"),
            role=UserRole.ADMIN,
            status=UserStatus.ACTIVE,
            display_name="System Administrator",
            email_verified=True,
            total_points=10000,
            points_earned=10000,
        )

        session.add(admin_user)
        await session.commit()
        await session.refresh(admin_user)

        print("✅ Admin user created!")
        print(f"   Email: admin@ytcommunity.com")
        print(f"   Password: admin123")
        print(f"   ID: {admin_user.id}")
        print(f"   Role: {admin_user.role}")

    await engine.dispose()


async def create_test_users():
    """Create sample test users"""
    engine = create_async_engine(settings.DATABASE_URL)
    async_session_maker = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

    async with async_session_maker() as session:
        # Check if test users exist
        result = await session.execute(
            select(User).where(User.username == "testuser1")
        )
        existing_user = result.scalar_one_or_none()

        if existing_user:
            print("⚠️  Test users already exist!")
            await engine.dispose()
            return

        # Create test users
        test_users = [
            User(
                username="testuser1",
                email="test1@example.com",
                password_hash=hash_password("password123"),
                role=UserRole.USER,
                status=UserStatus.ACTIVE,
                display_name="Test User 1",
                email_verified=True,
                total_points=500,
                preferred_categories=["Gaming", "Technology"],
                youtube_channel_url="https://www.youtube.com/@testchannel1",
                youtube_channel_id="UC_test_channel_1",
                youtube_channel_name="Test Channel 1",
            ),
            User(
                username="testuser2",
                email="test2@example.com",
                password_hash=hash_password("password123"),
                role=UserRole.USER,
                status=UserStatus.ACTIVE,
                display_name="Test User 2",
                email_verified=True,
                total_points=750,
                preferred_categories=["Music", "Entertainment"],
                youtube_channel_url="https://www.youtube.com/@testchannel2",
                youtube_channel_id="UC_test_channel_2",
                youtube_channel_name="Test Channel 2",
            ),
        ]

        for user in test_users:
            session.add(user)

        await session.commit()
        print(f"✅ Created {len(test_users)} test users!")
        print("   test1@example.com / password123")
        print("   test2@example.com / password123")

    await engine.dispose()


async def display_categories():
    """Display sample video categories"""
    categories = [
        "Gaming",
        "Music",
        "Education",
        "Technology",
        "Entertainment",
        "Comedy",
        "Sports",
        "News",
        "Lifestyle",
        "Travel",
        "Food",
        "Fashion",
        "Health",
        "Science",
        "Art",
        "Business",
        "DIY",
        "Tutorials",
        "Reviews",
        "Vlogs",
    ]
    print(f"\n✅ Available categories ({len(categories)}):")
    print(f"   {', '.join(categories)}")


async def verify_database_connection():
    """Verify database connection"""
    try:
        engine = create_async_engine(settings.DATABASE_URL)
        async with engine.begin() as conn:
            result = await conn.execute("SELECT 1")
            await engine.dispose()
        print("✅ Database connection successful!")
        return True
    except Exception as e:
        print(f"❌ Database connection failed: {e}")
        return False


async def main():
    """Main setup function"""
    print("🚀 Setting up YouTube Community Platform database...")
    print(f"📍 Database URL: {settings.DATABASE_URL.split('@')[-1]}\n")

    try:
        # Verify connection
        if not await verify_database_connection():
            print("\n❌ Setup aborted due to database connection failure")
            return

        # Create tables
        await create_tables()

        # Create admin user
        await create_admin_user()

        # Create test users
        await create_test_users()

        # Display categories
        await display_categories()

        print("\n" + "=" * 60)
        print("🎉 Database setup completed successfully!")
        print("=" * 60)
        print("\n📝 Next steps:")
        print("1. Ensure .env file is configured with correct values")
        print("2. Run: uvicorn main:app --reload")
        print("3. Visit: http://localhost:8000/docs for API documentation")
        print("4. Click 'Authorize' button in Swagger UI")
        print("5. Login to get JWT token:")
        print("   - Admin: admin@ytcommunity.com / admin123")
        print("   - User: test1@example.com / password123")
        print("\n💡 To test authentication:")
        print("   1. Use /api/v1/auth/login endpoint")
        print("   2. Copy the 'access_token' from response")
        print("   3. Click 'Authorize' and paste: Bearer <token>")
        print("   4. Now you can test protected endpoints!")

    except Exception as e:
        print(f"\n❌ Setup failed: {e}")
        import traceback
        traceback.print_exc()
        raise


if __name__ == "__main__":
    asyncio.run(main())