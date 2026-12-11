# app.py — the Flask web server: two JSON API routes plus the built React app.
# Why one server for both: the browser loads the page and calls the API from the
# same address (http://localhost:5000), so there is only one container to deploy.

import os

from flask import Flask, jsonify, request, send_from_directory
from flask_cors import CORS

import config
from chatbot import ask

app = Flask(__name__, static_folder=None)  # we serve static files ourselves, below
CORS(app)  # lets a page on another port call the API; only a dev convenience here


@app.get("/api/health")
def health():
    """Tiny 'are you alive?' endpoint, used by the CI/CD smoke test and the UI footer."""
    return jsonify(status="ok", provider=config.LLM_PROVIDER, model=config.MODEL_NAME)


@app.post("/api/chat")
def chat():
    """Body: {"message": "...", "history": [...]}  ->  {"reply": "..."}"""
    body = request.get_json(silent=True) or {}
    message = body.get("message", "")
    history = body.get("history", [])
    if not message:
        return jsonify(error="Please send a non-empty 'message'."), 400
    try:
        return jsonify(reply=ask(message, history))
    except Exception as error:  # e.g. Ollama not running or model not pulled yet
        app.logger.exception("LLM call failed")
        return jsonify(error=f"The model could not answer: {error}"), 500


@app.get("/", defaults={"path": ""})
@app.get("/<path:path>")
def serve_react(path):
    """Send a real file if it exists (JS, CSS, images), otherwise index.html."""
    if not os.path.exists(os.path.join(config.STATIC_FOLDER, "index.html")):
        return "React build not found. In dev mode open http://localhost:5173 instead.", 404
    if path and os.path.exists(os.path.join(config.STATIC_FOLDER, path)):
        return send_from_directory(config.STATIC_FOLDER, path)
    return send_from_directory(config.STATIC_FOLDER, "index.html")
