"""Configuration from environment variables (12-factor style)."""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
KB_DIR = Path(os.getenv("ASKIT_KB_DIR", ROOT / "kb"))
DATA_DIR = Path(os.getenv("ASKIT_DATA_DIR", ROOT / "data"))
OLLAMA_HOST = os.getenv("OLLAMA_HOST", "http://localhost:11434")
CHAT_MODEL = os.getenv("ASKIT_CHAT_MODEL", "llama3.2:3b")
EMBED_MODEL = os.getenv("ASKIT_EMBED_MODEL", "nomic-embed-text")
TOP_K = int(os.getenv("ASKIT_TOP_K", "4"))
TEMPERATURE = float(os.getenv("ASKIT_TEMPERATURE", "0.2"))
NUM_CTX = int(os.getenv("ASKIT_NUM_CTX", "8192"))
TRACING = bool(os.getenv("LANGFUSE_PUBLIC_KEY") and os.getenv("LANGFUSE_SECRET_KEY"))
