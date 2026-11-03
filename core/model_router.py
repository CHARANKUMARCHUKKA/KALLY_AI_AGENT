"""
Model Router for Kally.
Handles bilingual/Tanglish detection, internet connectivity testing,
and dynamic routing between Cloud AI, Local Ollama (RTX 3050), and Fast Local Intent.
"""

import re
import socket
from enum import Enum
from typing import Dict, Any, Optional
from kally.config import Config
from services.local_llm.ollama_service import OllamaService
from services.cloud_llm.cloud_service import CloudLLMService


class LanguageType(Enum):
    ENGLISH = "en"
    TELUGU = "te"
    TANGLISH = "tanglish"


class ModelRouter:
    TELUGU_UNICODE_RANGE = (0x0C00, 0x0C7F)
    
    # Common Tanglish markers (Telugu in English letters)
    TANGLISH_PATTERNS = [
        r"\b(eppudu|ela|ekkada|cheppu|chudu|undi|ledu|avunu|kadu|kavali|cheyyi)\b",
        r"\b(emiti|enti|endi|chesava|chestava|unnara|nenu|meeru|manaki|bavunnara)\b",
        r"\b(eeroju|repu|ninna|ippudu|taruvatha|anduku|enduku|chala|bagundi)\b"
    ]

    def __init__(self):
        self.ollama = OllamaService()
        self.cloud = CloudLLMService()

    def detect_language(self, text: str) -> LanguageType:
        """Identifies pure Telugu script, phonetic Tanglish, or English."""
        # Check Telugu Unicode script
        for char in text:
            if self.TELUGU_UNICODE_RANGE[0] <= ord(char) <= self.TELUGU_UNICODE_RANGE[1]:
                return LanguageType.TELUGU

        # Check Tanglish regex matches
        text_lower = text.lower()
        for pattern in self.TANGLISH_PATTERNS:
            if re.search(pattern, text_lower):
                return LanguageType.TANGLISH

        return LanguageType.ENGLISH

    def is_online(self) -> bool:
        """Fast 1.0s connectivity probe."""
        try:
            with socket.create_connection(("8.8.8.8", 53), timeout=1.0):
                return True
        except OSError:
            return False

    def select_engine(self, user_text: str) -> Dict[str, Any]:
        """
        Determines the optimal execution engine:
        - "FAST_INTENT": 0ms latency Windows command
        - "CLOUD": Gemini 2.5 Flash / OpenAI (Online, Telugu/Tanglish, Complex reasoning)
        - "LOCAL": Ollama on RTX 3050 6GB (Offline, Privacy, Quick response)
        - "OFFLINE_FALLBACK": When neither Cloud nor Ollama is reachable
        """
        lang = self.detect_language(user_text)
        online = self.is_online()

        # 1. Cloud routing condition: online and (cloud mode enabled OR Telugu/Tanglish query)
        if online and self.cloud.is_available() and Config.AI_MODE in ("hybrid", "cloud"):
            if lang in (LanguageType.TELUGU, LanguageType.TANGLISH):
                return {"engine": "CLOUD", "language": lang, "reason": "Bilingual/Tanglish cloud optimization"}
            return {"engine": "CLOUD", "language": lang, "reason": "Cloud primary"}

        # 2. Local routing: Ollama is running on RTX 3050
        if self.ollama.is_available():
            return {"engine": "LOCAL", "language": lang, "reason": "Local RTX 3050 inference"}

        # 3. Fallback
        return {"engine": "OFFLINE_FALLBACK", "language": lang, "reason": "Offline deterministic fallback"}
