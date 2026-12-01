# 🎓 Master Implementation Plan: Project "ROSY"
### *A Complete Engineering Blueprint to Hand-Coding Real-Time Omnimodal AI Agents*

This plan serves as the definitive reference specification and roadmap for building, mastering, and scaling **ROSY** (Reactive Operating system). It captures the foundational architecture, workflow diagrams, file-by-file responsibilities, and phase-by-phase implementation milestones.

---

## 🏛️ PART 1: The Foundational Architecture ("Why & What")

### 1. What is ROSY?
ROSY is an autonomous, real-time multimodal agent. Unlike traditional chatbots that sit waiting for text, process it in turns, and output text, ROSY operates on a **continuous, live Perceive $\rightarrow$ Reason $\rightarrow$ Express loop**:
* **She Hears**: Full-duplex raw 16kHz PCM audio ingress.
* **She Speaks**: 24kHz raw PCM audio egress with $<5\text{ms}$ instant human barge-in interruption.
* **She Sees**: Live webcam frames and desktop screen shares downsampled via canvas and injected directly into the live session as JPEG Blobs.
* **She Acts (Hands)**: Headed browser automation via Playwright without freezing the voice conversation.
* **She Remembers (Mind)**: A tri-tier hybrid memory separating deterministic SQL facts from episodic semantic memory.

---

### 2. The Architectural Paradigm Shift

```
TRADITIONAL CASCADE (BRITTLE & SLOW):
[Mic] ──► [Speech-to-Text (Whisper)] ──► [LLM (Text)] ──► [Text-to-Speech (ElevenLabs)] ──► [Speaker]
           ▲ Latency: 800ms                ▲ Latency: 1.2s        ▲ Latency: 1.0s
           TOTAL DELAY: 3.0s+ | Loss of tone & inflection | Cannot be interrupted naturally!

ROSY ARCHITECTURE (NATIVE OMNIMODAL LOOP):
[Mic 16kHz PCM] ───────┐
                       ▼
[Camera/Screen JPEG] ──► [LiveRequestQueue] ──► [Gemini Live API (gemini-3.1-flash-live-preview)]
                                                       │
                       ┌───────────────────────────────┘
                       ▼
            [24kHz Audio Stream + Live Transcripts + Tool Triggers]
            TOTAL DELAY: <400ms | Preserves vocal inflections | Instant Barge-In!
```

---

## 🔄 PART 2: End-to-End System Workflow & Data Lifecycle

```mermaid
graph TD
    subgraph ClientDeck["Client Layer (Frontend)"]
        Mic["Microphone"] -->|48kHz Float32| AW["AudioWorklet: pcm-processor.js"]
        AW -->|16kHz Int16 PCM| WSSend["WebSocket Dispatcher"]
        Camera["Webcam / Screen Share"] -->|Canvas 512px Downsample| VAD["Voice-Triggered VAD Snap / 2.5s Stream"]
        VAD -->|JPEG Blob (0.55 Quality)| WSSend
    end

    WSSend <==>|Full Duplex WebSocket (/ws)| Gateway["Backend Gateway: FastAPI (main.py)"]

    subgraph CoreEngine["Real-Time Core Engine (ADK & Gemini Live)"]
        Gateway -->|send_realtime(audio & vision)| LRQ["LiveRequestQueue"]
        LRQ <-->|Bidirectional WebSockets/gRPC| Model["Gemini 3.1 Flash Live Preview"]
        Model -->|24kHz Audio Chunks + Transcripts| Runner["ADK Runner: run_live()"]
        Runner --> Gateway
    end

    subgraph ActuationLayer["Phase 3: Actuation (Browser Hands)"]
        Runner -->|Intercept Action| Interceptor["fast_tool_callback"]
        Interceptor -->|Instant Ack {"status": "executing"}| Model
        Interceptor -->|Background Async Task| Playwright["Playwright Headed Chromium"]
        Playwright -->|Viewport Screenshots| Gateway
    end

    subgraph MemoryLayer["Phase 4: Tri-Tier Memory (Mind) - [COMPLETED ✅]"]
        Model <-->|Deterministic Facts| SQLDB[(SQL Store: PostgreSQL/SQLite)]
        Model <-->|Semantic Search| VectorDB[(Vector Store: pgvector/Chroma)]
        Runner -->|Post-Session Distillation| MemoryBank[(Episodic Memory Bank)]
    end

    Gateway -->|24kHz PCM Binary| Player["PCM Player: Web Audio Timeline"]
    Gateway -->|Interrupted Signal| Flush["Purge Audio Timeline (<5ms)"]
```

