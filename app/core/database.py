# app/core/database.py
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from sqlalchemy.orm import declarative_base
from typing import AsyncGenerator
import logging

from app.core.config import settings

# Configure SQLAlchemy logging (remove duplicate logging)
logging.getLogger('sqlalchemy.engine').setLevel(logging.WARNING)  # Only show warnings/errors

# Create async engine with proper settings
engine = create_async_engine(
    settings.DATABASE_URL,
    echo=False,  # Disable echo to prevent duplicate logs
    pool_pre_ping=True,
    pool_size=10,
    max_overflow=20,
    pool_recycle=3600,
)

# Create session factory with proper configuration
AsyncSessionLocal = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,  # Prevent lazy loading issues
    autocommit=False,  # Explicit transaction control
    autoflush=False,  # Prevent automatic flushes
)

Base = declarative_base()


async def get_session() -> AsyncGenerator[AsyncSession, None]:
    """
    Dependency for getting async database sessions.
    Properly handles transaction lifecycle.
    """
    async with AsyncSessionLocal() as session:
        try:
            yield session
            # Commit only if there were changes and no errors
            if session.in_transaction():
                await session.commit()
        except Exception as e:
            # Rollback on error
            await session.rollback()
            raise
        finally:
            # Always close the session
            await session.close()


async def init_db():
    """Initialize database tables"""
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


async def close_db():
    """Close database connections"""
    await engine.dispose()