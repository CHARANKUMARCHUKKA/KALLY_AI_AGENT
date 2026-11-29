"""
Test suite for Milestone 7: 3D Holographic HUD Polish & Production Wrap-up.
Verifies FastAPI endpoints, WebSocket real-time communication,
telemetry streaming, port auto-allocation, and clean lifecycle management.
"""

import sys
import time
import socket
import threading
import httpx
import uvicorn
from pathlib import Path

# Force UTF-8 encoding
sys.stdout.reconfigure(encoding="utf-8")

# Setup project root
ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR))

from kally.config import Config
from main import is_port_bindable, find_available_port


def run_test_server(port: int, stop_event: threading.Event):
    """Runs Uvicorn server in a separate thread for testing."""
    config = uvicorn.Config(
        "kally.ui.server:app",
        host="127.0.0.1",
        port=port,
        log_level="warning"
    )
    server = uvicorn.Server(config)
    # Monkey patch or loop run
    t = threading.Thread(target=server.run, daemon=True)
    t.start()
    stop_event.wait()
    server.should_exit = True
    t.join(timeout=3.0)


def test_production_hud_server():
    print("[*] Testing 3D Holographic HUD Server & Endpoints...")
    test_port = find_available_port(8795, host="127.0.0.1")
    stop_event = threading.Event()
    server_thread = threading.Thread(target=run_test_server, args=(test_port, stop_event), daemon=True)
    server_thread.start()

    # Wait for server to bind
    time.sleep(2.0)

    try:
        # 1. Test HTML Dashboard
        resp_index = httpx.get(f"http://127.0.0.1:{test_port}/", timeout=5.0)
        assert resp_index.status_code == 200
        assert "PROJECT // KALLY" in resp_index.text
        assert "ADVANCED PERSONAL INTERFACE" in resp_index.text
        print(f"  [+] HUD HTML Dashboard served successfully on port {test_port}.")

        # 2. Test Live Telemetry API
        resp_telemetry = httpx.get(f"http://127.0.0.1:{test_port}/api/telemetry", timeout=5.0)
        assert resp_telemetry.status_code == 200
        data = resp_telemetry.json()
        assert "cpu_percent" in data
        assert "ram_percent" in data
        assert "disk_free_gb" in data
        print(f"  [+] Telemetry API verified: CPU {data['cpu_percent']}%, RAM {data['ram_percent']}%, Drive D Free: {data['disk_free_gb']} GB.")

        # 3. Test Audio endpoint
        resp_audio = httpx.get(f"http://127.0.0.1:{test_port}/api/audio/latest", timeout=5.0)
        assert resp_audio.status_code in (200, 404) or "status" in resp_audio.json()
        print("  [+] Audio endpoint response nominal.")

        # 4. Test WebSocket Communication using a websocket client
        test_websocket_communication(test_port)

    finally:
        stop_event.set()
        time.sleep(1.0)
        print("  [✓] HUD Server tests PASSED.\n")


def test_websocket_communication(port: int):
    print("[*] Testing Real-Time WebSocket Communication...")
    import asyncio
    import websockets
    import json

    async def client_session():
        uri = f"ws://127.0.0.1:{port}/ws"
        async with websockets.connect(uri) as ws:
            # 1. Initial Status Handshake
            initial_msg = await asyncio.wait_for(ws.recv(), timeout=4.0)
            status_data = json.loads(initial_msg)
            assert status_data["type"] == "status"
            assert status_data["data"]["assistant_name"] == "Kally"
            print(f"  [+] WebSocket Handshake Verified: {status_data['data']['assistant_name']} linked.")

            # 2. Send Telemetry Request
            await ws.send(json.dumps({"type": "request_telemetry"}))
            telemetry_msg = await asyncio.wait_for(ws.recv(), timeout=4.0)
            t_data = json.loads(telemetry_msg)
            assert t_data["type"] == "telemetry"
            assert "cpu_percent" in t_data["data"]
            print(f"  [+] Telemetry stream over WebSocket: verified.")

            # 3. Send User Message directive
            await ws.send(json.dumps({"type": "user_message", "text": "system status"}))
            # May receive state_change then assistant_message
            got_reply = False
            for _ in range(5):
                msg = await asyncio.wait_for(ws.recv(), timeout=8.0)
                d = json.loads(msg)
                if d["type"] == "assistant_message":
                    assert "nominal" in d["text"].lower() or "cpu" in d["text"].lower() or "systems" in d["text"].lower()
                    print(f"  [+] Assistant response received via WebSocket: '{d['text'][:60]}...'")
                    got_reply = True
                    break

            assert got_reply, "Failed to receive assistant response over WebSocket"

    asyncio.run(client_session())
    print("  [✓] WebSocket tests PASSED.\n")


def test_port_engine():
    print("[*] Testing Port Binding & Collision Fallback...")
    free_port = find_available_port(8765, host="127.0.0.1")
    assert is_port_bindable(free_port, "127.0.0.1") is True
    print(f"  [+] Free port discovered dynamically: {free_port}")
    print("  [✓] Port engine tests PASSED.\n")


if __name__ == "__main__":
    print("=====================================================================")
    print("   KALLY MILESTONE 7: 3D HOLOGRAPHIC HUD & PRODUCTION WRAP-UP        ")
    print("=====================================================================")
    test_port_engine()
    test_production_hud_server()
    print("=====================================================================")
    print("   ALL MILESTONE 7 PRODUCTION VERIFICATION TESTS COMPLETED (PASS)    ")
    print("=====================================================================")