---

## 📂 PART 3: The Complete File Registry (What, Why & How)

Here is every file in the complete project and its technical role:

```
AGENT ROSY/
├── .env                               # Active environment credentials & model configurations
├── .env.example                       # Documented environment template
├── requirements.txt                   # Production-pinned Python packages
├── AGENTS.md                          # Operational directives & verification commands
├── CONTEXT.md                         # Zero-scan fast-path registry with line numbers
├── docs/                              # Project lifecycle documentation
│   ├── PLAN.md                        # Master Implementation Plan (This document)
│   ├── SPEC.md                        # Technical specifications & WebSocket frame contracts
│   ├── DECISIONS.md                   # Architecture Decision Records (ADRs)
│   ├── TASKS.md                       # Living phase-by-phase implementation checklist
│   ├── TROUBLESHOOTING.md             # Incident & diagnostic resolution logs
│   └── MEMORY.md                      # Post-mortems & permanent anti-recurrence invariants
│
├── backend/
│   ├── __init__.py
│   ├── main.py                        # FastAPI gateway, WebSocket handler, and concurrent loop runner
│   ├── test_key.py                    # Instant terminal diagnostic probe for keys & live models
│   │
│   ├── agent/
│   │   ├── __init__.py
│   │   ├── persona.py                 # System instructions, conciseness invariants, vision grounding
│   │   └── rosy_agent.py              # ADK Agent definition, model binding, and non-blocking callback
│   │
│   ├── tools/
│   │   ├── __init__.py
│   │   ├── system_tools.py            # Utility tools (current time, safe mathematical evaluation)
│   │   └── browser_tools.py           # [PHASE 3] Playwright headed browser automation (navigate, click, type)
│   │
│   └── memory/
│       ├── __init__.py
│       ├── sql_store.py               # [PHASE 4] Relational SQL store for deterministic user facts
│       ├── vector_store.py            # [PHASE 4] Semantic vector search for open-ended knowledge
│       └── memory_bank.py             # [PHASE 4] ADK episodic memory extractor & session callback
│
└── frontend/
    ├── index.html                     # Visual perception deck, audio oscilloscope, transcript feed
    ├── main.js                        # WebSocket client controller, VAD speech snap, audio/video lifecycle
    └── public/
        ├── pcm-processor.js           # AudioWorklet downsampling mic audio to 16kHz PCM off the UI thread
        └── pcm-player.js              # Streaming 24kHz PCM player with <5ms barge-in timeline purge
```

### Detailed File Responsibilities: What, Why & How

#### 1. [`backend/agent/persona.py`](file:///c:/Users/nikhi/Downloads/AGENT%20ROSY/backend/agent/persona.py#L1-L38)
* **What**: ROSY's personality prompt and system behavioral constraints.
* **Why**: Live voice demands strict spoken conciseness (1–2 sentences per turn). Long text or bulleted lists cause severe conversational latency and cognitive fatigue.
* **How**: Enforces absolute foreground bias (*"Focus 100% on the object held closest to the camera right now; do not carry over previous items"*), conciseness invariants, and barge-in adaptability.

#### 2. [`backend/agent/rosy_agent.py`](file:///c:/Users/nikhi/Downloads/AGENT%20ROSY/backend/agent/rosy_agent.py#L1-L68)
* **What**: Configures the Google ADK `Agent` instance with the `gemini-3.1-flash-live-preview` model, `Aoede` voice configuration, tools list, and tool interceptor callback.
* **Why**: Declarative agent abstraction that maps tools directly to Gemini Live function calling.
* **How**: Implements `fast_tool_callback`: when heavy browser actions are triggered, it emits an action log to the client and fires the action in the background while returning an instant ack to the model so audio never stalls.

