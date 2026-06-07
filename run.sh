#!/usr/bin/env bash
# Saarathi — start backend + frontend for local development
set -e

cd "$(dirname "$0")"

# Load .env if present
if [ -f .env ]; then
  set -a
  source .env
  set +a
fi

# 1. Train reply classifier if not present
if [ ! -f artifacts/reply_clf.pkl ]; then
  echo "Training reply classifier..."
  .venv/bin/python -m ml.reply_clf
fi

# 2. Prescore donors if churn_scores table is empty
echo "Prescoring donors..."
.venv/bin/python -m ml.prescore 2>/dev/null || true

# 3. Start backend
echo "Starting Saarathi backend on http://localhost:8000 ..."
.venv/bin/uvicorn api.main:app --reload --port 8000 &
BACKEND_PID=$!

# 4. Start frontend
if [ -d frontend/node_modules ]; then
  echo "Starting frontend on http://localhost:5173 ..."
  # Force native arm64 on Apple Silicon: the universal node binary otherwise
  # inherits the parent terminal's arch (x86_64 under Rosetta), which makes
  # rollup/esbuild look for darwin-x64 native binaries instead of darwin-arm64.
  # NOTE: use sysctl, not `uname -m` — uname reports x86_64 under Rosetta and lies.
  if [ "$(sysctl -n hw.optional.arm64 2>/dev/null)" = "1" ] && command -v arch >/dev/null 2>&1; then
    cd frontend && arch -arm64 node node_modules/vite/bin/vite.js &
  else
    cd frontend && node node_modules/vite/bin/vite.js &
  fi
  FRONTEND_PID=$!
  cd ..
else
  echo "Run: cd frontend && npm install  (to set up the frontend)"
fi

echo ""
echo "  Backend:  http://localhost:8000"
echo "  Frontend: http://localhost:5173"
echo "  API docs: http://localhost:8000/docs"
echo ""
echo "Press Ctrl+C to stop."

wait $BACKEND_PID
