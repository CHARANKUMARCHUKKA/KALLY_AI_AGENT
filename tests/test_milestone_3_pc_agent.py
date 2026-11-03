"""
Verification tests for Milestone 3: Windows System Automation & PC Agent.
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

from agents.pc_agent.agent import PCAgent
from integrations.windows.system_controller import WindowsSystemController
from core.orchestrator import KallyOrchestrator


def test_hardware_telemetry_and_nvml():
    print("[TEST M3] Deep Hardware Telemetry & NVML...")
    controller = WindowsSystemController()
    telemetry = controller.get_hardware_telemetry()

    assert telemetry["cpu_percent"] >= 0
    assert telemetry["ram_percent"] > 0
    assert telemetry["primary_disk_d_free_gb"] > 0
    print(f" -> CPU: {telemetry['cpu_percent']}%, RAM: {telemetry['ram_percent']}%, Drive D Free: {telemetry['primary_disk_d_free_gb']} GB")

    gpu = telemetry.get("gpu")
    assert gpu is not None
    print(f" -> GPU Detected: {gpu['name']}")
    print(f" -> GPU Temp: {gpu['temperature_c']}°C, VRAM: {gpu['vram_used_mb']} MB / {gpu['vram_total_mb']} MB")
    assert gpu["vram_total_mb"] > 4000  # RTX 3050 6GB


def test_pc_agent_operations():
    print("\n[TEST M3] PC Agent Automation & Security Intercepts...")
    agent = PCAgent()

    # 1. Process listing
    res_apps = agent.execute_directive("LIST_APPS")
    assert res_apps["status"] == "success"
    assert len(res_apps["processes"]) > 0
    print(f" -> Active processes identified: {len(res_apps['processes'])} processes listed.")

    # 2. File search on Drive D:
    res_search = agent.execute_directive("SEARCH_FILES", {"query": "KALLY", "root_dir": "D:\\CHERRY"})
    assert res_search["status"] == "success"
    assert len(res_search["matches"]) > 0
    print(f" -> File search on Drive D completed: {len(res_search['matches'])} matches found.")

    # 3. Guarded close app without confirmation (should block)
    res_close_blocked = agent.execute_directive("CLOSE_APP", {"app_name": "calc"}, user_confirmed=False)
    assert res_close_blocked["status"] == "blocked"
    print(" -> Dangerous action 'CLOSE_APP' intercepted pending user confirmation.")

    # 4. Screenshot on Drive D:
    res_shot = agent.execute_directive("TAKE_SCREENSHOT")
    assert res_shot["status"] == "success"
    assert "Drive D:" in res_shot["result"]
    print(f" -> {res_shot['result']}")


def test_orchestrator_pc_integration():
    print("\n[TEST M3] Orchestrator PC Intent Routing...")
    orch = KallyOrchestrator()

    # Telemetry query
    res_tel = orch.process("gpu status and telemetry")
    assert "CPU" in res_tel["response"]
    assert "Drive D" in res_tel["response"]
    print(f" -> Telemetry response verified:\n    {res_tel['response']}")

    # Process list query
    res_proc = orch.process("list running apps")
    assert "active primary processes" in res_proc["response"]
    print(f" -> Running apps response verified.")


if __name__ == "__main__":
    test_hardware_telemetry_and_nvml()
    test_pc_agent_operations()
    test_orchestrator_pc_integration()
    print("\n[+] Milestone 3 Windows PC Automation test suite PASSED successfully!")
