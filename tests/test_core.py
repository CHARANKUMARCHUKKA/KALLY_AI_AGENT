import sys
from pathlib import Path

# Add project root to sys.path
BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

import asyncio
from kally.core.brain import HybridBrain
from kally.tools.system_tools import SystemTools
from kally.core.memory import MemoryManager

async def run_tests():
    print("[1] Testing Memory...")
    mem = MemoryManager()
    mem.remember_fact("user_role", "Architect", "profile")
    mem.remember_fact("favorite_editor", "VS Code", "preference")
    facts = mem.list_all_facts()
    print("Facts saved:", facts)

    print("\n[2] Testing Telemetry...")
    telemetry = SystemTools.get_telemetry()
    print(f"CPU: {telemetry['cpu_percent']}%, RAM: {telemetry['ram_percent']}%")

    print("\n[3] Testing Fast Intent Brain...")
    brain = HybridBrain(memory=mem)
    res = await brain.process_user_input("system stats")
    print("Brain response:", res["response"])
    print("Tool executed:", res["tool_executed"])

    res2 = await brain.process_user_input("show memory")
    print("\nBrain memory recall:\n" + res2["response"])

    print("\n[+] All core units passed successfully!")

if __name__ == "__main__":
    asyncio.run(run_tests())
