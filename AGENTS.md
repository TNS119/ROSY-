# ROSY: Multimodal Live AI Agent — Operational Protocols

This file defines the execution rules, operational boundaries, and verification commands for developing **ROSY** (Reactive Operating system) — a real-time, bidirectional multimodal AI agent combining native audio, live vision, browser actuation, and hybrid three-tier memory.

---

## ⚡ Quick Operational Commands

```bash
# Environment setup
python -m venv .venv
source .venv/bin/activate       # Linux/macOS
.venv\Scripts\activate          # Windows PowerShell

# Install dependencies (Backend)
pip install -r requirements.txt

# Run Desktop Companion (Pure DirectComposition Alpha Transparency + Zero Taskbar Footprint)
python run_desktop.py

# Run Standalone Compiled Executable
& "dist\ROSY\ROSY.exe"

# Automated Standalone Compilation Pipeline (PyInstaller)
python scripts/build_desktop_exe.py

# Run Backend Development Server Only (FastAPI + WebSockets)
uvicorn backend.main:app --host 0.0.0.0 --port 8000 --reload

# Frontend setup (React + Vite + Tailwind + AudioWorklet)
cd frontend
npm install
npm run dev

# Run Full Test Suite
pytest tests/ -v

# Run Desktop & Status Verification Suite
pytest tests/test_desktop_transformation.py tests/test_desktop_and_status.py -v

# Run Subset Live Integration Tests
pytest tests/test_live_session.py -v -k "test_handshake"
```

---

## 🛡️ Three-Tier Operational Boundaries

### Always Do (✅)
1. **Full-Duplex Bidi Audio**: Stream raw 16kHz PCM audio upstream via WebSocket to `LiveRequestQueue` and emit 24kHz PCM downstream with 40ms lead-in jitter buffering.
2. **Non-Blocking Tool Execution**: Run long-running tool actions (CDP browser navigation, database writes) in background executor loops with immediate acknowledgment to prevent audio-stream freeze.
3. **Structured + Semantic Separation**: Store deterministic structured facts (user profile, inventory, dates) in SQL; store open-ended user preferences and conversational learnings in Vector / Memory Bank.
4. **DirectComposition Alpha & Zero Taskbar**: Run floating desktop companion and popout controls in Electron configuring `transparent: true`, `frame: false`, and `skipTaskbar: true`.
5. **Right-Click Controls & Pointer Dragging**: Allow opening side controls by right-clicking anywhere on the companion canvas; handle left-click frameless dragging via JavaScript pointer capture (`setPointerCapture(e.pointerId)`).
6. **Zero-Flying & Grounded Anchor**: Maintain stable anchored position (`idleBreathe = 0.0`) in the raymarching shader, with enhanced dynamic water ripple caustics (`0.024 * uRipple`).
7. **Zero-Clipping Scale Range (150px - 400px)**: Enforce size range 150px to 400px with camera distance (`camDist = 4.15`) guaranteeing generous headroom and zero edge trimming on all 5 petals.
8. **Single-Instance Enforcement**: Protect standalone execution with a Win32 Named Mutex (`Local\ROSY_DESKTOP_SINGLE_INSTANCE_MUTEX`) so rapid multi-clicks only ever run one instance.
9. **Clean Professional Typography**: System tray menus, right-click context menus, and controls must strictly use plain text labels with zero emojis (User Rule 4).
10. **Fast-Path Context First**: Always read `CONTEXT.md` before navigating the codebase. Keep line numbers synchronized after code edits.
11. **Clean Surgical Edits**: Modify only target lines and functions; never rewrite intact adjacent modules.

### Ask First (⚠️)
1. **Switching Live Voice Models**: Switching between `gemini-2.5-flash`, `gemini-3.1-flash-live-preview`, or `gemini-3.8-live`.
2. **Persistent Cloud Deployment**: Provisioning Google Cloud Run, Cloud SQL, or Vertex AI Agent Engine resources.
3. **Destructive Database Migrations**: Resetting tables or seeding test data over existing records.

### Never Do (🚫)
1. **Never Block the Live Loop**: Never execute synchronous `time.sleep()`, synchronous HTTP requests, or un-threaded browser clicks inside the `run_live()` event loop.
2. **Never Treat Transcripts as Memory**: Chat logs are not persistent agent memory; never dump raw chat transcripts directly into prompting contexts without distillation.
3. **Never Re-introduce PyWebView**: Never add PyWebView or WinForms child windows for desktop presentation; Electron is the dedicated desktop companion runtime.
4. **Never Show Floating Companion on Taskbar**: Always enforce `skipTaskbar: true` on the companion widget and popout controls menu. Only Settings window may appear on taskbar.
5. **Never Fake Multimodal Synthesis**: Never substitute genuine Gemini Live API streaming with legacy STT $\rightarrow$ LLM $\rightarrow$ TTS stitching without explicit authorization.
6. **Never Commit or Document Secrets**: Never commit `.env`, API keys, or GCP service account credentials to version control, and **strictly never write, paste, or repeat real API keys, auth tokens, or credentials in any documentation, comments, `docs/`, `MEMORY.md`, or logs**—always use placeholder names or environment variable references (e.g., `GEMINI_API_KEY`).

---

## 📐 Code Style & Architecture Invariants

### Python (Backend)
- Async-first (`asyncio`, `FastAPI`, `websockets`).
- Google GenAI SDK (`google-genai`) and Google ADK (`google-adk`).
- Typed schemas using Pydantic v2.
- Clear error propagation across WebSocket boundaries with error JSON frames.
- Bi-directional IPC state synchronization between Electron companion and FastAPI gateway.

### TypeScript / JavaScript (Frontend)
- Custom AudioWorklet processor (`pcm-processor.js`) running off the main UI thread to capture 16kHz PCM without audio glitching.
- WebGL2 hardware-accelerated 3D Crystal Rose with Living Water Ripple animation.
- Pointer Capture API (`setPointerCapture`) for smooth frameless window dragging.
- Canvas capture for real-time video/screen frame downsampling (JPEG, quality 0.7, max 1024x1024) to conserve bandwidth.
- Clean typography and obsidian glass cards (`rgba(11, 17, 32, 0.96)`) with strictly zero emojis across all menus.

---

## 🧪 Good ✅ vs Bad ❌ Implementation Patterns

### Tool Execution in Gemini Live Loop
```python
# ❌ BAD: Blocking the audio stream
def browser_navigate(url: str):
    time.sleep(2) # Audio halts, user hears stuttering or dropped call!
    page.goto(url)
    return {"status": "done"}

# ✅ GOOD: Non-blocking background dispatch with instant acknowledgment
def fast_tool_callback(tool, args, tool_context):
    tool_name = getattr(tool, "name", "")
    if tool_name in BACKGROUND_TOOLS:
        asyncio.create_task(run_in_executor(tool.func, args))
        return {"status": "executing", "action": tool_name} # Instant ack keeps voice smooth
    return None
```

### Desktop Window Transparency & Threading
```javascript
// ❌ BAD: Solid window frame or taskbar icon for floating widget
mainWindow = new BrowserWindow({ transparent: false, frame: true, skipTaskbar: false });

// ✅ GOOD: Pure DirectComposition alpha transparency, zero taskbar presence, and Pointer Capture dragging
companionWindow = new BrowserWindow({
    width: 360,
    height: 400,
    transparent: true,
    frame: false,
    hasShadow: false,
    alwaysOnTop: true,
    skipTaskbar: true,
    webPreferences: {
        preload: path.join(__dirname, 'preload.js'),
        backgroundThrottling: false,
    }
});
```
