# ── Stage 1: build the React frontend ────────────────────────────────────────
FROM node:22-alpine AS frontend-build
WORKDIR /app/frontend
COPY frontend/package*.json ./
RUN npm ci --prefer-offline
COPY frontend/ ./
RUN npm run build

# ── Stage 2: Python backend + embedded frontend ───────────────────────────────
FROM python:3.11-slim
WORKDIR /app

COPY requirements.txt .
# Install build dependencies, python packages, then purge build dependencies to remove bloat
RUN apt-get update && apt-get install -y --no-install-recommends gcc \
    && pip install --no-cache-dir -r requirements.txt \
    && apt-get purge -y --auto-remove gcc \
    && rm -rf /var/lib/apt/lists/*

# App source
COPY api/       ./api/
COPY ml/        ./ml/
COPY data/      ./data/
COPY artifacts/ ./artifacts/

# Embed the built frontend so a single container serves everything
COPY --from=frontend-build /app/frontend/dist ./frontend/dist

# Pre-train classifiers if pkl files are missing (shouldn't be in prod — artifacts/ is copied above)
RUN python -m ml.reply_clf 2>/dev/null || true

EXPOSE 8000

# Three env switches control the entire local↔cloud behaviour (defaults = local/mock/sim)
ENV STORE_BACKEND=local \
    LLM_BACKEND=mock \
    CHANNEL_BACKEND=sim \
    PORT=8000

CMD ["sh", "-c", "if [ \"$STORE_BACKEND\" != \"dynamo\" ]; then python -m ml.prescore 2>/dev/null; fi; exec uvicorn api.main:app --host 0.0.0.0 --port $PORT"]
