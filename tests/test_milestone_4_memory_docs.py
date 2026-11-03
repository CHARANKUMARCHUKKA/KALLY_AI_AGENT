"""
Verification tests for Milestone 4: Persistent Memory & Document Intelligence (RAG).
"""

import sys
from pathlib import Path

# Add project root to path
BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

# Ensure UTF-8 output on Windows terminal
if sys.stdout.encoding and sys.stdout.encoding.lower() != 'utf-8':
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except Exception:
        pass

from agents.document_agent.agent import DocumentAgent
from agents.memory_agent.agent import MemoryAgent
from core.orchestrator import KallyOrchestrator


def test_document_creation_and_rag():
    print("[TEST M4] Document Generation & RAG Ingestion...")
    doc_agent = DocumentAgent()

    # 1. Create a sample Word document on Drive D:
    res_docx = doc_agent.execute_directive("CREATE_DOCX", {
        "title": "Kally Architecture Specifications",
        "content": "Kally is an autonomous personal AI operating system running on Windows 11 with an NVIDIA RTX 3050 GPU and Drive D storage.",
        "filename": "kally_specs_test.docx"
    })
    assert res_docx["status"] == "success"
    docx_path = Path(res_docx["file_path"])
    assert docx_path.exists()
    print(f" -> Word Document created on Drive D: {docx_path.name}")

    # 2. Create a sample Excel workbook on Drive D:
    res_xlsx = doc_agent.execute_directive("CREATE_XLSX", {
        "title": "Hardware Inventory",
        "headers": ["Component", "Specification", "Storage"],
        "rows": [
            ["GPU", "NVIDIA RTX 3050 6GB", "Local"],
            ["Drive D", "High Capacity NTFS", "169 GB Free"],
            ["Drive C", "OS System", "20 GB Free"]
        ],
        "filename": "hardware_inventory_test.xlsx"
    })
    assert res_xlsx["status"] == "success"
    xlsx_path = Path(res_xlsx["file_path"])
    assert xlsx_path.exists()
    print(f" -> Excel Workbook created on Drive D: {xlsx_path.name}")

    # 3. Ingest and index the Word document into SQLite RAG
    res_index = doc_agent.execute_directive("INDEX_DOCUMENT", {"file_path": str(docx_path)})
    assert res_index["status"] == "success"
    assert res_index["chunks_indexed"] > 0
    print(f" -> Document ingested into RAG engine: {res_index['chunks_indexed']} sections indexed.")

    # 4. Ingest and index the Excel workbook into SQLite RAG
    res_index_xl = doc_agent.execute_directive("INDEX_DOCUMENT", {"file_path": str(xlsx_path)})
    assert res_index_xl["status"] == "success"
    print(f" -> Excel ingested into RAG engine: {res_index_xl['chunks_indexed']} sheets indexed.")

    # 5. Query the documents with citation
    res_query = doc_agent.execute_directive("QUERY_DOCS", {"question": "What GPU does Kally use?"})
    assert res_query["status"] == "success"
    assert len(res_query["sources"]) > 0
    top_source = res_query["sources"][0]
    assert "RTX 3050" in top_source["excerpt"]
    print(f" -> RAG query succeeded! Source Citation: [{top_source['file_name']} - {top_source['location']}]")


def test_memory_agent():
    print("\n[TEST M4] Personal Memory Agent...")
    mem_agent = MemoryAgent()

    # 1. Remember personal facts
    res_rem = mem_agent.execute_directive("REMEMBER_FACT", {
        "key": "framework_preference",
        "value": "FastAPI with React and Tailwind",
        "category": "preference"
    })
    assert res_rem["status"] == "success"
    print(" -> Personal fact committed to SQLite memory.")

    # 2. Recall fact
    res_rec = mem_agent.execute_directive("RECALL_FACT", {"key": "framework_preference"})
    assert res_rec["status"] == "success"
    assert "FastAPI" in res_rec["value"]
    print(f" -> Fact recalled successfully: '{res_rec['value']}'")

    # 3. Export memory to Drive D:
    res_exp = mem_agent.execute_directive("EXPORT_MEMORY")
    assert res_exp["status"] == "success"
    exp_file = Path(res_exp["file_path"])
    assert exp_file.exists()
    print(f" -> Memory bank exported to Drive D: {exp_file.name}")


def test_orchestrator_rag_integration():
    print("\n[TEST M4] Orchestrator RAG & Memory Routing...")
    orch = KallyOrchestrator()

    # 1. Ask doc query
    res_q = orch.process("ask doc What GPU does Kally use?")
    assert "RTX 3050" in res_q["response"]
    print(f" -> Orchestrator Document RAG response verified.")

    # 2. Export memory query
    res_m = orch.process("export memory")
    assert "Drive D" in res_m["response"]
    print(f" -> Orchestrator memory export verified.")


if __name__ == "__main__":
    test_document_creation_and_rag()
    test_memory_agent()
    test_orchestrator_rag_integration()
    print("\n[+] Milestone 4 Persistent Memory & Document Intelligence test suite PASSED successfully!")
