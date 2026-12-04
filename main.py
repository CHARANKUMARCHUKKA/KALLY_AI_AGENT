"""
KALLY - Autonomous Personal AI Assistant (JARVIS-class).
Entry point and orchestration script.
"""

import sys
import argparse
import asyncio
import socket
import threading
import time
import httpx
import uvicorn

# Ensure UTF-8 output on Windows terminal
if sys.stdout.encoding and sys.stdout.encoding.lower() != 'utf-8':
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except Exception:
        pass
from kally.config import Config
from kally.voice.sfx import SoundEffects
from kally.voice.tts import TextToSpeech
from core.orchestrator import KallyOrchestrator
from kally.tools.system_tools import SystemTools
from kally.ui.app_window import launch_hud_window

BANNER = r"""
  ██╗  ██╗ █████╗ ██╗     ██╗  ██╗   ██╗
  ██║ ██╔╝██╔══██╗██║     ██║  ╚██╗ ██╔╝
  █████═╝ ███████║██║     ██║   ╚████╔╝ 
  ██╔═██╗ ██╔══██║██║     ██║    ╚██╔╝  
  ██║ ╚██╗██║  ██║███████╗███████╗██║   
  ╚═╝  ╚═╝╚═╝  ╚═╝╚══════╝╚══════╝╚═╝   
      >> PERSONAL OPERATING SYSTEM <<
"""


