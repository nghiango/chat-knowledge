"""Local model configuration and diagnostics. No inference is needed for health checks."""
import json
from contextlib import contextmanager
from contextvars import ContextVar
import os
from urllib.request import urlopen

OLLAMA_URL = os.getenv("OLLAMA_URL", "http://127.0.0.1:11434").rstrip("/")
CHAT_MODEL = os.getenv("CHAT_MODEL", "qwen2.5:1.5b")


CHAT_CHOICES = ("qwen2.5:1.5b", "qwen3:4b", "qwen3:8b")
_selected = ContextVar("chat_model", default=None)


def chat_model():
    return _selected.get() or CHAT_MODEL


@contextmanager
def using_model(model):
    if model is not None and model not in CHAT_CHOICES:
        raise ValueError("Unknown chat model")
    token = _selected.set(model)
    try:
        yield
    finally:
        _selected.reset(token)


def chat_options():
    model = chat_model()
    return {"model": model, **({"think": False} if model.startswith("qwen3:") else {})}


MODELS = {
    "all-minilm": (384, "vectors.sqlite3"),
    "qwen3-embedding:0.6b": (1024, "vectors-qwen3.sqlite3"),
}
EMBED_MODEL = os.getenv("EMBED_MODEL", "all-minilm")
if EMBED_MODEL not in MODELS:
    raise ValueError("EMBED_MODEL must be one of: " + ", ".join(MODELS))
if not OLLAMA_URL.startswith(("http://", "https://")) or not CHAT_MODEL.strip():
    raise ValueError("Set a valid OLLAMA_URL and CHAT_MODEL")


def diagnostics(embedding):
    required = [embedding, CHAT_MODEL]
    try:
        with urlopen(OLLAMA_URL + "/api/tags", timeout=3) as response:
            names = {model["name"] for model in json.load(response)["models"]}
    except (OSError, ValueError, KeyError, TypeError):
        return dict(ollama="unavailable", models=required, ready=False)
    missing = [name for name in required if name not in names and name + ":latest" not in names]
    return dict(ollama="up", models=required, missing=missing, ready=not missing,
                chatModel=CHAT_MODEL, chatChoices=[name for name in CHAT_CHOICES if name in names])
