"""
Script to initialize the database and create initial data
"""
import asyncio
from sqlalchemy.ext.asyncio import create_async_engine
from sqlmodel import SQLModel, select

from app.core.config import settings
from app.core.security import hash_password
from app.models.user import User, UserRole
from app.models.video import Video
from app.models.message import Message


async def create_tables():
    """Create all database tables"""
    engine = create_async_engine(settings.DATABASE_URL)

    async with engine.begin() as conn:
        await conn.run_sync(SQLModel.metadata.create_all)

    print("✅ Database tables created successfully!")


async def create_admin_user():
    """Create initial admin user"""
    from app.core.database import async_session

    async with async_session() as session:
        # Check if admin already exists
        statement = select(User).where(User.email == "admin@ytcommunity.com")
        result = await session.execute(statement)
        existing_admin = result.first()

        if existing_admin:
            print("❌ Admin user already exists!")
            return

        # Create admin user
        admin_user = User(
            username="admin",
            email="admin@ytcommunity.com",
            # make sure password is string to avoid bcrypt 72-byte error
            password_hash=hash_password(str("admin123")),
            role=UserRole.ADMIN,
            display_name="System Administrator",
            email_verified=True,
            total_points=10000,
        )

        session.add(admin_user)
        await session.commit()
        await session.refresh(admin_user)

        print("✅ Admin user created!")
        print(f"   Email: admin@ytcommunity.com")
        print(f"   Password: admin123")
        print(f"   ID: {admin_user.id}")


async def create_sample_categories():
    """Create sample video categories"""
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
    ]
    print(f"✅ Sample categories: {', '.join(categories)}")


async def main():
    """Main setup function"""
    print("🚀 Setting up YouTube Community Platform database...")

    try:
        await create_tables()
        await create_admin_user()
        await create_sample_categories()

        print("\n🎉 Database setup completed successfully!")
        print("\n📝 Next steps:")
        print("1. Copy .env.example to .env and update values")
        print("2. Run: uvicorn main:app --reload")
        print("3. Visit: http://localhost:8000/docs for API documentation")
        print("4. Login as admin: admin@ytcommunity.com / admin123")

    except Exception as e:
        print(f"❌ Setup failed: {e}")
        raise


if __name__ == "__main__":
    asyncio.run(main())
