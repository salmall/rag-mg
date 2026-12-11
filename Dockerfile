# Dockerfile — the recipe for ONE image holding the Flask API and the built React app.
# Multi-stage: stage 1 uses Node to build the frontend; stage 2 copies only the result
# into a small Python image. Node, node_modules and source maps never reach the final image.

# ---------- Stage 1: build the React app ----------
# Start from a small official image that has Node 20 installed. "AS frontend" names the stage.
FROM node:20-alpine AS frontend
# All following commands run inside /build in this temporary image.
WORKDIR /build
# Copy ONLY the dependency files first. Docker caches each step ("layer"), so as long as
# these two files don't change, the slow "npm ci" below is reused from cache.
COPY frontend/package.json frontend/package-lock.json ./
# Install exactly the versions in package-lock.json.
RUN npm ci
# Now copy the rest of the frontend source code.
COPY frontend/ ./
# Produce the static website in /build/dist (plain HTML, CSS and JS files).
RUN npm run build

# ---------- Stage 2: the image we actually run ----------
# A fresh, slim Python image. Nothing from stage 1 is here unless we copy it.
FROM python:3.12-slim
# Print Python logs immediately (no buffering) so "docker compose logs" shows them live.
ENV PYTHONUNBUFFERED=1
# Our app lives in /app inside the container.
WORKDIR /app
# Same caching trick: copy requirements first, install, then copy code.
COPY backend/requirements.txt .
# Install Python packages; --no-cache-dir keeps pip's download cache out of the image.
RUN pip install --no-cache-dir -r requirements.txt
# Copy the backend code (app.py, chatbot.py, config.py, knowledge/, tests/).
COPY backend/ .
# Take ONLY the built website from stage 1 and put it where Flask looks for it.
COPY --from=frontend /build/dist ./static
# Document that the app listens on port 5000 (docker compose does the real mapping).
EXPOSE 5000
# Start gunicorn, a production web server: 2 worker processes, listening on all
# interfaces, with a long timeout because a small CPU-only model can be slow to answer.
CMD ["gunicorn", "--workers", "2", "--bind", "0.0.0.0:5000", "--timeout", "180", "app:app"]
