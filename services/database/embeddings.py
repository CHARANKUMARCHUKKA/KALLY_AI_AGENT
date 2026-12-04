"""
Local Vector Embedding Provider for Kally Document RAG.
Supports:
1. Neural embeddings via local Ollama (/api/embeddings) when active.
2. Zero-network deterministic 384-dim Semantic + Subword Hash Vectorizer via NumPy.
All computation and storage strictly remain on Drive D:.
"""

import hashlib
import re
from typing import List, Dict
import httpx
import numpy as np
from kally.config import Config


class LocalEmbeddingProvider:
    VECTOR_DIM = 384

    # Semantic concept clusters so queries match conceptually related document terms
    CONCEPT_CLUSTERS: List[List[str]] = [
        ["gpu", "graphics", "card", "nvidia", "rtx", "vram", "cuda", "video", "3050"],
        ["cpu", "processor", "compute", "core", "intel", "i5", "thread"],
        ["ram", "memory", "gb", "utilization", "swap"],
        ["disk", "drive", "storage", "space", "capacity", "ntfs", "ssd", "hdd", "partition"],
        ["security", "approval", "gate", "permission", "confirm", "audit", "policy", "lock"],
        ["voice", "speech", "tts", "stt", "audio", "microphone", "wake", "telugu", "tanglish"],
        ["schedule", "cron", "timer", "reminder", "briefing", "proactive", "automation"],
        ["agent", "autonomous", "react", "supervisor", "orchestrator", "reasoning", "tool"],
        ["cloud", "aws", "bedrock", "s3", "mumbai", "remote", "internet"],
        ["local", "offline", "private", "quarantine", "sandbox"],
        ["document", "pdf", "word", "docx", "excel", "xlsx", "rag", "search", "citation"],
    ]

    def __init__(self, ollama_url: str = None, embed_model: str = "nomic-embed-text"):
        self.ollama_url = (ollama_url or Config.OLLAMA_BASE_URL).rstrip("/")
        self.embed_model = embed_model
        self._term_to_cluster: Dict[str, int] = {}
        for idx, cluster in enumerate(self.CONCEPT_CLUSTERS):
            for term in cluster:
                self._term_to_cluster[term] = idx

    def _try_ollama_embed(self, text: str) -> np.ndarray | None:
        """Queries local Ollama embedding API if available."""
        try:
            with httpx.Client(timeout=2.0) as client:
                res = client.post(
                    f"{self.ollama_url}/api/embeddings",
                    json={"model": self.embed_model, "prompt": text}
                )
                if res.status_code == 200:
                    vec = res.json().get("embedding")
                    if vec:
                        arr = np.asarray(vec, dtype=np.float32)
                        norm = np.linalg.norm(arr)
                        return arr / norm if norm > 0 else arr
        except Exception:
            pass
        return None

    def _hash_feature(self, feature: str, weight: float, vec: np.ndarray):
        """Signed feature hashing into the dense 384-dim vector."""
        digest = hashlib.blake2b(feature.encode("utf-8"), digest_size=8).digest()
        h = int.from_bytes(digest, "little")
        idx = h % self.VECTOR_DIM
        sign = 1.0 if ((h >> 16) & 1) == 0 else -1.0
        vec[idx] += sign * weight

    def embed(self, text: str, use_ollama: bool = True) -> np.ndarray:
        """Generates a unit-normalized float32 embedding vector for text."""
        if use_ollama:
            ollama_vec = self._try_ollama_embed(text)
            if ollama_vec is not None:
                return ollama_vec

        vec = np.zeros(self.VECTOR_DIM, dtype=np.float32)
        tokens = re.findall(r"[a-z0-9]+", text.lower())
        if not tokens:
            return vec

        # 1. Word + semantic concept cluster features
        for tok in tokens:
            self._hash_feature(f"w:{tok}", 1.5, vec)
            if tok in self._term_to_cluster:
                cluster_id = self._term_to_cluster[tok]
                self._hash_feature(f"concept:{cluster_id}", 2.2, vec)

            # 2. Subword 3-gram & 4-gram features for morphological similarity
            padded = f"<{tok}>"
            for n in (3, 4):
                if len(padded) >= n:
                    for i in range(len(padded) - n + 1):
                        self._hash_feature(f"ng:{padded[i:i+n]}", 0.5, vec)

        norm = np.linalg.norm(vec)
        if norm > 0:
            vec /= norm
        return vec

    @staticmethod
    def cosine_similarity(a: np.ndarray, b: np.ndarray) -> float:
        """Computes cosine similarity between two vectors."""
        if a.shape != b.shape:
            return 0.0
        denom = float(np.linalg.norm(a) * np.linalg.norm(b))
        if denom == 0.0:
            return 0.0
        return float(np.dot(a, b) / denom)

    @staticmethod
    def to_bytes(vec: np.ndarray) -> bytes:
        return vec.astype(np.float32).tobytes()

    @staticmethod
    def from_bytes(blob: bytes) -> np.ndarray:
        return np.frombuffer(blob, dtype=np.float32)
