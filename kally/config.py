"""
Configuration manager for Kally.
Loads environment variables and enforces all storage on D: drive to protect congested C: drive.
Primary Cloud Service: AWS (Mumbai ap-south-1) with Bedrock & S3.
"""

from pathlib import Path
import os
from dotenv import load_dotenv

# Base paths - Strictly on D: drive
BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
DATA_DIR.mkdir(parents=True, exist_ok=True)

# Enforce external AI models & HuggingFace caches to D: drive
OLLAMA_MODELS_DIR = Path(os.getenv("OLLAMA_MODELS", "D:/OllamaModels"))
OLLAMA_MODELS_DIR.mkdir(parents=True, exist_ok=True)
os.environ["OLLAMA_MODELS"] = str(OLLAMA_MODELS_DIR)

HF_CACHE_DIR = Path(os.getenv("HF_HOME", "D:/CHERRY/.cache/huggingface"))
HF_CACHE_DIR.mkdir(parents=True, exist_ok=True)
os.environ["HF_HOME"] = str(HF_CACHE_DIR)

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

    # Storage Paths
    BASE_DIR = BASE_DIR
    DATA_DIR = DATA_DIR
    PRIMARY_DRIVE = "D:\\"
    SECONDARY_DRIVE = "C:\\"

    # Brain / LLM Modes: "local" (100% offline, zero cloud), "hybrid", "cloud"
    AI_MODE = os.getenv("KALLY_AI_MODE", "local")

    # Cloud Provider: "none", "aws_bedrock", "gemini", or "openai"
    CLOUD_PROVIDER = os.getenv("KALLY_CLOUD_PROVIDER", "none")

    # AWS Cloud Services (Region: Mumbai ap-south-1)
    AWS_REGION = os.getenv("AWS_REGION", "ap-south-1")
    AWS_ACCESS_KEY_ID = os.getenv("AWS_ACCESS_KEY_ID", "")
    AWS_SECRET_ACCESS_KEY = os.getenv("AWS_SECRET_ACCESS_KEY", "")
    AWS_BEDROCK_MODEL = os.getenv("AWS_BEDROCK_MODEL", "anthropic.claude-3-haiku-20240307-v1:0")
    AWS_S3_BUCKET = os.getenv("AWS_S3_BUCKET", "kally-backups-mumbai")

    # Optional Google Gemini fallback
    GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
    GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")

    # Local LLM (Ollama on NVIDIA RTX 3050 6GB)
    OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434")
    OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "qwen2.5:3b-instruct")

    # Voice & Neural Speech
    TTS_VOICE = os.getenv("KALLY_TTS_VOICE", "en-GB-RyanNeural")
    TTS_VOICE_TELUGU = os.getenv("KALLY_TTS_VOICE_TELUGU", "te-IN-MohanNeural")
    TTS_RATE = os.getenv("KALLY_TTS_RATE", "+0%")
    TTS_PITCH = os.getenv("KALLY_TTS_PITCH", "+0Hz")
    ENABLE_VOICE_OUT = os.getenv("KALLY_VOICE_OUT", "true").lower() == "true"
    ENABLE_VOICE_IN = os.getenv("KALLY_VOICE_IN", "true").lower() == "true"

    # UI / Desktop HUD
    HUD_HOST = os.getenv("HUD_HOST", "127.0.0.1")
    HUD_PORT = int(os.getenv("HUD_PORT", "8765"))
    AUTO_OPEN_HUD = os.getenv("AUTO_OPEN_HUD", "true").lower() == "true"

    # Memory & Database
    DB_PATH = DATA_DIR / "kally_memory.db"
    TASKS_DB_PATH = DATA_DIR / "tasks.db"
    SCHEDULES_DB_PATH = DATA_DIR / "schedules.db"
    MISSIONS_DB_PATH = DATA_DIR / "missions.db"
    SANDBOX_DIR = DATA_DIR / "sandbox"


