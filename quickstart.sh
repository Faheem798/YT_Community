#!/bin/bash

# YouTube Community Platform - Quick Start Script
# This script automates the setup process

set -e  # Exit on error

echo "🚀 YouTube Community Platform - Quick Start"
echo "=========================================="
echo ""

# Colors for output
GREEN='\033[0;32m'
RED='\033[0;31m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Function to print colored output
print_success() {
    echo -e "${GREEN}✅ $1${NC}"
}

print_error() {
    echo -e "${RED}❌ $1${NC}"
}

print_warning() {
    echo -e "${YELLOW}⚠️  $1${NC}"
}

print_info() {
    echo -e "${YELLOW}ℹ️  $1${NC}"
}

# Check if Python is installed
echo "Checking Python installation..."
if ! command -v python3 &> /dev/null; then
    print_error "Python 3 is not installed. Please install Python 3.9+"
    exit 1
fi

PYTHON_VERSION=$(python3 --version | cut -d' ' -f2)
print_success "Python $PYTHON_VERSION found"

# Check if PostgreSQL is installed
echo ""
echo "Checking PostgreSQL installation..."
if ! command -v psql &> /dev/null; then
    print_error "PostgreSQL is not installed"
    print_info "Install it with: sudo apt install postgresql (Ubuntu/Debian)"
    print_info "Or: brew install postgresql (macOS)"
    exit 1
fi
print_success "PostgreSQL found"

# Check if PostgreSQL is running
if ! pg_isready &> /dev/null; then
    print_warning "PostgreSQL is not running"
    print_info "Starting PostgreSQL..."
    
    # Try to start PostgreSQL
    if command -v systemctl &> /dev/null; then
        sudo systemctl start postgresql
    elif command -v brew &> /dev/null; then
        brew services start postgresql
    fi
    
    sleep 2
    
    if ! pg_isready &> /dev/null; then
        print_error "Failed to start PostgreSQL"
        exit 1
    fi
fi
print_success "PostgreSQL is running"

# Create virtual environment
echo ""
echo "Setting up Python virtual environment..."
if [ ! -d "venv" ]; then
    python3 -m venv venv
    print_success "Virtual environment created"
else
    print_info "Virtual environment already exists"
fi

# Activate virtual environment
source venv/bin/activate
print_success "Virtual environment activated"

# Install dependencies
echo ""
echo "Installing Python dependencies..."
pip install --upgrade pip > /dev/null 2>&1
pip install -r requirements.txt > /dev/null 2>&1
print_success "Dependencies installed"

# Check if .env exists
echo ""
if [ ! -f ".env" ]; then
    print_warning ".env file not found"
    if [ -f ".env.example" ]; then
        cp .env.example .env
        print_success "Created .env from .env.example"
        print_warning "Please update .env with your actual credentials before continuing"
        print_info "Press Enter when ready..."
        read
    else
        print_error ".env.example not found. Please create .env manually"
        exit 1
    fi
else
    print_success ".env file found"
fi

# Create database
echo ""
echo "Setting up database..."

# Read database name from .env
DB_NAME=$(grep DATABASE_URL .env | cut -d'/' -f4 | cut -d'?' -f1)
if [ -z "$DB_NAME" ]; then
    DB_NAME="YT-Community"
fi

# Check if database exists
if psql -U postgres -lqt | cut -d \| -f 1 | grep -qw $DB_NAME; then
    print_info "Database $DB_NAME already exists"
    read -p "Do you want to recreate it? (y/N): " -n 1 -r
    echo
    if [[ $REPLY =~ ^[Yy]$ ]]; then
        dropdb -U postgres $DB_NAME
        createdb -U postgres $DB_NAME
        print_success "Database recreated"
    fi
else
    createdb -U postgres $DB_NAME
    print_success "Database $DB_NAME created"
fi

# Create test database
TEST_DB_NAME="${DB_NAME}-Test"
if ! psql -U postgres -lqt | cut -d \| -f 1 | grep -qw $TEST_DB_NAME; then
    createdb -U postgres $TEST_DB_NAME
    print_success "Test database $TEST_DB_NAME created"
fi

# Initialize database
echo ""
echo "Initializing database tables and seed data..."
python setup_database.py

# Run tests
echo ""
read -p "Do you want to run tests? (Y/n): " -n 1 -r
echo
if [[ ! $REPLY =~ ^[Nn]$ ]]; then
    echo "Running tests..."
    pytest tests/ -v --tb=short
fi

# Final instructions
echo ""
echo "=========================================="
print_success "Setup completed successfully!"
echo "=========================================="
echo ""
echo "📝 Next Steps:"
echo ""
echo "1. Start the server:"
echo "   uvicorn main:app --reload"
echo ""
echo "2. Open Swagger UI:"
echo "   http://localhost:8000/docs"
echo ""
echo "3. Test Accounts:"
echo "   Admin: admin@ytcommunity.com / admin123"
echo "   User:  test1@example.com / password123"
echo ""
echo "4. To test with Swagger UI:"
echo "   a) Use /api/v1/auth/login to get access_token"
echo "   b) Click 'Authorize' button (🔒)"
echo "   c) Enter: Bearer YOUR_ACCESS_TOKEN"
echo "   d) Test protected endpoints!"
echo ""
echo "📚 Documentation:"
echo "   - README.md - Project overview"
echo "   - TESTING_GUIDE.md - Complete testing guide"
echo "   - FIXES_AND_IMPROVEMENTS.md - All fixes applied"
echo ""
echo "🔧 Useful Commands:"
echo "   - Run server: uvicorn main:app --reload"
echo "   - Run tests: pytest tests/ -v"
echo "   - Check health: curl http://localhost:8000/health"
echo ""
print_success "Happy coding! 🎉"