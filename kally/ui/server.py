"""
FastAPI Server and WebSocket Hub for Kally's Futuristic Desktop HUD.
"""

import asyncio
from pathlib import Path
from typing import Set
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from ..config import Config, DATA_DIR
from core.orchestrator import KallyOrchestrator
from ..voice.tts import TextToSpeech
from ..voice.sfx import SoundEffects
from ..tools.system_tools import SystemTools
from core.event_bus import bus

STATIC_DIR = Path(__file__).resolve().parent / "static"
app = FastAPI(title="Kally Desktop HUD")

# Master Orchestrator
orchestrator = KallyOrchestrator()
tts = TextToSpeech()

# Active WebSocket clients
connected_clients: Set[WebSocket] = set()
server_loop: asyncio.AbstractEventLoop = None


@app.on_event("startup")
async def on_startup():
    global server_loop
    server_loop = asyncio.get_running_loop()


@app.on_event("shutdown")
async def on_shutdown():
    orchestrator.shutdown()


def forward_bus_event(event_name: str, payload: dict):
    if connected_clients and server_loop and server_loop.is_running():
        try:
            asyncio.run_coroutine_threadsafe(
                broadcast_all({"type": "bus_event", "event": event_name, "data": payload}),
                server_loop
            )
        except Exception:
            pass


bus.subscribe("notification_delivered", lambda d: forward_bus_event("notification_delivered", d))
bus.subscribe("system_threshold_alert", lambda d: forward_bus_event("system_threshold_alert", d))
bus.subscribe("proactive_briefing_delivered", lambda d: forward_bus_event("proactive_briefing_delivered", d))


@app.get("/")
async def get_index():
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/api/telemetry")
async def get_telemetry():
    return SystemTools.get_telemetry()


@app.get("/api/audio/latest")
async def get_latest_audio():
    audio_file = DATA_DIR / "audio_cache" / "latest_speech.mp3"
    if audio_file.exists():
        return FileResponse(audio_file, media_type="audio/mpeg")
    return {"status": "none"}


@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await websocket.accept()
    connected_clients.add(websocket)

    # Send initial status
    await websocket.send_json({
        "type": "status",
        "data": {
            "state": "READY",
            "assistant_name": Config.ASSISTANT_NAME,
            "user_name": Config.USER_NAME,
            "ai_mode": Config.AI_MODE,
            "cloud_provider": Config.CLOUD_PROVIDER
        }
    })

    try:
        while True:
            data = await websocket.receive_json()
            msg_type = data.get("type")

            if msg_type == "user_message":
                user_text = data.get("text", "").strip()
                if not user_text:
                    continue

                # Broadcast processing state
                SoundEffects.processing()
                await broadcast_all({"type": "state_change", "state": "PROCESSING"})

                # Process via Master Orchestrator (offload to thread to keep WebSocket loop ultra responsive)
                result = await asyncio.to_thread(orchestrator.process, user_text)
                reply_text = result.get("response", "")
                lang = result.get("language", "en")

                # Broadcast speech & response
                await broadcast_all({
                    "type": "assistant_message",
                    "text": reply_text,
                    "tool": result.get("tool"),
                    "engine": result.get("engine"),
                    "language": lang,
                    "requires_confirmation": bool(result.get("requires_confirmation") or result.get("blocked")),
                    "pending_action": result.get("pending_action")
                })

                # Speak response with language-specific voice
                if Config.ENABLE_VOICE_OUT and reply_text:
                    await broadcast_all({"type": "state_change", "state": "SPEAKING"})
                    try:
                        voice_to_use = "te-IN-MohanNeural" if lang in ("te", "tanglish") else Config.TTS_VOICE
                        dynamic_tts = TextToSpeech(voice=voice_to_use)
                        audio_path = await dynamic_tts.generate_speech_file(reply_text)
                        await broadcast_all({
                            "type": "play_audio",
                            "url": f"/api/audio/latest?t={asyncio.get_event_loop().time()}"
                        })
                    except Exception as e:
                        print(f"[TTS Generate Error] {e}")

                await broadcast_all({"type": "state_change", "state": "READY"})

            elif msg_type == "confirm_action":
                approved = bool(data.get("approved", False))
                await broadcast_all({"type": "state_change", "state": "PROCESSING"})
                result = await asyncio.to_thread(orchestrator.resolve_pending_confirmation, approved)
                await broadcast_all({
                    "type": "assistant_message",
                    "text": result.get("response", ""),
                    "tool": result.get("tool"),
                    "engine": result.get("engine", "SECURITY_GATE"),
                    "language": result.get("language", "en"),
                    "requires_confirmation": False
                })
                await broadcast_all({"type": "state_change", "state": "READY"})

            elif msg_type == "request_telemetry":
                stats = SystemTools.get_telemetry()
                await websocket.send_json({"type": "telemetry", "data": stats})

    except WebSocketDisconnect:
        connected_clients.remove(websocket)


async def broadcast_all(message: dict):
    for ws in list(connected_clients):
        try:
            await ws.send_json(message)
        except Exception:
            connected_clients.discard(ws)


# Mount static assets
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
