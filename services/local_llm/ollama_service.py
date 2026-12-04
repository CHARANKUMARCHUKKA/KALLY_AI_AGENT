"""
Local LLM Service for Kally via Ollama on NVIDIA RTX 3050 (6GB VRAM).
Configured for efficient 3B/7B quantized execution.
"""

import httpx
from typing import Dict, Any, List, Optional
from kally.config import Config


class OllamaService:
    def __init__(self, base_url: str = None, default_model: str = None):
        self.base_url = (base_url or Config.OLLAMA_BASE_URL).rstrip("/")
        self.default_model = default_model or Config.OLLAMA_MODEL

    def is_available(self) -> bool:
        """Checks if local Ollama daemon is active."""
        try:
            with httpx.Client(timeout=1.0) as client:
                res = client.get(f"{self.base_url}/api/tags")
                return res.status_code == 200
        except Exception:
            return False

    def list_local_models(self) -> List[str]:
        """Returns list of models installed in local Ollama storage."""
        try:
            with httpx.Client(timeout=2.0) as client:
                res = client.get(f"{self.base_url}/api/tags")
                if res.status_code == 200:
                    data = res.json()
                    return [m["name"] for m in data.get("models", [])]
        except Exception:
            pass
        return []

    def generate(self, prompt: str, system_prompt: str = "", model: str = None) -> Optional[str]:
        """Synchronously queries local LLM with timeout."""
        target_model = model or self.default_model
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})

        try:
            with httpx.Client(timeout=25.0) as client:
                res = client.post(
                    f"{self.base_url}/api/chat",
                    json={
                        "model": target_model,
                        "messages": messages,
                        "stream": False,
                        "options": {
                            "temperature": 0.6,
                            "num_predict": 512
                        }
                    }
                )
                if res.status_code == 200:
                    return res.json().get("message", {}).get("content", "").strip()
        except Exception as e:
            print(f"[Ollama Service Error] {e}")
        return None

    def chat_with_tools(
        self,
        messages: List[Dict[str, Any]],
        tools: List[Dict[str, Any]],
        model: str = None
    ) -> Optional[Dict[str, Any]]:
        """
        Sends multi-turn conversation + JSON tool schemas to Ollama /api/chat.
        Returns structured assistant content and any requested tool_calls.
        """
        target_model = model or self.default_model
        payload: Dict[str, Any] = {
            "model": target_model,
            "messages": messages,
            "stream": False,
            "options": {
                "temperature": 0.2,
                "num_predict": 512
            }
        }
        if tools:
            payload["tools"] = tools

        try:
            with httpx.Client(timeout=30.0) as client:
                res = client.post(f"{self.base_url}/api/chat", json=payload)
                if res.status_code != 200:
                    return None

                msg = res.json().get("message", {})
                raw_calls = msg.get("tool_calls", []) or []
                parsed_calls = []
                for tc in raw_calls:
                    fn = tc.get("function", {})
                    args = fn.get("arguments", {})
                    if isinstance(args, str):
                        import json
                        try:
                            args = json.loads(args)
                        except json.JSONDecodeError:
                            args = {}
                    parsed_calls.append({
                        "name": fn.get("name", ""),
                        "arguments": args or {}
                    })

                return {
                    "content": (msg.get("content") or "").strip(),
                    "tool_calls": parsed_calls,
                    "raw_message": msg
                }
        except Exception as e:
            print(f"[Ollama Tool-Calling Error] {e}")
        return None