#### 3. [`backend/main.py`](file:///c:/Users/nikhi/Downloads/AGENT%20ROSY/backend/main.py#L1-L228)
* **What**: The central duplex communications server using FastAPI and WebSockets.
* **Why**: Acts as the real-time bridge coordinating client audio/video with Google's live server.
* **How**: Spawns three concurrent `asyncio` tasks:
  1. `upstream()`: Ingests 16kHz PCM audio bytes and JPEG image Blobs into `LiveRequestQueue`.
  2. `downstream()`: Consumes `runner.run_live()`, streaming 24kHz voice bytes to speaker, transcripts to UI, and barge-in interrupt signals.
  3. `action_feed()`: Streams tool telemetry events in real time.

#### 4. `backend/tools/browser_tools.py` *(Phase 3)*
* **What**: Playwright-based browser automation engine configured with `headless=False`.
* **Why**: Gives ROSY "hands" to perform real tasks on the internet (searching, booking, form filling) in a visible browser window that pops up on your screen.
* **How**: Exposes async functions: `browser_navigate(url)`, `browser_click(selector_or_coords)`, `browser_type(text)`, and `browser_screenshot()`.

#### 5. `backend/memory/sql_store.py` & `memory_bank.py` *(Phase 4)*
* **What**: The tri-tier hybrid memory engine separating deterministic structured facts from episodic conversational memories.
* **Why**: Storing chat transcripts as text context causes hallucinations and token bloat. Relational SQL guarantees exact recall for user data (order IDs, phone numbers, addresses), while Memory Bank captures durable preferences across sessions.
* **How**: SQLAlchemy handles SQLite/PostgreSQL tables. An `after_agent_callback` hook summarizes the completed session and commits learnings to the memory store.

#### 6. [`frontend/public/pcm-processor.js`](file:///c:/Users/nikhi/Downloads/AGENT%20ROSY/frontend/public/pcm-processor.js#L1-L41) & [`frontend/public/pcm-player.js`](file:///c:/Users/nikhi/Downloads/AGENT%20ROSY/frontend/public/pcm-player.js#L1-L85)
* **What**: Low-level Web Audio API audio streaming engines.
* **Why**: Standard JavaScript runs on a single thread. AudioWorklet runs on a dedicated high-priority audio rendering thread, preventing UI lag from causing audio dropouts.
* **How**: `pcm-processor.js` downsamples 48kHz audio to 16kHz linear Int16 PCM. `pcm-player.js` receives 24kHz chunks, schedules them on the timeline, and purges all active buffers in $<5\text{ms}$ upon an interruption signal.

---

## 🗺️ PART 4: Phase-by-Phase Implementation Roadmap & Status

```
┌──────────────────────────────────────────────────────────────────────────────────┐
│ ✅ PHASE 1: Real-Time Bidirectional Voice Core (The Nervous System)             │
│ • Full-duplex WebSocket gateway (FastAPI + ADK Runner)                           │
│ • AudioWorklet 16kHz capture + 24kHz PCM player with <5ms barge-in purge         │
│ • Verified Model: gemini-3.1-flash-live-preview with Voice: Aoede                │
│ • Result: Talking to ROSY in sub-400ms latency with live oscilloscope visualizer │
└────────────────────────────────────────┬─────────────────────────────────────────┘
                                         ▼
┌──────────────────────────────────────────────────────────────────────────────────┐
│ ✅ PHASE 2: Live Real-Time Vision & Multimodal Ingestion (The Eyes)              │
│ • Webcam and Screen Share video streaming                                        │
│ • Hardware-accelerated canvas downsampling (512px, 0.55 JPEG quality)            │
│ • Speech-triggered instant VAD snapshot & 2.5s cadence stream                    │
│ • Foreground recency bias in persona prompt                                      │
│ • Result: ROSY visually recognizes objects and screens live while speaking       │
└────────────────────────────────────────┬─────────────────────────────────────────┘
                                         ▼
┌──────────────────────────────────────────────────────────────────────────────────┐
│ ⏳ PHASE 3: Browser Hands & Headed Actuation (NEXT STEP)                         │
│ • Implement Playwright in headed mode (headless=False)                           │
│ • Launch visible Chromium window on your Windows desktop                         │
│ • Non-blocking tool execution (fast_tool_callback) so voice never freezes        │
│ • Tools: browser_navigate, browser_click, browser_type, browser_scroll           │
│ • Viewport screenshot streaming into the web dashboard                           │
│ • Result: Tell ROSY "Open Wikipedia and search quantum computing" and watch it   │
└────────────────────────────────────────┬─────────────────────────────────────────┘
                                         ▼
┌──────────────────────────────────────────────────────────────────────────────────┐
│ ⏳ PHASE 4: Tri-Tier Hybrid Memory Architecture (The Brain)                      │
│ • Tier A: Relational SQL Store for structured facts (100% Free SQLite/Supabase)  │
│ • Tier B: Semantic Vector Retrieval for knowledge search                         │
│ • Tier C: ADK / Vertex AI Memory Bank with after_agent_callback session saving   │
│ • Result: Cross-session memory recall (ROSY remembers past facts across restarts)│
└────────────────────────────────────────┬─────────────────────────────────────────┘
                                         ▼
┌──────────────────────────────────────────────────────────────────────────────────┐
│ ⏳ PHASE 5: Desktop Transformation & Modular Companion Widget                    │
│ • PyWebView + Microsoft Edge WebView2 architecture (~75MB compact bundle)        │
│ • Dual-window lifecycle: Settings Window + Always-On-Top Floating Widget         │
│ • Modular Canvas/WebGL animation engine (Dynamic Bubble, 2D Sprites, 3D glTF)   │
│ • Explicit camera & screen recording permission gate (Zero-Surveillance)        │
│ • Windows System Tray resident (pystray) & Global Hotkey (Alt + Space)           │
│ • Result: Standalone native desktop companion with headed browser & visual eyes  │
└──────────────────────────────────────────────────────────────────────────────────┘
```


