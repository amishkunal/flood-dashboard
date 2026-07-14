#!/bin/bash

# Start the Flood Risk API server

cd "$(dirname "$0")/flood-risk-api"

if [ ! -d "venv" ]; then
    echo "❌ Virtual environment not found. Please run ./run.sh first to set up the project."
    exit 1
fi

source venv/bin/activate

echo "🚀 Starting Flood Risk API on http://localhost:8000"
echo "📚 API Docs will be available at http://localhost:8000/docs"
echo ""
echo "Press Ctrl+C to stop the server"
echo ""

uvicorn main:app --reload --host 0.0.0.0 --port 8000




