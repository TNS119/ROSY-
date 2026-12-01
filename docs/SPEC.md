# 📋 Technical Specification: ROSY Multimodal Agent

## 1. System Vision & Purpose
**ROSY** (Reactive Operating system) is a production-grade, conversational multimodal AI agent that moves beyond turn-based text request-response models into a continuous, real-time perceive-reason-express loop.

ROSY can simultaneously:
1. **Hear** user speech with sub-second latency and support natural human barge-in (stopping immediately when interrupted).
2. **See** real-time camera feeds, screen shares, and viewport snapshots via native visual blob injection.
3. **Act** autonomously inside a web browser (clicking, typing, navigating, scraping) without stuttering or breaking the voice conversation.
4. **Remember** across sessions using a tri-tier hybrid memory architecture:
   - *Tier A: Structured Facts* in relational SQL.
   - *Tier B: Semantic Understandings* in vector embeddings.
   - *Tier C: Episodic Context* in managed Memory Banks.

---

## 2. Technical Stack & Dependencies

| Component | Technology | Rationale |
| :--- | :--- | :--- |
| **Model & Core Live Engine** | Gemini Live API (`gemini-2.5-flash` / `gemini-3.1-flash-live`) | Native multimodal bidirectional audio/video streaming without STT/TTS cascade |
| **Agent Framework** | Google Agent Development Kit (ADK) & `google-genai` SDK | Native `LiveRequestQueue`, `Runner.run_live()`, declarative tools, session state |
| **Backend Gateway** | Python 3.11+, FastAPI, Uvicorn, WebSockets | Async non-blocking concurrency for high-throughput streaming |
| **Browser Actuation** | Playwright / Chrome DevTools Protocol (CDP) | Headless/headed browser control, DOM inspection, viewport capture |
| **Relational Memory** | SQLite / PostgreSQL (SQLAlchemy) | ACID-compliant storage for deterministic user attributes, flags, transactions |
| **Vector Memory** | ChromaDB / Vertex AI Vector Search | Dense vector retrieval for semantic similarities |
| **Episodic Memory Bank** | Google ADK Memory Service / Vertex AI Memory Bank | Automatic distillation of conversations into enduring traits and memories |
| **Frontend Client** | React 18+, Vite, TypeScript, TailwindCSS | Fast reactive UI with zero layout thrash |
| **Audio Processing** | Web Audio API + AudioWorklet (16kHz in, 24kHz out) | Dedicated audio render thread preventing UI jank from causing audio dropouts |

---

## 3. Communication Protocol (WebSocket Schema)

### Client $\rightarrow$ Server Messages
- `audio`: Base64-encoded PCM (16kHz, 16-bit mono).
- `frame`: Base64-encoded JPEG image (snapshot or stream frame).
- `text`: Supplementary user text or system context injections.
- `barge_in`: Explicit interrupt signal (auto-detected natively via VAD, but backed by client event).

### Server $\rightarrow$ Client Messages
- `audio`: Raw 24kHz PCM binary chunks.
- `transcript`: `{"role": "user" | "rosy", "text": str, "final": bool}`.
- `action`: `{"tool": str, "status": "executing" | "ok" | "blocked", "args": dict}`.
- `browser_state`: `{"url": str, "screenshot": base64_str, "status": str}`.
- `interrupted`: Signal to stop client-side audio playback immediately.
- `error`: Diagnostic error payload.


---

## 4. Desktop Client & Window Architecture

### 4.1 Multi-Window Layout Specifications
- **Companion Widget (`widget_window`)**:
  - Size: 390px $\times$ 430px, frameless, 32-bit transparent, always on top (`on_top=True`).
  - WebGL2 Procedural 3D Crystal Rose with Living Water Ripple normal perturbation.
  - Locked top-down viewing angle, smooth/hard surface frost modes, strictly 2 bottom framing petals.
  - Interactive status capsule (`#widgetDock`) and dynamic speech transcript bubble (`#messagePopup`).
- **Dedicated External Popout Controls Menu (`menu_window`)**:
  - Size: 290px $\times$ 440px, frameless, 32-bit transparent, always on top.
  - URL endpoint: `http://127.0.0.1:{port}/menu` (`frontend/menu.html`).
  - Adaptive screen-edge collision detection: Automatically positions to the left (`wx - mw - 10`) when the companion is near the right screen border to eliminate clipping.
  - Visual theme: Deep obsidian glass (`rgba(11, 17, 32, 0.96)`) with glowing cyan border (`#38bdf8`), size slider (320px–480px), frost toggle, palette swatches, and zero emojis.
- **Settings Dashboard (`settings_window`)**:
  - Size: 1280px $\times$ 850px, standard framed desktop window, starts hidden in background (`hidden=True`).
  - Intercepted close event (`closing` event calls `hide()`), preserving companion widget lifecycle.

