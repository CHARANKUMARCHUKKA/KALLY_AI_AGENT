"""
Unified Cloud LLM Service for Kally.
Primary: AWS Bedrock (Mumbai ap-south-1 - Claude 3.5 / Llama 3 / Titan).
Fallback: Google Gemini (gemini-2.5-flash) / OpenAI.
"""

from typing import Dict, Any, List, Optional
from kally.config import Config
from .aws_service import AWSBedrockService


class CloudLLMService:
    def __init__(self):
        self.provider = Config.CLOUD_PROVIDER
        self.aws = AWSBedrockService()
        self.gemini_client = None

        if Config.GEMINI_API_KEY:
            try:
                from google import genai
                self.gemini_client = genai.Client(api_key=Config.GEMINI_API_KEY)
            except Exception as e:
                print(f"[Cloud Service] Google GenAI fallback init warning: {e}")

    def is_available(self) -> bool:
        """Verifies if cloud credentials (AWS or Gemini) and internet are active."""
        if self.aws.is_available():
            return True

        if Config.GEMINI_API_KEY:
            try:
                import socket
                with socket.create_connection(("8.8.8.8", 53), timeout=1.0):
                    return True
            except OSError:
                pass

        return False

    def generate(self, prompt: str, system_prompt: str = "", history: List[Dict[str, str]] = None) -> Optional[str]:
        """Routes cloud generation to AWS Bedrock first, then Gemini fallback."""
        # 1. Try AWS Bedrock if configured
        if self.aws.is_available():
            ans = self.aws.generate(prompt, system_prompt, history=history)
            if ans:
                return ans

        # 2. Try Gemini fallback
        if self.gemini_client:
            try:
                contents = []
                if history:
                    for item in history:
                        contents.append({
                            "role": "user" if item["role"] == "user" else "model",
                            "parts": [{"text": item["content"]}]
                        })
                contents.append({"role": "user", "parts": [{"text": prompt}]})

                response = self.gemini_client.models.generate_content(
                    model=Config.GEMINI_MODEL,
                    contents=contents,
                    config={
                        "system_instruction": system_prompt,
                        "temperature": 0.5,
                    }
                )
                if response.text:
                    return response.text.strip()
            except Exception as e:
                print(f"[Gemini Fallback Error] {e}")

        return None
