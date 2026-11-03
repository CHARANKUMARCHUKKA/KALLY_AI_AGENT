"""
AWS Bedrock and Cloud Services for Kally.
Region: AWS Mumbai (ap-south-1).
Provides high-performance cloud inference via AWS Bedrock (Claude / Llama 3)
and automated encrypted backup to Amazon S3.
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
        """Invokes model on AWS Bedrock (Claude / Titan / Llama)."""
        if not self.bedrock_client:
            return None

        try:
            # Handle Claude on Bedrock
            if "anthropic.claude" in self.model_id:
                messages = []
                if history:
                    for h in history:
                        messages.append({"role": h["role"], "content": h["content"]})
                messages.append({"role": "user", "content": prompt})

                body = json.dumps({
                    "anthropic_version": "bedrock-2023-05-31",
                    "max_tokens": 512,
                    "system": system_prompt,
                    "messages": messages,
                    "temperature": 0.5
                })

                response = self.bedrock_client.invoke_model(
                    modelId=self.model_id,
                    contentType="application/json",
                    accept="application/json",
                    body=body
                )
                response_body = json.loads(response.get("body").read())
                return response_body["content"][0]["text"].strip()

            # Handle Meta Llama 3 on Bedrock
            elif "meta.llama3" in self.model_id:
                formatted_prompt = f"<|begin_of_text|><|start_header_id|>system<|end_header_id|>\n\n{system_prompt}<|eot_id|><|start_header_id|>user<|end_header_id|>\n\n{prompt}<|eot_id|><|start_header_id|>assistant<|end_header_id|>\n\n"
                body = json.dumps({
                    "prompt": formatted_prompt,
                    "max_gen_len": 512,
                    "temperature": 0.5
                })
                response = self.bedrock_client.invoke_model(
                    modelId=self.model_id,
                    contentType="application/json",
                    accept="application/json",
                    body=body
                )
                response_body = json.loads(response.get("body").read())
                return response_body["generation"].strip()

        except Exception as e:
            print(f"[AWS Bedrock Error] {e}")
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