---

## 🖥️ PART 5: Native Desktop Transformation & Modular Companion Widget (Electron DirectComposition) - [COMPLETED ✅]

### 1. Architectural Foundation & Master Process Model
Instead of running inside a standard browser tab or WinForms/PyWebView (which suffered from Windows 11 DWM dark mode background artifacts), ROSY runs as a self-contained native Windows desktop companion powered by **Electron with DirectComposition Hardware Alpha Transparency**:

* **Process Architecture**: A coordinated architecture where the Python backend (FastAPI gateway, ADK Live session runner, Playwright headed browser, Tri-Tier Memory) runs as a high-performance daemon, coupled to an isolated Electron companion runtime (`desktop_electron/main.js`).
* **DirectComposition 32-bit Alpha Transparency**: Uses `transparent: true`, `frame: false`, and `skipTaskbar: true` to render the 3D WebGL crystal rose floating directly over Windows desktop wallpaper and parallel applications with 0 cyan fringe and 0 black background.
* **Single-Instance Win32 Named Mutex**: Standalone launches are protected via `Local\ROSY_DESKTOP_SINGLE_INSTANCE_MUTEX`, preventing multi-click process collisions.

---

### 2. Dual-Window Lifecycle: Settings Window vs. Floating Desktop Widget

```
[User Double-Clicks ROSY.exe / run_desktop.py]
               │
               ▼
   [Python Backend Initializes] ──► (Starts FastAPI on 127.0.0.1:8000)
               │
               ▼
    [Floating Transparent Rose Companion Appears]
    • Color: Adaptive Sky Blue (#38BDF8), Emotion-Driven, or Task-Severity Glow
    • Size: 150px - 400px (Default 200px, Slider on Side Menu)
    • Position: Desktop (Always-On-Top, Draggable via Pointer Capture)
    • Zero Taskbar Footprint: Companion & Menu enforce skipTaskbar: true
               │
       [User Right-Clicks Rose or Clicks 'Controls']
               │
               ▼
    [Decoupled Side Context Menu Opens (menu.html)]
    • Clean professional typography (Strictly zero emojis):
      - Open Companion Hub & Settings...
      - Crystal Texture: Smooth / Hard
      - Companion Dial Size: [Slider: 150px - 400px]
      - Emotion Mood Swatches
      - Camera: On / Off
      - Screen Share: On / Off
      - Microphone: Live / Muted
      - Standby Mode: Active / Standby
               │
    [User Clicks "Open Companion Hub & Settings..."] ──► [Settings Window Opens & Appears on Taskbar]
               │
      [User Clicks 'X' Close on Settings]
               │
               ▼
    [Settings Window Closes] ──► [Rose Companion Stays Active on Desktop]
               │
    [To Terminate ROSY Completely]: Right-click Tray -> Select "Exit ROSY" (or Alt + D + Q)
```

