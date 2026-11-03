"""
Cloud LLM Service for Kally.
Handles Google Gemini (gemini-2.5-flash) and OpenAI inference.
"""

from typing import Dict, Any, List, Optional
from kally.config import Config


class CloudLLMService:
    def __init__(self):
        self.provider = Config.CLOUD_PROVIDER
        self.gemini_client = None

        if Config.GEMINI_API_KEY:
            try:
                from google import genai
                self.gemini_client = genai.Client(api_key=Config.GEMINI_API_KEY)
            except Exception as e:
                print(f"[Cloud Service] Google GenAI init failed: {e}")

    def is_available(self) -> bool:
        """Verifies if cloud service credentials and internet connection are active."""
        if not Config.GEMINI_API_KEY and not Config.OPENAI_API_KEY:
            return False

        # Fast network check
        try:
            import socket
            with socket.create_connection(("8.8.8.8", 53), timeout=1.2):
                return True
        except OSError:
            return False

    def generate(self, prompt: str, system_prompt: str = "", history: List[Dict[str, str]] = None) -> Optional[str]:
        """Generates response using Google Gemini."""
        if not self.gemini_client:
            return None

        contents = []
        if history:
            for item in history:
                contents.append({
                    "role": "user" if item["role"] == "user" else "model",
                    "parts": [{"text": item["content"]}]
                })
        contents.append({"role": "user", "parts": [{"text": prompt}]})

        try:
            response = self.gemini_client.models.generate_content(
                model=Config.GEMINI_MODEL,
                contents=contents,
                config={
                    "system_instruction": system_prompt,
                    "temperature": 0.5,
                }
            )
            return response.text.strip() if response.text else None
        except Exception as e:
            print(f"[Cloud LLM Error] {e}")
            return None
