"""
Document Agent for Kally.
Specialist agent responsible for document analysis, summarization, RAG queries,
and document generation (Word, Excel, PDF) strictly saved on Drive D:.
"""

from pathlib import Path
from typing import Dict, Any, List, Optional
import docx
import openpyxl
from services.database.document_rag import DocumentRAGEngine
from kally.config import DATA_DIR
from security.audit import AuditLogger
from core.event_bus import bus

DOCS_DIR = DATA_DIR / "documents"
DOCS_DIR.mkdir(parents=True, exist_ok=True)
audit = AuditLogger()


class DocumentAgent:
    def __init__(self):
        self.rag = DocumentRAGEngine()

    def execute_directive(self, action: str, parameters: Dict[str, Any] = None) -> Dict[str, Any]:
        params = parameters or {}
        action_clean = action.upper().strip()

        # 1. Index Document
        if action_clean in ("INDEX_DOCUMENT", "INDEX_DOC", "INGEST_DOC"):
            path = params.get("file_path", "")
            res = self.rag.index_document(path)
            audit.log("DOC_ACTION", "DocumentAgent", "INDEX_DOC", path, res.get("status", "SUCCESS"))
            return res

        # 2. Query / RAG on Documents
        if action_clean in ("QUERY_DOCS", "ASK_DOC", "SEARCH_DOCS"):
            question = params.get("question", "")
            matches = self.rag.query(question, limit=params.get("limit", 3))
            audit.log("DOC_ACTION", "DocumentAgent", "QUERY_DOCS", question, "SUCCESS")
            return {"status": "success", "question": question, "sources": matches}

        # 3. Create Word Document (.docx)
        if action_clean in ("CREATE_DOCX", "CREATE_WORD"):
            title = params.get("title", "Document")
            content = params.get("content", "")
            filename = params.get("filename", f"{title.replace(' ', '_').lower()}.docx")
            out_path = DOCS_DIR / filename

            doc = docx.Document()
            doc.add_heading(title, level=0)
            doc.add_paragraph(content)
            doc.save(str(out_path))

            audit.log("DOC_ACTION", "DocumentAgent", "CREATE_DOCX", str(out_path), "SUCCESS")
            return {"status": "success", "file_path": str(out_path), "filename": out_path.name}

        # 4. Create Excel Workbook (.xlsx)
        if action_clean in ("CREATE_XLSX", "CREATE_EXCEL"):
            title = params.get("title", "Sheet")
            headers = params.get("headers", ["ID", "Item", "Value"])
            rows = params.get("rows", [])
            filename = params.get("filename", f"{title.replace(' ', '_').lower()}.xlsx")
            out_path = DOCS_DIR / filename

            wb = openpyxl.Workbook()
            ws = wb.active
            ws.title = title
            ws.append(headers)
            for row in rows:
                ws.append(row)
            wb.save(str(out_path))

            audit.log("DOC_ACTION", "DocumentAgent", "CREATE_XLSX", str(out_path), "SUCCESS")
            return {"status": "success", "file_path": str(out_path), "filename": out_path.name}

        return {"status": "error", "reason": f"Unknown document directive: '{action}'"}
