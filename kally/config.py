"""
Configuration manager for Kally.
Loads environment variables and sets defaults.
"""

from pathlib import Path
import os
from dotenv import load_dotenv

# Base paths
BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
DATA_DIR.mkdir(exist_ok=True)

# Load .env file
ENV_FILE = BASE_DIR / ".env"
if ENV_FILE.exists():
    load_dotenv(ENV_FILE)
else:
    load_dotenv()


class Config:
    # General Identity
    ASSISTANT_NAME = os.getenv("KALLY_NAME", "Kally")
    USER_NAME = os.getenv("KALLY_USER", "Sir")
    WAKE_WORD = os.getenv("KALLY_WAKE_WORD", "Hey Kally")

    # Brain / LLM Modes
    # Options: "hybrid", "cloud", "local"
    AI_MODE = os.getenv("KALLY_AI_MODE", "hybrid")

    # Cloud Provider: "gemini" or "openai"
    CLOUD_PROVIDER = os.getenv("KALLY_CLOUD_PROVIDER", "gemini")
    GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
    GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")

    OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
    OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")

    # Local LLM (Ollama)
    OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434")
    OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "llama3.2:latest")

    # Voice & Speech
    # e.g., "en-GB-RyanNeural" (British JARVIS male), "en-GB-SoniaNeural", "en-US-JennyNeural"
    TTS_VOICE = os.getenv("KALLY_TTS_VOICE", "en-GB-RyanNeural")
    TTS_RATE = os.getenv("KALLY_TTS_RATE", "+0%")
    TTS_PITCH = os.getenv("KALLY_TTS_PITCH", "+0Hz")
    ENABLE_VOICE_OUT = os.getenv("KALLY_VOICE_OUT", "true").lower() == "true"
    ENABLE_VOICE_IN = os.getenv("KALLY_VOICE_IN", "true").lower() == "true"

    # UI / HUD
    HUD_HOST = os.getenv("HUD_HOST", "127.0.0.1")
    HUD_PORT = int(os.getenv("HUD_PORT", "8765"))
    AUTO_OPEN_HUD = os.getenv("AUTO_OPEN_HUD", "true").lower() == "true"

    # Memory & Database
    DB_PATH = DATA_DIR / "kally_memory.db"

