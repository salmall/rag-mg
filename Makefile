# Makefile — short names for the commands you type most often.
# Run "make dev", "make test", "make up", "make down" or "make logs" from the project root.
# (Recipe lines must start with a TAB, not spaces.)

.PHONY: install dev test up down logs

# One-time setup for dev mode: a Python virtual env + the frontend's node_modules.
install:
	python3.12 -m venv backend/.venv
	backend/.venv/bin/pip install -r backend/requirements.txt
	cd frontend && npm ci

# Dev mode: Ollama in Docker, Flask + Vite on your laptop with live reload.
# Ctrl+C stops both dev servers (Ollama keeps running; "make down" stops it).
dev:
	docker compose up -d ollama ollama-pull
	trap 'kill 0' INT; \
	(cd backend && OLLAMA_BASE_URL=http://localhost:11434 .venv/bin/flask --app app run --debug --port 5000) & \
	(cd frontend && npm run dev) & \
	wait

# Run the backend tests with the fake model (exactly what CI does).
test:
	cd backend && LLM_PROVIDER=fake .venv/bin/python -m pytest -v

# Build the image locally and start everything in the background.
up:
	docker compose up --build -d

# Stop and remove the containers (downloaded models are kept in the volume).
down:
	docker compose down

# Follow the app's logs (Ctrl+C to stop following).
logs:
	docker compose logs -f app
