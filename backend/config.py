# config.py — reads every setting from environment variables, in one place.
# Why: the SAME code runs on your laptop, in CI and in Docker. Only the
# environment changes, so we never edit code to switch models or URLs.

import os

# Which LLM backend to use: "ollama" (local), "openai" (cloud) or "fake" (tests/CI).
LLM_PROVIDER = os.getenv("LLM_PROVIDER", "ollama").lower()

# The model name. For Ollama this must be a model you have pulled.
MODEL_NAME = os.getenv("MODEL_NAME", "llama3.2:3b")

# Where Ollama listens. "ollama" is the service name inside docker compose.
# In dev mode (outside Docker) you set this to http://localhost:11434.
OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://ollama:11434")

# Only read when LLM_PROVIDER=openai.
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")

# Folder holding the built React app (the Dockerfile copies it here).
STATIC_FOLDER = os.path.join(os.path.dirname(__file__), "static")

# Folder holding the documents the bot can look things up in (the "R" in RAG).
KNOWLEDGE_FOLDER = os.path.join(os.path.dirname(__file__), "knowledge")
