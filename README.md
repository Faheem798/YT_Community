# YouTube Community Platform - Backend API

A comprehensive FastAPI backend for a YouTube engagement platform that helps content creators grow their channels through community support.

## 🚀 Features

### Core Functionality
- **User Authentication**: JWT-based auth with refresh tokens
- **YouTube Integration**: Video metadata extraction and channel management
- **Point System**: Earn/spend points for video interactions
- **Video Management**: Submit, approve, and track video performance
- **Messaging System**: Basic messaging with image support (auto-delete after 3 days)
- **Admin Panel**: Comprehensive admin controls and analytics

### Advanced Features
- **Fraud Prevention**: Anti-self-view, IP tracking, device fingerprinting
- **Rate Limiting**: Intelligent rate limiting with Redis
- **Email Notifications**: Account verification, password reset, suspension notices
- **Real-time Analytics**: Dashboard with comprehensive statistics
- **Multi-mode Viewing**: Embedded player, direct links, or copy-text challenges

## 🛠 Tech Stack

- **FastAPI** - Modern Python web framework
- **SQLModel** - Database ORM with Pydantic integration
- **PostgreSQL** - Primary database
- **Redis** - Caching and rate limiting
- **JWT** - Authentication
- **Cloudinary** - Image storage for messages
- **YouTube Data API v3** - Video and channel information

## 📦 Installation

### Prerequisites
- Python 3.9+
- PostgreSQL 12+
- Redis (cloud.redis.io account)
- YouTube Data API keys
- SMTP email account (Gmail)

### 1. Clone and Setup
```bash
git clone <repository-url>
cd youtube-community-platform
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
pip install -r requirements.txt
```

### 2. Environment Configuration
```bash
cp .env.example .env
# Edit .env with your actual credentials
```

### 3. Database Setup
```bash
# Create PostgreSQL database
createdb YT-Community

# Initialize database
python setup_database.py

# Run migrations (if needed)
alembic upgrade head
```

### 4. Start the Server
```bash
uvicorn main:app --reload
```

The API will be available at `http://localhost:8000`

## 🔧 Configuration

### Environment Variables

| Variable | Description | Example |
|----------|-------------|---------|
| `DATABASE_URL` | PostgreSQL connection string | `postgresql+asyncpg://user:pass@localhost:5432/db` |
| `SECRET_KEY` | JWT secret key | `your-secret-key` |
| `YOUTUBE_API_KEYS` | YouTube Data API keys (JSON array) | `["key1", "key2"]` |
| `SMTP_LOGIN` | Email SMTP login | `your-email@gmail.com` |
| `REDIS_URL` | Redis connection string | `redis://user:pass@host:port` |
| `CLOUDINARY_*` | Cloudinary credentials for image storage | - |

## 🎯 API Endpoints

### Authentication
- `POST /api/v1/auth/register` - User registration
- `POST /api/v1/auth/login` - User login
- `POST /api/v1/auth/refresh` - Refresh access token
- `GET /api/v1/auth/verify-email/{token}` - Email verification

### Videos
- `POST /api/v1/videos/` - Submit video for approval
- `GET /api/v1/videos/` - List approved videos (with filters)
- `GET /api/v1/videos/{id}` - Get video details
- `POST /api/v1/videos/{id}/start` - Start video viewing session
- `POST /api/v1/videos/{id}/complete` - Complete viewing and earn points

### Users
- `GET /api/v1/users/me` - Get current user profile
- `PUT /api/v1/users/me` - Update profile
- `GET /api/v1/users/leaderboard/top` - Top users by points

### Dashboard
- `GET /api/v1/dashboard/stats` - User statistics
- `GET /api/v1/dashboard/videos` - User's submitted videos
- `GET /api/v1/dashboard/point-history` - Point transaction history

### Messages
- `GET /api/v1/messages/conversations` - List conversations
- `POST /api/v1/messages/send` - Send text message
- `POST /api/v1/messages/send-image` - Send image message

