# main.py - FIXED VERSION for OpenAPI Authorization

from fastapi import FastAPI, HTTPException, Depends, status, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from fastapi.openapi.models import OAuthFlows as OAuthFlowsModel
from fastapi.openapi.utils import get_openapi
from sqlmodel import SQLModel
import asyncio
import logging
from contextlib import asynccontextmanager
from datetime import datetime
from app.core.config import settings
from app.core.database import engine
from app.api.v1 import auth, users, videos, admin, dashboard, messages
from app.core.security import verify_token
from app.models.user import User

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

security = HTTPBearer()

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Create tables on startup
    async with engine.begin() as conn:
        await conn.run_sync(SQLModel.metadata.create_all)
    
    logger.info("Database tables created successfully")
    yield
    
    # Cleanup on shutdown
    logger.info("Application shutting down")

# Custom OpenAPI schema for better authorization
def custom_openapi():
    if app.openapi_schema:
        return app.openapi_schema
    
    openapi_schema = get_openapi(
        title="YouTube Community Platform API",
        version="1.0.0",
        description="A comprehensive API for YouTube content creators community platform",
        routes=app.routes,
    )
    
    # Add security scheme
    openapi_schema["components"]["securitySchemes"] = {
        "Bearer": {
            "type": "http",
            "scheme": "bearer",
            "bearerFormat": "JWT",
            "description": "Enter your JWT token in the format: Bearer <token>"
        }
    }
    
    # Add security requirement to all protected endpoints
    for path_data in openapi_schema["paths"].values():
        for method_data in path_data.values():
            if isinstance(method_data, dict) and "tags" in method_data:
                # Don't require auth for auth endpoints
                if method_data.get("tags", [None])[0] not in ["Authentication"]:
                    method_data["security"] = [{"Bearer": []}]
    
    app.openapi_schema = openapi_schema
    return app.openapi_schema

app = FastAPI(
    title="YouTube Community Platform API",
    description="A platform for YouTube content creators to help each other grow",
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
)

# Set custom OpenAPI
app.openapi = custom_openapi

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000", 
        "http://localhost:5173",
        "http://127.0.0.1:3000",
        "http://127.0.0.1:5173"
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers with better tags and descriptions
app.include_router(
    auth.router, 
    prefix="/api/v1/auth", 
    tags=["Authentication"],
    responses={
        401: {"description": "Unauthorized"},
        422: {"description": "Validation Error"}
    }
)

app.include_router(
    users.router, 
    prefix="/api/v1/users", 
    tags=["Users"],
    dependencies=[Depends(verify_token)],
    responses={
        401: {"description": "Unauthorized"},
        403: {"description": "Forbidden"}
    }
)

app.include_router(
    videos.router, 
    prefix="/api/v1/videos", 
    tags=["Videos"],
    responses={
        422: {"description": "Validation Error"}
    }
)

app.include_router(
    dashboard.router, 
    prefix="/api/v1/dashboard", 
    tags=["Dashboard"],
    dependencies=[Depends(verify_token)],
    responses={
        401: {"description": "Unauthorized"}
    }
)

app.include_router(
    messages.router, 
    prefix="/api/v1/messages", 
    tags=["Messages"],
    dependencies=[Depends(verify_token)],
    responses={
        401: {"description": "Unauthorized"}
    }
)

app.include_router(
    admin.router, 
    prefix="/api/v1/admin", 
    tags=["Admin"],
    responses={
        401: {"description": "Unauthorized"},
        403: {"description": "Admin access required"}
    }
)

@app.get("/", tags=["Root"])
async def root():
    """Root endpoint with API information"""
    return {
        "message": "YouTube Community Platform API", 
        "version": "1.0.0",
        "docs": "/docs",
        "redoc": "/redoc",
        "status": "online"
    }

@app.get("/health", tags=["Health"])
async def health_check():
    """Health check endpoint"""
    try:
        # Test database connection
        async with engine.begin() as conn:
            await conn.execute("SELECT 1")
        
        return {
            "status": "healthy", 
            "database": "connected",
            "timestamp": datetime.utcnow().isoformat()
        }
    except Exception as e:
        logger.error(f"Health check failed: {e}")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Service unavailable"
        )

# Add a test endpoint for authorization
@app.get("/api/v1/test-auth", tags=["Authentication"])
async def test_auth_endpoint(current_user: User = Depends(verify_token)):
    """Test endpoint to verify JWT authentication is working"""
    return {
        "message": "Authentication successful!",
        "user": {
            "id": current_user.id,
            "username": current_user.username,
            "email": current_user.email,
            "role": current_user.role,
            "total_points": current_user.total_points
        }
    }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
        log_level="info"
    )