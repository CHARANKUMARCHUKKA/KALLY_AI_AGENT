"""
Test suite for Upgrade 3: Interactive Security Confirmation Flow (Orchestrator + HUD).
Verifies:
1. Blocked high-risk directives store pending_confirmation and return requires_confirmation=True.
2. Conversational 'cancel' / 'confirm' resolves the pending action cleanly.
3. End-to-end WebSocket flow: blocked message -> requires_confirmation -> confirm_action -> execution.
4. HUD HTML includes the interactive approvalBanner controls.
"""

import asyncio
import json
import sys
import threading
import time
from pathlib import Path
import httpx
import uvicorn
import websockets

sys.stdout.reconfigure(encoding="utf-8")

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR))

from core.orchestrator import KallyOrchestrator
from main import find_available_port


def test_orchestrator_confirmation_state_machine():
    print("[*] Testing Orchestrator Pending Confirmation State Machine...")
    orch = KallyOrchestrator()
    try:
        # 1. Trigger a guarded critical action (CLOSE_APP on harmless dummy name)
        res1 = orch.process("close dummy_nonexistent_app_123")
        assert res1.get("blocked") is True
        assert res1.get("requires_confirmation") is True
        assert orch.pending_confirmation is not None
        print(f"  [+] Blocked pending confirmation: {res1['response'][:70]}...")

        # 2. Cancel via text
        res_cancel = orch.process("cancel")
        assert res_cancel.get("cancelled") is True
        assert orch.pending_confirmation is None
        print(f"  [+] Cancelled cleanly: {res_cancel['response']}")

        # 3. Trigger again, then approve via text 'confirm'
        res2 = orch.process("close dummy_nonexistent_app_123")
        assert res2.get("requires_confirmation") is True
        res_confirm = orch.process("confirm")
        assert res_confirm.get("blocked") is not True
        assert orch.pending_confirmation is None
        print(f"  [+] Confirmed & resumed execution: {res_confirm['response']}")
    finally:
        orch.shutdown()
    print("  [✓] Orchestrator confirmation state machine tests PASSED.\n")


def run_test_server(port: int, stop_event: threading.Event):
    config = uvicorn.Config("kally.ui.server:app", host="127.0.0.1", port=port, log_level="warning")
    server = uvicorn.Server(config)
    t = threading.Thread(target=server.run, daemon=True)
    t.start()
    stop_event.wait()
    server.should_exit = True
    t.join(timeout=3.0)


def test_websocket_and_hud_confirmation():
    print("[*] Testing End-to-End WebSocket & HUD Approval Controls...")
    port = find_available_port(8805, host="127.0.0.1")
    stop_event = threading.Event()
    server_thread = threading.Thread(target=run_test_server, args=(port, stop_event), daemon=True)
    server_thread.start()
    time.sleep(2.0)

    try:
        # 1. Verify HUD HTML contains approvalBanner controls
        html = httpx.get(f"http://127.0.0.1:{port}/", timeout=5.0).text
        assert 'id="approvalBanner"' in html
        assert 'id="confirmActionBtn"' in html
        assert 'id="cancelActionBtn"' in html
        print("  [+] HUD HTML contains interactive Security Intercept banner & buttons.")

        # 2. Test WebSocket confirm_action round-trip
        async def ws_flow():
            async with websockets.connect(f"ws://127.0.0.1:{port}/ws") as ws:
                await asyncio.wait_for(ws.recv(), timeout=4.0)  # initial status

                # Send guarded command
                await ws.send(json.dumps({"type": "user_message", "text": "close dummy_nonexistent_app_123"}))

                got_intercept = False
                for _ in range(6):
                    msg = json.loads(await asyncio.wait_for(ws.recv(), timeout=6.0))
                    if msg.get("type") == "assistant_message":
                        assert msg.get("requires_confirmation") is True
                        got_intercept = True
                        print("  [+] WebSocket broadcast requires_confirmation=True.")
                        break
                assert got_intercept

                # Click "CONFIRM & EXECUTE" button -> sends confirm_action
                await ws.send(json.dumps({"type": "confirm_action", "approved": True}))
                got_exec = False
                for _ in range(6):
                    msg = json.loads(await asyncio.wait_for(ws.recv(), timeout=6.0))
                    if msg.get("type") == "assistant_message":
                        assert msg.get("requires_confirmation") is False
                        assert "dummy_nonexistent_app_123" in msg.get("text", "") or "No active window" in msg.get("text", "")
                        got_exec = True
                        print(f"  [+] WebSocket confirm_action resumed & executed: {msg['text']}")
                        break
                assert got_exec

        asyncio.run(ws_flow())
    finally:
        stop_event.set()
        time.sleep(1.0)

    print("  [✓] WebSocket & HUD confirmation tests PASSED.\n")


if __name__ == "__main__":
    print("=====================================================================")
    print("   UPGRADE 3: INTERACTIVE SECURITY CONFIRMATION VERIFICATION         ")
    print("=====================================================================\n")
    test_orchestrator_confirmation_state_machine()
    test_websocket_and_hud_confirmation()
    print("=====================================================================")
    print("   ALL UPGRADE 3 TESTS COMPLETED (PASS)                              ")
    print("=====================================================================")