### Admin (Admin role required)
- `GET /api/v1/admin/dashboard` - System statistics
- `GET /api/v1/admin/videos/pending` - Videos pending approval
- `PUT /api/v1/admin/videos/{id}` - Approve/reject videos
- `GET /api/v1/admin/users` - Manage users
- `PUT /api/v1/admin/users/{id}/status` - Suspend/ban users

## 🏗 Database Schema

### Core Models
- **User**: User accounts with authentication and profile data
- **Video**: YouTube video submissions with engagement tracking  
- **VideoView**: Individual video viewing sessions and points earned
- **PointTransaction**: All point-related transactions for auditing
- **Message**: User-to-user messaging system
- **Conversation**: Message thread management

## 🔒 Security Features

### Authentication
- JWT access tokens (30min expiry)
- Refresh tokens (7 days expiry) 
- Password hashing with bcrypt
- Email verification required

### Fraud Prevention
- Self-view detection
- IP address tracking
- Device fingerprinting
- Subscription fraud detection (sub/unsub cycles)
- Rate limiting per user and IP

### Rate Limits
- Registration: 3 accounts per IP per day
- Video submission: 5 per user per day
- Video watching: 100 per user per day
- Messages: 200 per user per day

## 📊 Point System

### Earning Points
- **Video Viewing**: 5-25 points based on watch percentage
  - 25% watched: 5 points
  - 50% watched: 10 points  
  - 75% watched: 15 points
  - 100% watched: 25 points
- **Interactions**: Like (3pt), Comment (5pt), Subscribe (50pt)
- **Alternative modes**: Direct link (15pt), Copy text (25pt)
- **Daily login bonus**: 10 points

### Spending Points
- Video submission: User-defined amount
- Points are deducted when video is submitted
- Points are distributed to viewers based on their interactions

## 🎮 How It Works

### For Content Creators
1. Register and verify email
2. Add YouTube channel URL to profile
3. Submit videos with point budget and interaction requirements
4. Admin approves/configures video distribution
5. Track performance through analytics dashboard

### For Viewers
1. Browse approved videos by category/preference
2. Click "Start" on video to begin earning session
3. System assigns viewing mode (embed/link/copy-text) and required interactions
4. Complete requirements to earn points
5. Use earned points to promote own videos

### For Admins
1. Review and approve/reject submitted videos
2. Configure engagement percentages and viewing modes
3. Monitor system health and user activity
4. Handle fraud reports and user management
5. Access comprehensive analytics

## 📈 Analytics & Monitoring

### User Dashboard
- Points earned/spent over time
- Video performance metrics
- Category preferences analysis
- Leaderboard position

### Admin Dashboard
- System-wide statistics
- User registration trends
- Point economy health
- Fraud detection reports
- Popular categories

## 🔧 Development

### Running Tests
```bash
pytest
```

### Code Formatting
```bash
black .
isort .
flake8
```

### Database Migrations
```bash
# Create new migration
alembic revision --autogenerate -m "Description"

# Apply migrations
alembic upgrade head
```

## 🚀 Production Deployment

### Environment Setup
- Use strong JWT secret keys
- Enable PostgreSQL connection pooling
- Configure Redis with persistence
- Set up SSL certificates
- Use environment-specific settings

### Monitoring
- Set up logging with structured logs
- Monitor Redis memory usage
- Track API response times
- Monitor point economy balance

## 📝 API Documentation

Once running, visit:
- **Swagger UI**: `http://localhost:8000/docs`
- **ReDoc**: `http://localhost:8000/redoc`

## 🤝 Contributing

1. Fork the repository
2. Create feature branch (`git checkout -b feature/amazing-feature`)
3. Commit changes (`git commit -m 'Add amazing feature'`)
4. Push to branch (`git push origin feature/amazing-feature`)
5. Open Pull Request

## 📄 License

This project is licensed under the MIT License.

## 🆘 Support

For support and questions:
- Create an issue in the repository
- Check the API documentation at `/docs`
- Review the configuration examples

---

**Default Admin Account:**
- Email: `admin@ytcommunity.com`
- Password: `admin123` 
- **⚠️ Change this in production!**