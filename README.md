# ⚡ KALLY — Autonomous Personal AI Assistant (JARVIS-Class)

> *"Good day, Sir. All systems are operational."*

**Kally** is an autonomous, personal AI operating system inspired by Tony Stark's JARVIS. Built directly into your workstation, Kally combines a **Hybrid AI Brain** (Cloud Reasoning + Local Offline LLM), **Neural Speech Synthesis**, a **Cyberpunk Holographic Desktop HUD**, and **Hardware Automation & Telemetry**.

---

## 🌟 Key Features

### 1. 🧠 Hybrid AI Brain
- **Cloud Intelligence**: Integrated with **Google Gemini** (`gemini-2.5-flash`) or OpenAI for deep conversational reasoning, complex coding tasks, and multi-turn planning.
- **Local / Offline LLM**: Native support for **Ollama** (`llama3.2`, `mistral`, `deepseek`) running 100% locally and privately on your machine.
- **Zero-Latency Deterministic Core**: Common system directives (launching apps, system stats, locking PC, taking screenshots, time/date) execute **instantaneously with 0ms LLM latency**, even when completely disconnected from the internet.

### 2. 🖥️ Futuristic Holographic Desktop HUD
- **Arc Reactor Core**: Concentric spinning holographic rings with reactive energy pulse animations that dynamically reflect Kally’s state (`READY`, `LISTENING`, `PROCESSING`, `SPEAKING`).
- **Live System Telemetry**: Circular glowing SVG gauges displaying real-time **CPU load**, **RAM consumption**, **Disk storage**, and **Battery/Power status**.
- **Real-Time Audio Spectrum**: 48-band responsive audio visualizer canvas synced with Kally’s voice output.
- **Synthesizer SFX**: Native Web Audio oscillators generating sci-fi sound effects, boot chimes, and acknowledge tones.

### 3. 🎙️ Neural Voice System
- **Studio-Quality Voice (TTS)**: Powered by Microsoft Azure Neural voices (`edge-tts`) with **zero API keys required**. Default voice is `en-GB-RyanNeural` (British JARVIS accent).
- **Push-to-Talk Voice Input (STT)**: One-click interactive voice input right on the HUD interface.

### 4. 💾 Long-Term Persistent Memory
- Stores user facts, habits, preferences, and project goals across restarts in an ACID-compliant SQLite memory bank (`data/kally_memory.db`).
- Ask *"What do you remember?"* or command *"Remember that my favorite framework is FastAPI"* to build a personalized relationship over time.

### 5. 🛠️ PC Automation & Tools
- **App Launcher**: *"Open Chrome"*, *"Launch VS Code"*, *"Open Calculator"*, *"Open Spotify"*.
- **Security**: *"Lock PC"* / *"Lock workstation"*.
- **Diagnostics**: *"Check system status"*, *"Show telemetry"*.
- **Screen Capture**: *"Take screenshot"*.
- **Live Web Search**: Live search queries and instant answers via DuckDuckGo and open weather endpoints.

---

## 🚀 Quick Start

### Option 1: Double-Click Launcher (Windows)
Double-click **`start_kally.bat`** in the project folder. It will automatically initialize the environment, start the core daemon, and open the Desktop HUD window.

### Option 2: Terminal Execution
```powershell
# 1. Activate Virtual Environment
.\venv\Scripts\Activate.ps1

# 2. Launch Full System (Daemon + Desktop HUD)
python main.py

# Launch CLI Interactive Mode Only
python main.py --cli

# Check Telemetry & Diagnostics
python main.py --status

# Test Neural Speech Voice
python main.py --test-voice
```

---

## ⚙️ Configuration (`.env`)

Edit the `.env` file in the project root to personalize Kally:

```ini
# Identity
KALLY_NAME=Kally
KALLY_USER=Sir

# AI Engine Mode: "hybrid", "cloud", "local"
KALLY_AI_MODE=hybrid

# Cloud Provider (Gemini / OpenAI)
KALLY_CLOUD_PROVIDER=gemini
GEMINI_API_KEY=your_gemini_api_key_here
GEMINI_MODEL=gemini-2.5-flash

# Local LLM (Ollama)
OLLAMA_BASE_URL=http://127.0.0.1:11434
OLLAMA_MODEL=llama3.2:latest

# Voice & Accent
# Options: "en-GB-RyanNeural" (JARVIS), "en-GB-SoniaNeural" (Female British), "en-US-JennyNeural"
KALLY_TTS_VOICE=en-GB-RyanNeural
KALLY_VOICE_OUT=true
```

---

## 📁 Project Architecture

```
KALLY/
├── kally/
│   ├── core/
│   │   ├── brain.py            # Hybrid router (Gemini + Ollama + Fast Intent)
│   │   ├── memory.py           # SQLite persistent facts, notes & history
│   │   └── persona.py          # JARVIS system prompt & identity definition
│   ├── voice/
│   │   ├── tts.py              # Edge-TTS neural speech synthesis
│   │   └── sfx.py              # Sci-Fi audio feedback generator
│   ├── tools/
│   │   ├── registry.py         # Function calling dispatcher
│   │   ├── system_tools.py     # Windows automation, telemetry & screen capture
│   │   └── web_tools.py        # Web search, weather & URL scraper
│   ├── ui/
│   │   ├── server.py           # FastAPI + WebSocket backend
│   │   ├── app_window.py       # Frameless desktop HUD launcher
│   │   └── static/             # Cyberpunk HUD (Arc Reactor, HTML5 audio visualizer)
│   │       ├── index.html
│   │       ├── style.css
│   │       └── app.js
│   └── config.py               # Central environment configuration
├── data/                       # Persistent databases & screenshots
├── main.py                     # System orchestrator
├── start_kally.bat             # One-click Windows launcher
└── requirements.txt            # Python dependencies
```

