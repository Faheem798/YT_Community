# main.py - PRODUCTION READY VERSION with Swagger UI Auth

from fastapi import FastAPI, HTTPException, Depends, status, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from fastapi.responses import JSONResponse
from sqlmodel import SQLModel
import logging
from contextlib import asynccontextmanager
from datetime import datetime

from app.core.config import settings
from app.core.database import engine, close_db
from app.api.v1 import auth, users, videos, admin, dashboard, messages, notifications
from app.core.security import verify_token
from app.models.user import User

# Configure logging
logging.basicConfig(
    level=logging.INFO if settings.DEBUG else logging.WARNING,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

security = HTTPBearer()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan events"""
    # Startup
    logger.info("🚀 Starting YouTube Community Platform API...")
    
    try:
        # Create database tables
        async with engine.begin() as conn:
            await conn.run_sync(SQLModel.metadata.create_all)
        logger.info("✅ Database tables initialized")
    except Exception as e:
        logger.error(f"❌ Database initialization failed: {e}")
        raise
    
    yield
    
    # Shutdown
    logger.info("👋 Shutting down YouTube Community Platform API...")
    await close_db()
    logger.info("✅ Cleanup completed")


# Create FastAPI app
app = FastAPI(
    title="YouTube Community Platform API",
    description="""
    ## 🎥 YouTube Community Platform
    
    A comprehensive platform for YouTube content creators to help each other grow through community engagement.
    
    ### 🔐 Authentication
    
    1. **Register** a new account at `/api/v1/auth/register`
    2. **Login** to get your JWT tokens at `/api/v1/auth/login`
    3. Click the **"Authorize"** button (🔒) at the top right
    4. Enter: `Bearer YOUR_ACCESS_TOKEN` (include the word "Bearer" followed by a space)
    5. Click **"Authorize"** and close the dialog
    6. Now you can test all protected endpoints!
    
    ### 👤 Test Accounts
    
    After running `python setup_database.py`:
    - **Admin**: admin@ytcommunity.com / admin123
    - **User**: test1@example.com / password123
    
    ### 📚 Main Features
    
    - **Authentication**: JWT-based auth with refresh tokens
    - **Videos**: Submit and watch YouTube videos for points
    - **Points System**: Earn points by engaging, spend to promote
    - **Dashboard**: Track your stats and performance
    - **Messaging**: Send text and images to other users
    - **Admin Panel**: Comprehensive management tools
    
    ### 🔗 External APIs Used
    
    - YouTube Data API v3
    - Redis Cloud
    - Cloudinary (image storage)
    - Gmail SMTP (notifications)
    """,
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json",
    contact={
        "name": "YouTube Community Platform",
        "email": "support@ytcommunity.com",
    },
    license_info={
        "name": "MIT License",
    }
)

# Custom OpenAPI schema for Swagger UI Authorization
def custom_openapi():
    if app.openapi_schema:
        return app.openapi_schema
    
    from fastapi.openapi.utils import get_openapi
    
    openapi_schema = get_openapi(
        title=app.title,
        version=app.version,
        description=app.description,
        routes=app.routes,
    )
    
    # Add Bearer token security scheme
    openapi_schema["components"]["securitySchemes"] = {
        "BearerAuth": {
            "type": "http",
            "scheme": "bearer",
            "bearerFormat": "JWT",
            "description": "Enter your JWT token in the format: **Bearer &lt;token&gt;**"
        }
    }
    
    # Apply security to protected endpoints
    for path, path_item in openapi_schema["paths"].items():
        for method, operation in path_item.items():
            if method in ["get", "post", "put", "delete", "patch"]:
                # Don't require auth for public endpoints
                if not any(tag in operation.get("tags", []) for tag in ["Root", "Health", "Authentication"]):
                    # Check if endpoint is not explicitly public
                    if not (path == "/api/v1/videos/" and method == "get"):
                        operation["security"] = [{"BearerAuth": []}]
    
    app.openapi_schema = openapi_schema
    return app.openapi_schema

app.openapi = custom_openapi

# CORS configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://localhost:5173",
        "http://127.0.0.1:3000",
        "http://127.0.0.1:5173",
        # Add your production frontend URL here
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["*"]
)

# Global exception handler
@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    """Global exception handler for unhandled errors"""
    logger.error(f"Unhandled exception: {exc}", exc_info=True)
    
    if settings.DEBUG:
        return JSONResponse(
            status_code=500,
            content={
                "detail": str(exc),
                "type": type(exc).__name__,
                "path": str(request.url)
            }
        )
    
    return JSONResponse(
        status_code=500,
        content={"detail": "Internal server error"}
    )

# Include routers
app.include_router(
    auth.router,
    prefix="/api/v1/auth",
    tags=["Authentication"],
)

app.include_router(
    users.router,
    prefix="/api/v1/users",
    tags=["Users"],
)

app.include_router(
    videos.router,
    prefix="/api/v1/videos",
    tags=["Videos"],
)

app.include_router(
    dashboard.router,
    prefix="/api/v1/dashboard",
    tags=["Dashboard"],
)

app.include_router(
    messages.router,
    prefix="/api/v1/messages",
    tags=["Messages"],
)

app.include_router(
    notifications.router,
    prefix="/api/v1/notifications",
    tags=["Notifications"],
)

app.include_router(
    admin.router,
    prefix="/api/v1/admin",
    tags=["Admin"],
)

# Root endpoints
@app.get("/", tags=["Root"])
async def root():
    """
    Root endpoint - API information
    """
    return {
        "message": "YouTube Community Platform API",
        "version": "1.0.0",
        "status": "online",
        "docs": {
            "swagger": "/docs",
            "redoc": "/redoc",
            "openapi": "/openapi.json"
        },
        "endpoints": {
            "auth": "/api/v1/auth",
            "users": "/api/v1/users",
            "videos": "/api/v1/videos",
            "dashboard": "/api/v1/dashboard",
            "messages": "/api/v1/messages",
            "admin": "/api/v1/admin"
        },
        "timestamp": datetime.utcnow().isoformat()
    }


@app.get("/health", tags=["Health"])
async def health_check():
    """
    Health check endpoint - Verify API and database connectivity
    """
    try:
        # Test database connection
        async with engine.connect() as conn:
            await conn.execute("SELECT 1")
        
        return {
            "status": "healthy",
            "database": "connected",
            "environment": settings.ENVIRONMENT,
            "timestamp": datetime.utcnow().isoformat()
        }
    except Exception as e:
        logger.error(f"Health check failed: {e}")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Service unhealthy: {str(e)}"
        )


@app.get("/api/v1/test-auth", tags=["Authentication"])
async def test_authentication(current_user: User = Depends(verify_token)):
    """
    Test endpoint to verify JWT authentication
    
    Use this to test if your Bearer token is working correctly:
    1. Login to get access_token
    2. Click "Authorize" button
    3. Enter: Bearer YOUR_ACCESS_TOKEN
    4. Call this endpoint
    """
    return {
        "message": "✅ Authentication successful!",
        "user": {
            "id": current_user.id,
            "username": current_user.username,
            "email": current_user.email,
            "role": current_user.role,
            "status": current_user.status,
            "total_points": current_user.total_points,
            "email_verified": current_user.email_verified
        },
        "timestamp": datetime.utcnow().isoformat()
    }


# Request logging middleware (optional, for debugging)
@app.middleware("http")
async def log_requests(request: Request, call_next):
    """Log all incoming requests"""
    start_time = datetime.utcnow()
    
    # Log request
    logger.info(f"📨 {request.method} {request.url.path}")
    
    # Process request
    response = await call_next(request)
    
    # Log response
    process_time = (datetime.utcnow() - start_time).total_seconds()
    logger.info(
        f"📤 {request.method} {request.url.path} "
        f"- Status: {response.status_code} "
        f"- Time: {process_time:.3f}s"
    )
    
    return response


if __name__ == "__main__":
    import uvicorn
    
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8000,
        reload=settings.DEBUG,
        log_level="info" if settings.DEBUG else "warning",
        access_log=settings.DEBUG
    )