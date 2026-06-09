#!/bin/bash

echo "🚀 Starting Lottery Prediction UI Development Environment"
echo ""
echo "📍 Backend Server..."
cd backend
python -m venv venv

# Activate venv (for bash/zsh)
source venv/Scripts/activate || . venv/Scripts/activate

pip install -r requirements.txt
echo "✓ Backend dependencies installed"
echo ""
echo "Starting FastAPI server on http://localhost:8000"
uvicorn app.main:app --reload &
BACKEND_PID=$!

# Wait a moment for backend to start
sleep 3

# Frontend setup
echo ""
echo "📍 Frontend Setup..."
cd ../frontend
npm install
echo "✓ Frontend dependencies installed"
echo ""
echo "Starting React development server on http://localhost:3000"
npm run dev &
FRONTEND_PID=$!

echo ""
echo "✅ Development Environment Ready!"
echo ""
echo "Frontend: http://localhost:3000"
echo "Backend: http://localhost:8000"
echo "Backend Docs: http://localhost:8000/docs"
echo ""
echo "Press Ctrl+C to stop all servers"
echo ""

# Wait for both processes
wait $BACKEND_PID $FRONTEND_PID
