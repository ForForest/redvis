#!/bin/bash
# Start Redvis - run both frontend and backend

ROOT="$(cd "$(dirname "$0")" && pwd)"
echo "Starting Redvis from $ROOT..."

# Start Python backend server
cd "$ROOT/backend"
source venv/bin/activate
python server.py &
BACKEND_PID=$!
echo "Backend started (pid $BACKEND_PID)"

# Start Next.js frontend
cd "$ROOT/frontend"
npm run dev &
FRONTEND_PID=$!
echo "Frontend started (pid $FRONTEND_PID)"

echo ""
echo "Redvis running at http://localhost:3000"
echo "Backend API at  http://localhost:8787"
echo ""
echo "Press Ctrl+C to stop both servers"

trap "kill $BACKEND_PID $FRONTEND_PID 2>/dev/null; exit" INT TERM
wait