---

### 3. Multi-Modal Companion Widget: Flexible for Dynamic Bubble, 2D & 3D Animations

The floating desktop widget is engineered on top of an **HTML5 Canvas / WebGL 2.0 Layer** (`<canvas id="companionCanvas">`) inside a transparent, frameless, click-through capable native window. It is structured with a modular rendering interface that seamlessly supports three visual modes:

```
                          ┌─────────────────────────────────────┐
                          │    Modular Companion Renderer       │
                          └──────────────────┬──────────────────┘
                                             │
               ┌─────────────────────────────┼─────────────────────────────┐
               ▼                             ▼                             ▼
    [Mode 1: 3D Crystal Rose]     [Mode 2: 2D Spritesheets]       [Mode 3: Full 3D Character]
    • WebGL2 Crystal Rose (Live)  • Future 2D Companion           • Future 3D Character Mesh
    • Living Water Ripple flow    • Preston Blair viseme frames   • Three.js / WebGL 2.0 engine
    • Locked top-down viewing     • Jaw-drop lip sync mesh        • 3D Head-tracking cursor follow
    • Smooth / Hard frost modes   • Zero cyan fringe / colorkey   • Morph target real-time speech
```

* **Mode 1 (Active Production)**: A procedural WebGL2 3D Crystal Rose locked to an overhead top-down perspective with dynamic Living Water Ripple normal perturbation, dual surface frost modes (Smooth vs Hard), strictly 2 bottom framing petals, and Pointer Capture dragging. Right-clicking or tapping "Controls" opens the decoupled 290x440px obsidian glass menu window.
* **Mode 2 (Future 2D Spritesheet Engine)**: Slices multi-frame sprite sheets ($192 \times 208\text{px}$) with animated idle breathing, listening head tilts, and phoneme-synchronized lip-sync jaw displacement without changing the underlying window geometry.
* **Mode 3 (Future 3D Mesh Engine)**: Native WebGL 2.0 / Three.js glTF character rendering featuring real-time 3D head-tracking following your mouse cursor, PBR material lighting, and facial blendshapes driven by live speech tokens.

---

### 4. Explicit Hardware Privacy & Permissions Gate (Zero-Surveillance Invariant)

To guarantee that camera and screen capture are 100% under user control:

* **Default State**: Both **Camera** and **Screen Recording** permissions are set to **DENIED** upon launch.
* **Explicit Opt-In**: The user must explicitly toggle permissions in the **Settings Window** or click the permission lock on the **Widget** to grant access.
* **Zero Silent Access**: If ROSY attempts to take a visual snapshot while permissions are disabled, the action is blocked at the hardware gateway and ROSY speaks: *"Camera access is currently turned off in your settings. Please enable it if you'd like me to see."*
* **Visual Privacy Indicators**:
  - 🟢 **Green Indicator**: Microphone stream active.
  - 🔵 **Cyan Indicator**: Webcam hardware streaming.
  - 🟣 **Purple Indicator**: Screen recording active.
  - **Instant Kill Switch**: Clicking an active indicator immediately terminates the hardware media stream.

---

### 5. Desktop File Registry Additions

```
backend/
├── desktop/
│   ├── __init__.py
│   ├── system_tray.py         # Windows System Tray resident with clean text controls (zero emojis)
│   └── hotkeys.py             # Win32 RegisterHotKey listener (Alt + Space activation)
frontend/
├── widget.html                # WebGL2 3D Crystal Rose with Living Water Ripple & Pointer Capture dragging
├── menu.html                  # Decoupled obsidian glass popout controls window (/menu)
└── companion.js               # Audio-reactive canvas companion engine
run_desktop.py                 # Master single-click desktop entrypoint
desktop_electron/              # Dedicated Electron DirectComposition companion runtime
scripts/build_desktop_exe.py   # Standalone PyInstaller compilation pipeline
```

---

## ⚡ PART 6: Phase 8 — Multimodal Productivity Suite, Cloud Browser Sandboxes & Sub-Region Zoom OCR - [COMPLETED ✅]