def is_port_bindable(port: int, host: str = "127.0.0.1") -> bool:
    """Checks whether a port can be cleanly bound on the host."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        try:
            s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            s.bind((host, port))
            return True
        except OSError:
            return False


def is_port_in_use(port: int, host: str = "127.0.0.1") -> bool:
    """Checks whether a port is currently occupied."""
    return not is_port_bindable(port, host)


def find_available_port(start_port: int, host: str = "127.0.0.1", max_attempts: int = 25) -> int:
    """Finds the next free, bindable port on the host."""
    for p in range(start_port, start_port + max_attempts):
        if is_port_bindable(p, host):
            return p
    return start_port


def is_kally_running(port: int, host: str = "127.0.0.1") -> bool:
    """Checks if a previously launched Kally server is responding."""
    try:
        resp = httpx.get(f"http://{host}:{port}/api/telemetry", timeout=1.0)
        return resp.status_code == 200
    except Exception:
        return False


def run_hud_server(port: int):
    """Runs Uvicorn server hosting the HUD and WebSocket backend."""
    config = uvicorn.Config(
        "kally.ui.server:app",
        host=Config.HUD_HOST,
        port=port,
        log_level="warning"
    )
    server = uvicorn.Server(config)
    server.run()


async def cli_session():
    """Runs a direct interactive terminal chat session with Kally."""
    orchestrator = KallyOrchestrator()
    print(BANNER)
    print(f"[{Config.ASSISTANT_NAME} Core Online] Operating in {Config.AI_MODE.upper()} mode.")
    print("Type 'exit' or 'quit' to terminate. Enter commands or natural language.\n")
    SoundEffects.startup()

    while True:
        try:
            user_input = input(f"{Config.USER_NAME} >> ").strip()
            if not user_input:
                continue
            if user_input.lower() in ("exit", "quit", "q"):
                print(f"[{Config.ASSISTANT_NAME}] Shutting down. Have a pleasant day, {Config.USER_NAME}.")
                break

            print(f"[{Config.ASSISTANT_NAME} Processing...]")
            result = orchestrator.process(user_input)
            response = result.get("response", "")
            lang = result.get("language", "en")
            print(f"\n{Config.ASSISTANT_NAME} [{lang.upper()}] >> {response}\n")

            if Config.ENABLE_VOICE_OUT and response:
                voice = "te-IN-MohanNeural" if lang in ("te", "tanglish") else Config.TTS_VOICE
                tts = TextToSpeech(voice=voice)
                tts.speak(response)

        except (KeyboardInterrupt, EOFError):
            print("\nSession ended.")
            break


def main():
    parser = argparse.ArgumentParser(description="Kally - Personal AI Assistant")
    parser.add_argument("--cli", action="store_true", help="Launch interactive CLI mode only")
    parser.add_argument("--voice", action="store_true", help="Launch interactive spoken voice dialogue mode")
    parser.add_argument("--autonomous", action="store_true", help="Launch in continuous fully automated autonomous background daemon mode")
    parser.add_argument("--tray", action="store_true", help="Launch Kally in Windows System Tray background mode")
    parser.add_argument("--goal", type=str, default=None, help="Execute an autonomous multi-step goal directly")
    parser.add_argument("--test-voice", action="store_true", help="Test neural voice synthesis")
    parser.add_argument("--status", action="store_true", help="Display system telemetry and diagnostics")
    parser.add_argument("--port", type=int, default=None, help="Port for the Desktop HUD")
    args = parser.parse_args()

    if args.goal:
        from core.autonomous_engine import autonomous_engine
        print(BANNER)
        print(f"[*] Initializing Autonomous Mission Execution...")
        print(f"[*] Goal: '{args.goal}'\n")
        SoundEffects.startup()
        mission = autonomous_engine.execute_goal(args.goal)
        print(f"\n[+] MISSION REPORT:")
        print(mission["summary"])
        return

    if args.autonomous:
        from core.autonomous_engine import autonomous_daemon
        print(BANNER)
        print(f"[*] Initializing Kally Fully Automated Autonomous Daemon Mode...")
        print(f"[*] Operating in 100% Local Autonomous Mode on Drive D:.")
        print(f"[*] Active Watchdogs: Telemetry Sentinel, Task Sentinel, Storage Integrity.")
        print(f"[*] Press Ctrl+C to terminate autonomous daemon.\n")
        SoundEffects.startup()
        autonomous_daemon.start()
        try:
            while True:
                time.sleep(2)
        except KeyboardInterrupt:
            print(f"\n[*] Autonomous daemon terminating gracefully.")
            autonomous_daemon.stop()
            return

    if args.tray:
        from kally.ui.tray import KallyTrayApp
        target_port = args.port or Config.HUD_PORT
        if is_port_in_use(target_port, Config.HUD_HOST):
            target_port = find_available_port(target_port + 1, Config.HUD_HOST)
        Config.HUD_PORT = target_port
        print(f"[*] Launching Kally System Tray App (HUD Port {target_port})...")
        tray = KallyTrayApp(port=target_port, server_runner=run_hud_server)
        tray.run()
        return

    if args.status:
        telemetry = SystemTools.get_telemetry()
        c_flag = " [LOW SPACE WARNING]" if telemetry.get("c_drive_warning") else ""
        print(f"Kally System Diagnostics:")
        print(f"  CPU Usage:       {telemetry['cpu_percent']}%")
        print(f"  RAM Usage:       {telemetry['ram_percent']}% ({telemetry['ram_used_gb']} / {telemetry['ram_total_gb']} GB)")
        print(f"  Primary Disk D:  {telemetry['disk_free_gb']} GB Free (All Kally storage & models)")
        print(f"  System Disk C:   {telemetry['disk_c_free_gb']} GB Free{c_flag}")
        print(f"  AI Mode:         {Config.AI_MODE.upper()}")
        cloud_display = f"AWS Bedrock (Region: {Config.AWS_REGION})" if Config.CLOUD_PROVIDER != "none" else "Disabled (100% Local-Only on D: drive)"
        print(f"  Cloud Service:   {cloud_display}")
        print(f"  Local GPU:       NVIDIA GeForce RTX 3050 (6GB VRAM)")
        return

    if args.test_voice:
        print("[Voice Test] Synthesizing speech via Edge-TTS...")
        tts = TextToSpeech()
        tts.speak(f"Greetings, {Config.USER_NAME}. All systems are functioning within optimal parameters.", blocking=True)
        print("[Voice Test] Complete.")
        return

    if args.cli:
        asyncio.run(cli_session())
        return

    if args.voice:
        from agents.voice_agent.agent import VoiceAgent
        print(BANNER)
        print(f"[*] Activating Kally Bilingual Voice Agent (English + Telugu)...")
        print(f"[*] Speak clearly into your microphone when prompted.")
        print(f"[*] Press Ctrl+C to terminate voice session.\n")
        agent = VoiceAgent()
        SoundEffects.startup()
        try:
            while True:
                print(f"\n[Kally Listening...] (Say your directive or ask a question in English or Telugu)")
                res = agent.listen_and_respond()
                if res:
                    print(f"Heard: '{res['input_text']}'")
                    print(f"Kally [{res['language'].upper()}]: {res['response']}")
                time.sleep(0.5)
        except KeyboardInterrupt:
            print(f"\n[*] Voice session closed.")
            return

    # Default Mode: Launch Full Desktop HUD + Server
    target_port = args.port or Config.HUD_PORT
    print(BANNER)
    print(f"[*] Initializing {Config.ASSISTANT_NAME} Neural Architecture...")
    print(f"[*] Engine Mode:    {Config.AI_MODE.upper()}")

    # Check port availability
    if is_port_in_use(target_port, Config.HUD_HOST):
        if is_kally_running(target_port, Config.HUD_HOST):
            print(f"[*] Kally Core is already running on http://{Config.HUD_HOST}:{target_port}")
            print(f"[*] Launching Desktop HUD Window...")
            launch_hud_window(target_port)
            print(f"[+] Kally interface opened.")
            return
        else:
            # Port occupied by another service, auto-fallback
            alt_port = find_available_port(target_port + 1, Config.HUD_HOST)
            print(f"[!] Port {target_port} occupied. Automatically routing to free port: {alt_port}")
            target_port = alt_port

    Config.HUD_PORT = target_port
    print(f"[*] HUD Interface:  http://{Config.HUD_HOST}:{Config.HUD_PORT}")
    print(f"[*] Starting core server and launch sequence...\n")

    # Play startup chime
    SoundEffects.startup()

    # Start Uvicorn in background thread
    server_thread = threading.Thread(target=run_hud_server, args=(target_port,), daemon=True)
    server_thread.start()

    # Allow server to bind
    time.sleep(1.2)

    # Launch HUD Window
    if Config.AUTO_OPEN_HUD:
        print(f"[*] Launching Desktop HUD Window...")
        launch_hud_window(target_port)

    print(f"\n[+] {Config.ASSISTANT_NAME} is active and standing by.")
    print("Press Ctrl+C to terminate.")

    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        print(f"\n[*] {Config.ASSISTANT_NAME} shutting down safely.")
        sys.exit(0)


if __name__ == "__main__":
    main()
