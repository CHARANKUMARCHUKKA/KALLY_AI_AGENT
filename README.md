# ⚡ KALLY — Autonomous Personal AI Operating System

> *"Good day, Sir. All systems are operational on Drive D: with AWS Cloud uplink."*

**Kally** is an autonomous personal AI operating system inspired by JARVIS, engineered for **Windows 11** and integrated with **AWS Cloud (Mumbai ap-south-1)** and **Local AI on NVIDIA RTX 3050 (6GB VRAM)**.

---

## 💽 Storage Architecture: Strictly Locked to D: Drive

From your disk analysis:
- **Drive C: (OS)** has only $\approx 20$ GB free (congested).
- **Drive D: (Data)** has $\mathbf{\approx 169\ GB\ free}$.

**Kally is configured to run and store 100% of its data, caches, and models strictly on Drive D:**:
- **Project Root**: `D:/CHERRY/Pro/KALLY`
- **Ollama AI Models**: `D:/OllamaModels` (configured via `OLLAMA_MODELS` environment variable)
- **HuggingFace & Voice Cache**: `D:/CHERRY/.cache/huggingface`
- **Memory Bank & SQLite Databases**: `D:/CHERRY/Pro/KALLY/data/`
- **Screenshots & Document Exports**: `D:/CHERRY/Pro/KALLY/data/screenshots/`

*Drive C: is completely protected from being filled up by large AI model downloads or audio caches.*

---

## ☁️ Cloud Architecture: AWS (Mumbai Region - `ap-south-1`)

1. **AWS Bedrock (`services/cloud_llm/aws_service.py`)**:
   - Primary Cloud Engine: **Anthropic Claude 3.5 Haiku** (`anthropic.claude-3-haiku-20240307-v1:0`) or Meta Llama 3.
   - Hosted in **Asia Pacific (Mumbai) `ap-south-1`** for single-digit millisecond latency across India.
   - Handles advanced reasoning, Telugu/Tanglish understanding, and complex multi-agent workflows.
2. **Amazon S3 (`s3://kally-backups-mumbai`)**:
   - Automated, server-side encrypted (`AES256`) backup of memory databases and audit trails.

---

## 🌟 Core Features

1. **Hybrid AI Engine**:
   - **Cloud**: AWS Bedrock (Mumbai).
   - **Local**: Ollama (`qwen2.5:3b-instruct` on NVIDIA GeForce RTX 3050 6GB VRAM).
   - **Fast-Intent Bypass**: Zero-latency local execution for system diagnostics, app launching, screen capture, and lock workstation.
2. **Bilingual Dialogue (English + Telugu + Tanglish)**:
   - Understands English, pure Telugu script, and phonetic Tanglish (e.g., *"eeroju weather ela undi?"*).
   - Dynamic speech synthesis: speaks in **`te-IN-MohanNeural`** (Telugu) or **`en-GB-RyanNeural`** (British JARVIS style).
3. **Hardware-Guarded Security**:
   - Pre-approved application allowlist.
   - Intercepts destructive actions (`DELETE_FILE`, `REBOOT_PC`, `LOCK_WORKSTATION`) with human-in-the-loop confirmation.
   - Tamper-evident audit logging.
4. **Desktop HUD**:
   - Holographic Arc Reactor, system telemetry gauges, real-time audio visualizer, and push-to-talk console.

---

## 🚀 Quick Start

### 1. Check System Status
```powershell
cd D:\CHERRY\Pro\KALLY
.\venv\Scripts\python.exe main.py --status
```

### 2. Interactive Terminal CLI
```powershell
.\venv\Scripts\python.exe main.py --cli
```

### 3. Launch Desktop HUD Window
Double-click `start_kally.bat` or run:
```powershell
.\venv\Scripts\python.exe main.py
```

---

## ⚙️ Configuration (`.env`)

Add your AWS credentials to `.env`:
```ini
KALLY_CLOUD_PROVIDER=aws_bedrock
AWS_REGION=ap-south-1
AWS_ACCESS_KEY_ID=your_aws_access_key
AWS_SECRET_ACCESS_KEY=your_aws_secret_key
AWS_BEDROCK_MODEL=anthropic.claude-3-haiku-20240307-v1:0
AWS_S3_BUCKET=kally-backups-mumbai
```
