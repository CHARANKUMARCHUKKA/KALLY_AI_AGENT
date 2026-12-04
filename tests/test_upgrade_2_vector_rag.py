"""
Test suite for Upgrade 2: Hybrid Semantic + Keyword Vector Search for Document RAG.
Verifies:
1. 384-dim float32 embedding generation and cosine similarity.
2. Vector blob persistence in SQLite on Drive D:.
3. Semantic retrieval WITHOUT exact keyword overlap (e.g., 'graphics card' matching 'NVIDIA RTX 3050').
4. Hybrid ranking combining semantic cosine similarity and keyword hits.
"""

import sqlite3
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR))

from kally.config import Config
from services.database.embeddings import LocalEmbeddingProvider
from services.database.document_rag import DocumentRAGEngine


def test_embedding_provider():
    print("[*] Testing LocalEmbeddingProvider (384-dim vectors)...")
    emb = LocalEmbeddingProvider()

    v_gpu = emb.embed("NVIDIA RTX 3050 6GB VRAM", use_ollama=False)
    v_gfx = emb.embed("What graphics card does the workstation use?", use_ollama=False)
    v_food = emb.embed("How to bake chocolate chip cookies", use_ollama=False)

    assert v_gpu.shape == (384,)
    sim_related = LocalEmbeddingProvider.cosine_similarity(v_gpu, v_gfx)
    sim_unrelated = LocalEmbeddingProvider.cosine_similarity(v_gpu, v_food)

    assert sim_related > sim_unrelated, f"Expected related ({sim_related}) > unrelated ({sim_unrelated})"
    print(f"  [+] Semantic similarity (GPU <-> graphics card): {sim_related:.4f}")
    print(f"  [+] Unrelated similarity (GPU <-> cookies):      {sim_unrelated:.4f}")
    print("  [✓] Embedding provider tests PASSED.\n")


def test_hybrid_vector_rag():
    print("[*] Testing Hybrid Vector + Keyword DocumentRAG on Drive D...")
    test_db = Config.DATA_DIR / "test_vector_rag.db"
    if test_db.exists():
        test_db.unlink()

    rag = DocumentRAGEngine(db_path=test_db)

    # Create a test markdown/text file with NO word "graphics" or "card"
    sample_doc = Config.DATA_DIR / "documents" / "upgrade2_test_spec.txt"
    sample_doc.parent.mkdir(parents=True, exist_ok=True)
    sample_doc.write_text(
        "Hardware Specification: The workstation uses an NVIDIA RTX 3050 with 6GB VRAM "
        "and keeps all models strictly on Drive D.",
        encoding="utf-8"
    )

    idx_res = rag.index_document(str(sample_doc))
    assert idx_res["status"] == "success"
    assert idx_res["chunks_indexed"] == 1

    # Verify vector blob is stored in SQLite
    conn = sqlite3.connect(str(test_db))
    try:
        row = conn.execute("SELECT embedding FROM document_chunks LIMIT 1").fetchone()
        assert row is not None and row[0] is not None
        assert len(row[0]) == 384 * 4  # 384 float32 values = 1536 bytes
    finally:
        conn.close()
    print("  [+] Verified 1536-byte float32 vector BLOB stored in SQLite on Drive D.")

    # Query with zero exact keyword overlap: "graphics card" -> must match "NVIDIA RTX 3050"!
    results = rag.query("Which graphics card is installed?", limit=2)
    assert len(results) > 0, "Semantic search failed to retrieve the RTX 3050 document!"
    top = results[0]
    assert "RTX 3050" in top["excerpt"]
    assert top["keyword_hits"] == 0
    assert top["semantic_score"] > 0.2
    print(f"  [+] Semantic match succeeded with 0 exact keyword hits! Score={top['relevance_score']}, Semantic={top['semantic_score']}")
    print("  [✓] Hybrid Vector RAG tests PASSED.\n")

    # Cleanup test artifacts
    if test_db.exists():
        test_db.unlink()
    if sample_doc.exists():
        sample_doc.unlink()


if __name__ == "__main__":
    print("=====================================================================")
    print("   UPGRADE 2: SEMANTIC VECTOR EMBEDDINGS & HYBRID RAG VERIFICATION   ")
    print("=====================================================================\n")
    test_embedding_provider()
    test_hybrid_vector_rag()
    print("=====================================================================")
    print("   ALL UPGRADE 2 TESTS COMPLETED (PASS)                              ")
    print("=====================================================================")
