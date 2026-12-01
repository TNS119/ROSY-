# ROSY — Reactive Operating System

**ROSY** is a real-time, bidirectional multimodal AI desktop companion built on **Google ADK**, the **Gemini Live API**, **FastAPI**, and **Electron**. It combines low-latency native voice streaming, live vision perception, tri-tier persistent memory, and autonomous browser & desktop actuation inside a hardware-accelerated 3D Crystal Rose desktop widget.

---

## Windows Desktop Download

> [!NOTE]
> **Pre-built Windows Installer (`.exe`)**: Once the GitHub Release pipeline is published, users will be able to download the standalone installer directly from:
> `https://github.com/<YOUR_GITHUB_USERNAME>/<YOUR_REPO_NAME>/releases/latest/download/ROSY_Setup.exe`

Until the first public release is tagged, you can run ROSY from source or build the `.exe` locally using the instructions below.

---

## Key Capabilities (Current Stage)

- **Full-Duplex Bidirectional Voice (`Gemini Live API`)**
  - Streams `16 kHz` linear PCM microphone audio upstream via a dedicated `AudioWorklet` (`frontend/public/pcm-processor.js`) and plays `24 kHz` PCM responses downstream (`frontend/public/pcm-player.js`) with instant `<5 ms` barge-in interruption.
  - Dynamic, context-aware startup greetings (time-of-day, day-of-week, pending tasks, and anti-repetition history) plus wake-word detection.
- **DirectComposition 3D Crystal Rose Desktop Companion**
  - Transparent, frameless Electron widget (`desktop_electron/main.js`, `frontend/widget.html`) with zero taskbar footprint (`skipTaskbar: true`), WebGL2 3D Crystal Rose shader, living water ripple caustics, 8 emotion-mapped crystalline palettes, dynamic circular mouse passthrough, and popout quick controls (`frontend/menu.html`).
  - Global hotkeys (`Alt + Space`, `Alt + X`, `Alt + Shift + Space`) and Win32 single-instance protection.
- **Tri-Tier Persistent Memory**
  - **Tier 1 (SQL — `backend/memory/sql_store.py`):** Structured user facts, identity, and productivity records via SQLAlchemy + `aiosqlite`.
  - **Tier 2 (Vector — `backend/memory/vector_store.py`):** Semantic similarity retrieval via ChromaDB + ONNX embeddings (with resilient in-memory fallback).
  - **Tier 3 (Episodic Bank — `backend/memory/memory_bank.py`):** Cross-session conversational distillation.
- **Autonomous Browser & Desktop Actuation**
  - Headed Playwright Chromium automation (`backend/tools/browser_tools.py`) in isolated guest contexts with automatic closed-browser recovery, YouTube ad filtering, conscious on-screen clicking, and universal interstitial popup dismissal.
  - Native Windows application launching and window focus management (`backend/tools/desktop_tools.py`).
  - Non-blocking `before_tool_callback` dispatch so browser/OS actions never freeze live voice audio.
- **Productivity, Vision OCR & Cloud Sandbox Foundations**
  - Local To-Do tracking, Google Calendar & Gmail tools (`backend/tools/productivity_tools.py`).
  - High-DPI Lanczos subregion OCR (`backend/tools/subregion_ocr.py`).
  - Dockerized virtual browser sandbox (`docker/Dockerfile.sandbox`, `docker/docker-compose.sandbox.yml`) with Xvfb, noVNC (`6080`), and remote Chromium CDP (`9222`).

---

## System Architecture

```mermaid
graph TD
    User([User]) <-->|16kHz / 24kHz PCM & Vision| Client[Electron Companion + WebGL2 / AudioWorklet]
    Client <-->|WebSocket Duplex| Server[FastAPI Gateway: backend/main.py]

    subgraph Core["ROSY Real-Time Core"]
        Server -->|LiveRequestQueue| Runner[Google ADK Runner]
        Runner <-->|Bidi Stream| Gemini[Gemini Live API]
    end

    subgraph Hands["Non-Blocking Actuation"]
        Runner -->|before_tool_callback| Browser[Playwright Chromium]
        Runner -->|Win32| Desktop[Windows App Launcher]
    end

    subgraph Mind["Tri-Tier Memory"]
        Runner <--> SQL[(SQLite / SQLAlchemy)]
        Runner <--> Vector[(ChromaDB Vector Store)]
        Runner <--> Bank[(Episodic Memory Bank)]
    end
```

---

## Quick Start (Run From Source)

### Prerequisites
- **Windows 10 / 11** (for the Electron Desktop Companion & Win32 hotkeys)
- **Python 3.11+**
- **Node.js 18+** (for `desktop_electron/`)
- A valid **Gemini API Key** (`GEMINI_API_KEY`)

### 1. Clone & Configure Environment
```powershell
git clone https://github.com/<YOUR_GITHUB_USERNAME>/<YOUR_REPO_NAME>.git
cd "AGENT ROSY"

python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

Install Playwright Chromium (required for browser actuation):
```powershell
playwright install chromium
```

Install Electron runtime dependencies:
```powershell
cd desktop_electron
npm install
cd ..
```

Create your local `.env` from `.env.example` and set your API key:
```powershell
copy .env.example .env
```
Edit `.env`:
```env
GEMINI_API_KEY=your_gemini_api_key_here
LIVE_MODEL=gemini-3.1-flash-live-preview
```

### 2. Launch ROSY Desktop Companion
```powershell
python run_desktop.py
```

### 3. Run Backend Server Only (Web / Development Mode)
```powershell
uvicorn backend.main:app --host 127.0.0.1 --port 8000 --reload
```

---

## Build Standalone Windows `.exe`
To compile the standalone executable locally using PyInstaller:
```powershell
python scripts/build_desktop_exe.py
```
The compiled bundle is generated at `dist/ROSY/ROSY.exe`.

---

## Running Tests
```powershell
# Full test suite
pytest tests/ -v

# Desktop & status verification suite
pytest tests/test_desktop_transformation.py tests/test_desktop_and_status.py -v
```

---

## Project Structure

```text
├── backend/
│   ├── main.py                  # FastAPI + WebSocket duplex gateway & live session loop
│   ├── agent/                   # ADK agent setup & persona directives
│   ├── memory/                  # Tri-Tier Memory (SQL, ChromaDB Vector, Episodic Bank)
│   ├── tools/                   # Browser (Playwright), Desktop (Win32), Productivity, Subregion OCR
│   ├── desktop/                 # System tray & Win32 global hotkeys
│   ├── actuation/               # Cloud browser sandbox coordinator
│   └── security/                # Permission guard for sensitive operations
├── desktop_electron/            # Electron DirectComposition companion & IPC bridge
├── frontend/                    # WebGL2 3D Crystal Rose widget, popout menu, Settings & AudioWorklets
├── docker/                      # Virtual Browser Sandbox (Xvfb + noVNC + Chromium CDP)
├── scripts/                     # PyInstaller build pipeline & verification utilities
├── tests/                       # Pytest test suite
├── docs/                        # Architecture specs, decisions, and audit docs
├── run_desktop.py               # Master desktop launcher
├── CONTEXT.md                   # File-level architecture & line-number registry
└── AGENTS.md                    # Operational rules & development protocols
```
