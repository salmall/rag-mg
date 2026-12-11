# test_app.py — automated checks that run in CI before any image is built.
# They use the "fake" LLM, so they need no Ollama, no internet and no API key.
# Run from the backend/ folder with:  python -m pytest

import os

os.environ["LLM_PROVIDER"] = "fake"  # must be set BEFORE importing the app

from app import app  # noqa: E402
import chatbot  # noqa: E402
from chatbot import REFUSAL, retrieve  # noqa: E402

FAKE_REPLY = "Hello! I am a fake model used for testing."


def client():
    return app.test_client()


def test_health_returns_ok():
    response = client().get("/api/health")
    assert response.status_code == 200
    assert response.get_json() == {"status": "ok", "provider": "fake", "model": "llama3.2:3b"}


def test_chat_returns_fake_reply():
    response = client().post("/api/chat", json={"message": "What does ABS Fault mean?", "history": []})
    assert response.status_code == 200
    assert response.get_json()["reply"] == FAKE_REPLY


def test_chat_accepts_history():
    # "What should I do now?" alone matches no note, but together with the previous
    # question it does, so the follow-up reaches the model instead of being refused.
    history = [
        {"role": "user", "content": "My dashboard says Low Oil Pressure."},
        {"role": "assistant", "content": "Stop the car and check the oil level."},
    ]
    response = client().post("/api/chat", json={"message": "What should I do now?", "history": history})
    assert response.status_code == 200
    assert response.get_json()["reply"] == FAKE_REPLY


def test_chat_rejects_empty_message():
    response = client().post("/api/chat", json={"message": ""})
    assert response.status_code == 400


def test_retrieval_finds_the_right_note():
    results = retrieve("My dashboard says low oil pressure, what should I do?")
    assert results[0].startswith("## Low Oil Pressure")


def test_unrelated_questions_are_refused_without_the_model():
    # Guard 1: no note matches, so the LLM is never called.
    for question in ["Hi!", "Tell me a joke", "What is the capital of France?"]:
        response = client().post("/api/chat", json={"message": question, "history": []})
        assert response.status_code == 200
        assert response.get_json()["reply"] == REFUSAL


def test_topic_check_can_refuse(monkeypatch):
    # Guard 2: "brake" matches a note, but pretend the model judged it off-topic.
    monkeypatch.setattr(chatbot, "is_on_topic", lambda question: False)
    response = client().post("/api/chat", json={"message": "Write a poem about brake pads"})
    assert response.get_json()["reply"] == REFUSAL
