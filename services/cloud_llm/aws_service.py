"""
AWS Bedrock and Cloud Services for Kally.
Region: AWS Mumbai (ap-south-1).
Uses the unified AWS Bedrock Converse API to seamlessly support:
- Amazon Nova (Micro / Lite / Pro)
- Meta Llama 3.1 / 3.2 / 3.3
- Anthropic Claude (3.5 Haiku / Sonnet)
- Mistral AI
Also provides automated encrypted backup to Amazon S3.
"""

import json
import socket
from typing import Dict, Any, List, Optional
from kally.config import Config


class AWSBedrockService:
    def __init__(self):
        self.region = Config.AWS_REGION
        self.model_id = Config.AWS_BEDROCK_MODEL
        self.bedrock_client = None
        self.s3_client = None
        self._init_clients()

    def _init_clients(self):
        if Config.AWS_ACCESS_KEY_ID and Config.AWS_SECRET_ACCESS_KEY:
            try:
                import boto3
                self.bedrock_client = boto3.client(
                    service_name="bedrock-runtime",
                    region_name=self.region,
                    aws_access_key_id=Config.AWS_ACCESS_KEY_ID,
                    aws_secret_access_key=Config.AWS_SECRET_ACCESS_KEY
                )
                self.s3_client = boto3.client(
                    service_name="s3",
                    region_name=self.region,
                    aws_access_key_id=Config.AWS_ACCESS_KEY_ID,
                    aws_secret_access_key=Config.AWS_SECRET_ACCESS_KEY
                )
            except Exception as e:
                print(f"[AWS Service Init Warning] {e}")

    def is_available(self) -> bool:
        """Verifies AWS credentials and internet connectivity."""
        if not Config.AWS_ACCESS_KEY_ID or not Config.AWS_SECRET_ACCESS_KEY:
            return False

        try:
            with socket.create_connection(("8.8.8.8", 53), timeout=1.0):
                return True
        except OSError:
            return False

    def generate(self, prompt: str, system_prompt: str = "", history: List[Dict[str, str]] = None) -> Optional[str]:
        """
        Invokes any foundation model via the AWS Bedrock Converse API.
        Works across Amazon Nova, Meta Llama, Claude, and Mistral automatically.
        """
        if not self.bedrock_client:
            return None

        try:
            # Build messages format for Converse API
            formatted_messages = []
            if history:
                for h in history:
                    role = "user" if h["role"] == "user" else "assistant"
                    formatted_messages.append({
                        "role": role,
                        "content": [{"text": h["content"]}]
                    })
            formatted_messages.append({
                "role": "user",
                "content": [{"text": prompt}]
            })

            kwargs = {
                "modelId": self.model_id,
                "messages": formatted_messages,
                "inferenceConfig": {
                    "maxTokens": 512,
                    "temperature": 0.5
                }
            }

            if system_prompt:
                kwargs["system"] = [{"text": system_prompt}]

            # Universal Bedrock Converse Call
            response = self.bedrock_client.converse(**kwargs)
            output_content = response.get("output", {}).get("message", {}).get("content", [])
            if output_content and "text" in output_content[0]:
                return output_content[0]["text"].strip()

        except Exception as e:
            print(f"[AWS Bedrock Converse API Error] {e}")
            return None

    def backup_to_s3(self, local_file_path: str, s3_key: str = None) -> bool:
        """Uploads encrypted backup to Amazon S3."""
        if not self.s3_client or not Config.AWS_S3_BUCKET:
            return False

        try:
            from pathlib import Path
            path = Path(local_file_path)
            if not path.exists():
                return False

            key = s3_key or f"kally_backups/{path.name}"
            self.s3_client.upload_file(
                str(path),
                Config.AWS_S3_BUCKET,
                key,
                ExtraArgs={"ServerSideEncryption": "AES256"}
            )
            return True
        except Exception as e:
            print(f"[AWS S3 Backup Error] {e}")
            return False
