#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT_DIR"

VENV_PYTHON="$ROOT_DIR/backend/.venv/bin/python"
if [ ! -x "$VENV_PYTHON" ]; then
  echo "Creating Python virtual environment in backend/.venv..."
  python3 -m venv "$ROOT_DIR/backend/.venv"
fi

if ! "$VENV_PYTHON" -c "import fastapi, uvicorn, google.genai, pypdf, pydantic_settings, numpy" 2>/dev/null; then
  echo "Installing backend dependencies into backend/.venv..."
  "$VENV_PYTHON" -m pip install -r "$ROOT_DIR/backend/requirements.txt"
fi

if [ ! -f "$ROOT_DIR/backend/.env" ] && [ -f "$ROOT_DIR/backend/.env.example" ]; then
  cp "$ROOT_DIR/backend/.env.example" "$ROOT_DIR/backend/.env"
  echo "Created backend/.env from .env.example. Add your API key there."
fi

if [ ! -d "$ROOT_DIR/frontend/node_modules" ]; then
  echo "Installing frontend dependencies..."
  npm --prefix "$ROOT_DIR/frontend" install
fi

"$VENV_PYTHON" "$ROOT_DIR/backend/run.py" &
BACKEND_PID=$!

cleanup() {
  if kill -0 "$BACKEND_PID" 2>/dev/null; then
    kill "$BACKEND_PID"
  fi
}
trap cleanup EXIT INT TERM

npm --prefix "$ROOT_DIR/frontend" run dev
