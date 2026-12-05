#!/usr/bin/env bash
set -Eeuo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PID_DIR="$ROOT_DIR/.appzeon-pids"
LOG_DIR="$ROOT_DIR/logs"

mkdir -p "$PID_DIR" "$LOG_DIR"

echo "========== APPZEON STARTUP =========="

for cmd in python3 npm node; do
    command -v "$cmd" >/dev/null 2>&1 || {
        echo "ERROR: Required command not found: $cmd"
        exit 1
    }
done

command -v setsid >/dev/null 2>&1 || {
    echo "ERROR: setsid is required for safe process-group shutdown."
    exit 1
}

[[ -f "$ROOT_DIR/backend/requirements.txt" ]] || {
    echo "ERROR: backend/requirements.txt is missing."
    exit 1
}

[[ -f "$ROOT_DIR/frontend/package.json" ]] || {
    echo "ERROR: frontend/package.json is missing."
    exit 1
}

[[ -f "$ROOT_DIR/frontend/package-lock.json" ]] || {
    echo "ERROR: frontend/package-lock.json is missing."
    exit 1
}

if [[ ! -d "$ROOT_DIR/backend/.venv" ]]; then
    echo "Creating backend virtual environment..."
    python3 -m venv "$ROOT_DIR/backend/.venv"
fi

PYTHON="$ROOT_DIR/backend/.venv/bin/python"

echo "Installing backend dependencies..."
"$PYTHON" -m pip install --upgrade pip
"$PYTHON" -m pip install -r "$ROOT_DIR/backend/requirements.txt"

echo "Installing frontend dependencies..."
cd "$ROOT_DIR/frontend"
npm ci

echo "Building frontend..."
npm run build

if [[ -f "$PID_DIR/backend.pid" || -f "$PID_DIR/frontend.pid" ]]; then
    echo "ERROR: Existing APPZEON PID files found."
    echo "Run ./stop.sh first, then run ./start.sh again."
    exit 1
fi

echo "Starting FastAPI backend..."
nohup setsid bash -c '
    cd "$1"
    exec "$2" -m uvicorn app.main:app --host 0.0.0.0 --port 8000
' _ "$ROOT_DIR/backend" "$PYTHON" \
    > "$LOG_DIR/backend.log" 2>&1 < /dev/null &

BACKEND_PID=$!
echo "$BACKEND_PID" > "$PID_DIR/backend.pid"

sleep 2

if ! kill -0 "$BACKEND_PID" 2>/dev/null; then
    echo "ERROR: Backend failed to start. Check logs/backend.log"
    exit 1
fi

echo "Starting Next.js frontend..."
nohup setsid bash -c '
    cd "$1"
    exec npm run start -- --hostname 0.0.0.0 --port 3000
' _ "$ROOT_DIR/frontend" \
    > "$LOG_DIR/frontend.log" 2>&1 < /dev/null &

FRONTEND_PID=$!
echo "$FRONTEND_PID" > "$PID_DIR/frontend.pid"

sleep 3

if ! kill -0 "$FRONTEND_PID" 2>/dev/null; then
    echo "ERROR: Frontend failed to start. Check logs/frontend.log"
    exit 1
fi

echo ""
echo "APPZEON SERVICES STARTED"
echo "Frontend: http://localhost:3000"
echo "Backend:  http://localhost:8000"
echo "Swagger:  http://localhost:8000/docs"
echo "Logs:     $LOG_DIR"
echo "Stop:     ./stop.sh"
