"""
Document Parser & RAG Engine for Kally.
Handles PDF (PyMuPDF), Word (python-docx), and Excel (openpyxl) ingestion,
chunking, indexing, and retrieval with source citations.
All databases and indices strictly stored on Drive D:.
"""

import sqlite3
import re
from contextlib import contextmanager
from pathlib import Path
from typing import List, Dict, Any, Optional
from kally.config import Config, DATA_DIR
from services.database.embeddings import LocalEmbeddingProvider


class DocumentRAGEngine:
    def __init__(self, db_path: Path = None):
        self.db_path = str(db_path or (DATA_DIR / "kally_memory.db"))
        self.embedder = LocalEmbeddingProvider()
        self._init_db()

    @contextmanager
    def _get_connection(self):
        conn = sqlite3.connect(self.db_path)
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()

    def _init_db(self):
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS documents (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    file_name TEXT,
                    file_path TEXT UNIQUE,
                    file_type TEXT,
                    total_pages INTEGER DEFAULT 1,
                    indexed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS document_chunks (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    doc_id INTEGER,
                    chunk_index INTEGER,
                    location TEXT,
                    content TEXT,
                    embedding BLOB,
                    FOREIGN KEY(doc_id) REFERENCES documents(id) ON DELETE CASCADE
                )
            """)
            # Migrate older databases lacking the embedding column
            cursor.execute("PRAGMA table_info(document_chunks)")
            cols = {row[1] for row in cursor.fetchall()}
            if "embedding" not in cols:
                cursor.execute("ALTER TABLE document_chunks ADD COLUMN embedding BLOB")
            conn.commit()

    # --- Document Parsers ---
    @staticmethod
    def parse_pdf(file_path: Path) -> List[Dict[str, Any]]:
        """Extracts text page by page from PDF using PyMuPDF."""
        import fitz
        doc = fitz.open(str(file_path))
        pages_content = []
        for page_num in range(len(doc)):
            page = doc.load_page(page_num)
            text = page.get_text("text").strip()
            if text:
                pages_content.append({"location": f"Page {page_num + 1}", "content": text})
        doc.close()
        return pages_content

    @staticmethod
    def parse_docx(file_path: Path) -> List[Dict[str, Any]]:
        """Extracts paragraphs and tables from DOCX using python-docx."""
        import docx
        doc = docx.Document(str(file_path))
        sections = []
        current_text = []

        for p in doc.paragraphs:
            txt = p.text.strip()
            if txt:
                current_text.append(txt)
                if len(current_text) >= 12:
                    sections.append({"location": f"Section {len(sections) + 1}", "content": "\n".join(current_text)})
                    current_text = []

        if current_text:
            sections.append({"location": f"Section {len(sections) + 1}", "content": "\n".join(current_text)})

        # Parse tables
        for t_idx, table in enumerate(doc.tables):
            table_rows = []
            for row in table.rows:
                row_cells = [cell.text.strip() for cell in row.cells]
                table_rows.append(" | ".join(row_cells))
            if table_rows:
                sections.append({"location": f"Table {t_idx + 1}", "content": "\n".join(table_rows)})

        return sections

    @staticmethod
    def parse_xlsx(file_path: Path) -> List[Dict[str, Any]]:
        """Extracts rows and sheets from XLSX using openpyxl."""
        import openpyxl
        wb = openpyxl.load_workbook(str(file_path), data_only=True)
        sheet_data = []

        for sheet_name in wb.sheetnames:
            ws = wb[sheet_name]
            rows_text = []
            for row in ws.iter_rows(values_only=True):
                non_empty = [str(val).strip() for val in row if val is not None and str(val).strip()]
                if non_empty:
                    rows_text.append(" | ".join(non_empty))

            if rows_text:
                sheet_data.append({
                    "location": f"Sheet '{sheet_name}'",
                    "content": "\n".join(rows_text[:150])  # Cap preview
                })
        wb.close()
        return sheet_data

    # --- Ingestion & Chunking ---
    def index_document(self, file_path_str: str) -> Dict[str, Any]:
        """Parses, chunks, and indexes a file into SQLite on Drive D:."""
        path = Path(file_path_str).resolve()
        if not path.exists():
            return {"status": "error", "message": f"File does not exist: {path}"}

        ext = path.suffix.lower()
        if ext == ".pdf":
            parsed_sections = self.parse_pdf(path)
        elif ext in (".docx", ".doc"):
            parsed_sections = self.parse_docx(path)
        elif ext in (".xlsx", ".xls"):
            parsed_sections = self.parse_xlsx(path)
        elif ext in (".txt", ".md", ".csv"):
            text = path.read_text(encoding="utf-8", errors="ignore")
            parsed_sections = [{"location": "Document Body", "content": text}]
        else:
            return {"status": "error", "message": f"Unsupported format: {ext}"}

        if not parsed_sections:
            return {"status": "error", "message": "Document contains no readable text."}

        with self._get_connection() as conn:
            cursor = conn.cursor()
            # Insert or replace document record
            cursor.execute("""
                INSERT INTO documents (file_name, file_path, file_type, total_pages)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(file_path) DO UPDATE SET
                    indexed_at = CURRENT_TIMESTAMP
            """, (path.name, str(path), ext, len(parsed_sections)))
            cursor.execute("SELECT id FROM documents WHERE file_path = ?", (str(path),))
            doc_id = cursor.fetchone()[0]

            # Delete old chunks if re-indexing
            cursor.execute("DELETE FROM document_chunks WHERE doc_id = ?", (doc_id,))

            chunk_count = 0
            for sec_idx, sec in enumerate(parsed_sections):
                vec = self.embedder.embed(sec["content"])
                vec_blob = LocalEmbeddingProvider.to_bytes(vec)
                cursor.execute("""
                    INSERT INTO document_chunks (doc_id, chunk_index, location, content, embedding)
                    VALUES (?, ?, ?, ?, ?)
                """, (doc_id, sec_idx, sec["location"], sec["content"], vec_blob))
                chunk_count += 1
            conn.commit()

        return {
            "status": "success",
            "file_name": path.name,
            "chunks_indexed": chunk_count,
            "format": ext
        }

    # --- Retrieval & RAG (Hybrid Vector + Keyword Search) ---
    def query(self, question: str, limit: int = 3) -> List[Dict[str, Any]]:
        """Retrieves most relevant document chunks using hybrid semantic + keyword ranking."""
        stopwords = {"what", "does", "the", "and", "is", "for", "with", "this", "that", "from", "are", "how", "who"}
        words = [w.lower() for w in re.findall(r"\w+", question)]
        keywords = [w for w in words if len(w) >= 2 and w not in stopwords]
        if not keywords:
            keywords = words

        query_vec = self.embedder.embed(question)

        results = []
        with self._get_connection() as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            cursor.execute("""
                SELECT c.id, c.location, c.content, c.embedding, d.file_name, d.file_path
                FROM document_chunks c
                JOIN documents d ON c.doc_id = d.id
            """)
            all_chunks = cursor.fetchall()

            scored = []
            for row in all_chunks:
                content_lower = row["content"].lower()
                kw_hits = sum(content_lower.count(k) for k in keywords)
                kw_norm = min(1.0, kw_hits / 3.0)

                if row["embedding"]:
                    chunk_vec = LocalEmbeddingProvider.from_bytes(row["embedding"])
                    if chunk_vec.shape != query_vec.shape:
                        chunk_vec = self.embedder.embed(row["content"])
                else:
                    chunk_vec = self.embedder.embed(row["content"])

                sem_score = max(0.0, LocalEmbeddingProvider.cosine_similarity(query_vec, chunk_vec))
                hybrid_score = round((0.70 * sem_score) + (0.30 * kw_norm), 4)

                if hybrid_score >= 0.10 or kw_hits > 0:
                    scored.append((hybrid_score, sem_score, kw_hits, row))

            scored.sort(key=lambda x: x[0], reverse=True)
            for hybrid_score, sem_score, kw_hits, row in scored[:limit]:
                results.append({
                    "file_name": row["file_name"],
                    "location": row["location"],
                    "excerpt": row["content"][:400] + "...",
                    "relevance_score": hybrid_score,
                    "semantic_score": round(sem_score, 4),
                    "keyword_hits": kw_hits
                })

        return results