```
┌──────────────────────────────────────────────────────────────────────────────────┐
│ 🚀 PHASE 8: Productivity Tool Calling, Cloud Sandboxes & Sub-Region Zoom OCR     │
│ • Native Productivity Tool Calling Suite:                                        │
│   - Gmail: read inbox, search messages, draft emails, direct send                │
│   - Google Calendar: list upcoming events, schedule meetings, check availability │
│   - To-Do Management: add tasks, list tasks, complete tasks, delete tasks        │
│   - Persistent SQLite store (data/productivity.db) + OAuth cloud hooks           │
│ • Cloud-Hosted Virtual Browser Sandboxes:                                        │
│   - Containerized headless Chromium in Docker with Xvfb virtual framebuffer      │
│   - Live display streaming via noVNC (port 6080) & remote CDP (port 9222)        │
│   - Multi-tenant session orchestration for remote Web, Mac, and mobile access    │
│ • High-DPI Sub-Region Zoom OCR:                                                  │
│   - 2.0x–4.0x Lanczos supersampling & adaptive contrast enhancement             │
│   - Optical character localization for dense multi-column e-commerce price grids │
│   - Heuristic tabular parser & Gemini Flash multimodal vision extraction         │
│ • Dual-Layer Reliability: Native ADK FunctionTools + DDAE Fast-Path Actuation    │
└──────────────────────────────────────────────────────────────────────────────────┘
```

### 1. Productivity Tool Calling Architecture (`backend/tools/productivity_tools.py`)
Provides deterministic, zero-latency tool calling directly integrated into ROSY's live conversational loop:
* **Storage Engine**: SQLite database (`data/productivity.db`) with tables `tasks`, `calendar_events`, and `emails`.
* **Zero Voice Delay**: Standard read/write operations execute in $<2\text{ms}$ synchronously in SQLite, allowing ROSY to speak natural direct answers (e.g., *"You have two tasks on your list: Review ROSY Phase 8 and Configure OAuth credentials."*).
* **Dual Execution Protocol**: Supported natively as Google ADK `FunctionTool` declarations with parameter schemas, AND as fast-path voice commands routed via the Deterministic Desktop Actuation Engine (DDAE).

### 2. Cloud-Hosted Virtual Browser Sandboxes (`backend/actuation/sandbox_browser.py` & `docker/`)
Solves the physical monitor constraint for public cloud deployments:
* **The Problem**: On local Windows, ROSY launches a physical Chromium window. In cloud environments (Google Cloud Run, AWS ECS, Kubernetes), the server has no physical monitor, and remote users (phones, Macs, browsers) cannot see a physical screen.
* **The Solution**: 
  - Isolated Docker containers (`docker/Dockerfile.sandbox`) running Xvfb virtual displays (`DISPLAY=:99`, `1280x800x24`).
  - Chromium runs with `--remote-debugging-port=9222` and `--remote-debugging-address=0.0.0.0`.
  - `x11vnc` + `websockify` exposes an HTML5 noVNC viewer on port `6080` (`http://host:6080/vnc.html?autoconnect=true`).
  - `CloudBrowserSandboxManager` dynamically provisions per-user ephemeral sandboxes, routes Playwright over CDP (`connect_over_cdp`), and streams the live virtual screen to remote users.

### 3. High-DPI Sub-Region Zoom OCR (`backend/tools/subregion_ocr.py`)
Solves optical degradation on dense, clustered e-commerce layouts:
* **The Problem**: Whole-viewport 1024x1024 screenshots compress fine print, multi-column price comparison tables (Amazon, Best Buy, Flipkart), and discount tags into unreadable low-resolution artifacts, especially when scrolled partially off-screen.
* **The Solution**:
  - Sub-region coordinate cropping (`box: {x, y, width, height}`) or DOM element targeting (`selector`).
  - Supersampled 2.0x–4.0x high-DPI scaling using PIL's Lanczos resampling kernel.
  - Adaptive contrast normalization (`ImageEnhance.Contrast` + `ImageEnhance.Sharpness`).
  - Optical character localization and regex parsing extracting clean structured table rows: `Product Title`, `Price`, `Original Price`, `Discount %`, and `Rating`.
