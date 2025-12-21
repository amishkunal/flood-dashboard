#!/bin/bash

# Flood Dashboard - Setup and Run Script
# This script sets up and runs both the FastAPI backend and Next.js frontend

set -e

echo "🌊 Flood Dashboard - Setup & Run"
echo "================================"
echo ""

# Colors for output
GREEN='\033[0;32m'
BLUE='\033[0;34m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Check if we're in the right directory
if [ ! -f "package.json" ]; then
    echo "❌ Error: package.json not found. Please run this script from the project root."
    exit 1
fi

# Step 1: Install Node.js dependencies
echo -e "${BLUE}📦 Step 1: Installing Node.js dependencies...${NC}"
if [ ! -d "node_modules" ]; then
    if command -v pnpm &> /dev/null; then
        echo "Using pnpm..."
        pnpm install
    elif command -v npm &> /dev/null; then
        echo "Using npm..."
        npm install
    else
        echo "❌ Error: Neither pnpm nor npm found. Please install Node.js."
        exit 1
    fi
else
    echo "✅ Node modules already installed"
fi
echo ""

# Step 2: Install Python dependencies for API
echo -e "${BLUE}🐍 Step 2: Installing Python dependencies for API...${NC}"
cd flood-risk-api
if [ ! -d "venv" ]; then
    echo "Creating Python virtual environment..."
    python3 -m venv venv
fi

source venv/bin/activate
pip install -q --upgrade pip
pip install -q -r requirements.txt
echo "✅ Python dependencies installed"
cd ..
echo ""

# Step 3: Check for environment variables
echo -e "${BLUE}⚙️  Step 3: Checking environment configuration...${NC}"
if [ -f "flood-risk-api/.env" ]; then
    echo "✅ Found .env file in flood-risk-api/"
else
    echo -e "${YELLOW}⚠️  No .env file found. The API will use SQLite (development mode).${NC}"
    echo "   To use PostgreSQL, create flood-risk-api/.env with:"
    echo "   DATABASE_URL=postgresql://user:password@host:port/database"
    echo "   PROJECT_API_KEY=your-api-key"
fi
echo ""

# Step 4: Set API URL for frontend (optional)
if [ -z "$NEXT_PUBLIC_API_BASE_URL" ]; then
    export NEXT_PUBLIC_API_BASE_URL="http://localhost:8000"
    echo -e "${YELLOW}ℹ️  Setting NEXT_PUBLIC_API_BASE_URL=http://localhost:8000${NC}"
    echo "   (You can override this by setting the environment variable)"
fi
echo ""

# Step 5: Start services
echo -e "${GREEN}🚀 Starting services...${NC}"
echo ""

# Function to cleanup on exit
cleanup() {
    echo ""
    echo -e "${YELLOW}🛑 Shutting down services...${NC}"
    kill $API_PID $FRONTEND_PID 2>/dev/null || true
    exit
}

trap cleanup SIGINT SIGTERM

# Start API server in background
echo -e "${BLUE}🔧 Starting FastAPI server on http://localhost:8000${NC}"
cd flood-risk-api
source venv/bin/activate
uvicorn main:app --reload --host 0.0.0.0 --port 8000 > ../api.log 2>&1 &
API_PID=$!
cd ..

# Wait a moment for API to start
sleep 2

# Check if API started successfully
if ps -p $API_PID > /dev/null; then
    echo -e "${GREEN}✅ API server started (PID: $API_PID)${NC}"
else
    echo -e "${YELLOW}⚠️  API server may have failed to start. Check api.log for details.${NC}"
fi
echo ""

# Start Next.js frontend
echo -e "${BLUE}🎨 Starting Next.js frontend on http://localhost:3001${NC}"
if command -v pnpm &> /dev/null; then
    pnpm dev > frontend.log 2>&1 &
else
    npm run dev > frontend.log 2>&1 &
fi
FRONTEND_PID=$!

# Wait a moment for frontend to start
sleep 3

if ps -p $FRONTEND_PID > /dev/null; then
    echo -e "${GREEN}✅ Frontend server started (PID: $FRONTEND_PID)${NC}"
else
    echo -e "${YELLOW}⚠️  Frontend server may have failed to start. Check frontend.log for details.${NC}"
fi
echo ""

echo -e "${GREEN}✨ Setup complete!${NC}"
echo ""
echo "📊 Services running:"
echo "   - Frontend: http://localhost:3001"
echo "   - API:      http://localhost:8000"
echo "   - API Docs: http://localhost:8000/docs"
echo ""
echo "📝 Logs:"
echo "   - API:      tail -f api.log"
echo "   - Frontend: tail -f frontend.log"
echo ""
echo "Press Ctrl+C to stop all services"
echo ""

# Wait for user interrupt
wait