### 4.2 Window Transparency & WinForms DWM Contract
- Controller environment pre-configuration: `WEBVIEW2_DEFAULT_BACKGROUND_COLOR = "0"`.
- Native DWM Glass Frame Extension: `DwmExtendFrameIntoClientArea(hwnd, MARGINS(-1, -1, -1, -1))`.
- WinForms STA UI-thread marshaling: `form.BeginInvoke(Action(...))` setting:
  - `form.SetStyle(ControlStyles.SupportsTransparentBackColor, True)`
  - `form.BackColor = Color.FromArgb(255, 1, 2, 3)`
  - `form.TransparencyKey = Color.FromArgb(255, 1, 2, 3)`

### 4.3 Pointer Capture Dragging Protocol
- Pointer Capture: DOM elements invoke `setPointerCapture(e.pointerId)` on `pointerdown` to lock hardware mouse tracking across monitor boundaries.
- Incremental Delta Tracking: JavaScript dispatches relative `(dx, dy)` offsets to `window.pywebview.api.move_window_by(dx, dy)`.
- Physical DPI Scaling: Python scales logical CSS deltas by the monitor DPI factor (`phys_dx = int(round(dx * scale))`) and translates the native WinForms window on the STA thread.

### 4.4 System Tray & Hotkey Specifications
- **System Tray**: Pystray daemon with sky-cyan 64x64 dynamic icon and clean plain text menu labels (`Show Widget`, `Open Settings`, `Mute Microphone`, `Standby Mode`, `Exit ROSY`) with strictly zero emojis.
- **Global Hotkey**: Win32 native `RegisterHotKey` for `Alt + Space` (`MOD_ALT | MOD_NOREPEAT`, `VK_SPACE`) on a dedicated thread, requiring zero elevated privileges.

---

## 5. Phase 8 Technical Specifications

### 5.1 Productivity Tool Calling Suite Contract
- **To-Do Management (`data/productivity.db`)**:
  - `todo_add_task(task: str, priority: str = "medium", due_date: str = "") -> dict`: Adds task to SQLite `tasks` table with timestamp and pending status.
  - `todo_list_tasks(status: str = "pending", priority: str = "") -> dict`: Queries `tasks` filtered by status (`pending`, `completed`, `all`).
  - `todo_complete_task(task_id_or_title: str) -> dict`: Sets `status = 'completed'` and `completed_at = ISO`.
  - `todo_delete_task(task_id_or_title: str) -> dict`: Deletes task row by ID or matching title.
- **Google Calendar Management**:
  - `calendar_list_events(days_ahead: int = 7, query: str = "") -> dict`: Retrieves up to 20 upcoming events sorted by start time.
  - `calendar_create_event(title: str, start_time: str, end_time: str, description: str, location: str) -> dict`: Inserts meeting into `calendar_events`.
  - `calendar_check_availability(date_str: str) -> dict`: Returns `is_completely_free: bool` and list of `busy_slots`.
- **Gmail Management**:
  - `gmail_read_inbox(max_results: int = 5, query: str = "") -> dict`: Reads recent emails with sender, subject, date, and snippet.
  - `gmail_search_emails(query: str, max_results: int = 5) -> dict`: Full-text search across subject, sender, and body.
  - `gmail_draft_email(to: str, subject: str, body: str) -> dict`: Inserts draft email into `emails` with folder `drafts`.
  - `gmail_send_email(to: str, subject: str, body: str) -> dict`: Sends email and commits row with folder `sent`.

### 5.2 Cloud Browser Sandbox Container Contract
- **Docker Base**: Debian Bookworm with Xvfb, Fluxbox, x11vnc, websockify, and Chromium (`docker/Dockerfile.sandbox`).
- **Ports & Protocols**:
  - Port `9222`: Chromium DevTools Protocol (CDP) WebSocket endpoint (`ws://0.0.0.0:9222/devtools/browser`).
  - Port `6080`: HTML5 noVNC WebSocket streaming (`http://0.0.0.0:6080/vnc.html?autoconnect=true&resize=scale`).
  - Virtual Display: `:99` at `1280x800x24` resolution.
- **Session Manager (`backend/actuation/sandbox_browser.py`)**:
  - `create_sandbox(session_id, user_id)`: Allocates dedicated CDP and noVNC ports with port offsets.
  - `connect_playwright_sandbox(playwright, session_id)`: Binds Playwright over CDP directly to the remote container.

### 5.3 Sub-Region Zoom OCR Contract
- **Input Types**: Coordinate box `{x, y, width, height}`, DOM CSS selector, or raw base64 screenshot.
- **Processing**:
  - Crop target bounding box with viewport boundary clamping.
  - High-DPI supersampling via PIL `Image.Resampling.LANCZOS` with `zoom_factor >= 2.0`.
  - Adaptive contrast enhancement (`ImageEnhance.Contrast` factor 1.4, `ImageEnhance.Sharpness` factor 1.3).
  - Currency pattern localization supporting thousands separators and decimal formats (`[$₹£€]\s*(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d{2})?`).
  - Returns structured product rows: `{"title": str, "price": str, "original_price": str, "discount": str, "rating": str}`.
