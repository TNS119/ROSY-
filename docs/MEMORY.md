# 🧠 ROSY Architectural Memory & Post-Mortems

## Incident Log: Google AI Studio 403 / 1008 Project Restriction

- **Date**: 2026-11-15
- **Symptoms**: `APIError: 1008 The Gemini API free tier is not available for this project.`
- **Cause**: The API key in `.env` is attached to a project where Google restricts the free tier (often Workspace accounts, organization-managed projects, or unbilled Cloud projects). Also, `LIVE_MODEL` had been misconfigured as `gemini-3.5-flash` instead of `gemini-2.5-flash`.
- **Permanent Anti-Recurrence Invariant**:
  - Automatically validate the model string against supported Live models (`gemini-2.5-flash`, `gemini-3.8-live`).
  - Surface clear diagnostic guidance in `docs/TROUBLESHOOTING.md` when Google returns 403 `PERMISSION_DENIED` regarding project billing or age/region eligibility.
- **Action Taken**: Corrected `.env` to `gemini-2.5-flash` and provided the user with exact steps to resolve the Google AI Studio project status or generate a free personal key.


---

## Incident Log: Google AI Studio Auth Key & Live Model Discovery

- **Date**: 2026-11-15
- **Symptoms**: `models/gemini-2.5-flash is not found for API version v1beta, or is not supported for bidiGenerateContent`.
- **Cause**: The user's new Google AI Studio Auth Key (configured in `.env` as `GEMINI_API_KEY`) is fully authorized and functional, however calling `bidiGenerateContent` requires the dedicated Live model endpoint: `gemini-3.1-flash-live-preview`.
- **Permanent Anti-Recurrence Invariant**:
  - Pinned `LIVE_MODEL=gemini-3.1-flash-live-preview` across `.env`, `rosy_agent.py`, and `test_key.py`.
  - Tested and confirmed 100% successful bidirectional Live handshake.


---

## Incident Log: Real-Time Vision Latency & Stale Frame Attention Backlog

- **Date**: 2026-11-15
- **Symptoms**: In continuous stream mode (96+ frames), ROSY exhibited latency and continued to describe a previously held blue towel instead of immediately detecting the newly held pen.
- **Root Cause (5 Whys)**:
  1. *Queue Backlog*: Blasting 1 frame every 1.5s accumulated 96 images in the live session, causing token saturation (~25,000 visual tokens) and queue backlog.
  2. *Payload Size*: 768px JPEG at 0.7 quality generated ~70KB frames, increasing transmission and encoding delay.
  3. *Prompt Attention Persistence*: Autoregressive attention latched onto the predominant object (the towel) from previous frames without an explicit foreground bias directive.
- **Remedy & Invariants**:
  1. *Payload Optimization*: Reduced downsampling to 512px with 0.55 JPEG compression (~15KB per frame, 4x faster transmission).
  2. *VAD Speech-Triggered Snap*: When the user starts speaking (RMS > 0.06), capture an instantaneous fresh frame at that exact millisecond.
  3. *Stream Cadence*: Paced continuous stream to 2.5s to prevent queue backlog.
  4. *Foreground Priority Directive*: Instructed ROSY: *"Focus exclusively on the foreground object held closest to the camera. DO NOT carry over previous objects once a new item is shown."*

---

## Phase 4 Architectural Invariants & Memory Post-Mortems

### 1. Decoupled Asynchronous Consolidation Protocol
- **Observation**: LLM memory consolidation and embedding generation take 1.2s to 3.0s. Running distillation within the live voice loop caused audio stuttering, dropped packets, and live call disconnects.
- **Permanent Invariant**: Live voice calls must NEVER run synchronous memory consolidation.
  - Mid-session explicit saves (`save_user_memory`) execute as non-blocking async background tasks with instant $<1\text{ms}$ return.
  - Whole-session episodic distillation (`trigger_background_distillation`) runs in the `finally:` block upon WebSocket disconnect, completely detached from the live audio loop.

### 2. Zero-Failure Offline Distillation Resilience
- **Observation**: Upstream cloud AI models can encounter transient spikes (`503 UNAVAILABLE`, `429 RESOURCE_EXHAUSTED`). Relying solely on cloud LLMs for session consolidation risks losing user facts when offline or during cloud outages.
- **Permanent Invariant**: `EpisodicMemoryBank` combines primary Gemini 2.5 Flash JSON extraction with a deterministic regex heuristic fallback (`_run_heuristic_distillation`). If the cloud model fails or times out, the system automatically falls back to regex pattern extraction and commits facts without data loss.

### 3. Multi-Device Desktop Local-First with Cloud Flexibility
- **Observation**: Desktop applications require zero-config local startup (no mandatory Docker or cloud dependencies), while production enterprise deployments require cloud storage synchronization across devices.
- **Permanent Invariant**: Provider-agnostic repository pattern via `backend/memory/base.py`:
  - Local Mode (Default): Embedded SQLite WAL (`rosy_memory.db`) + Embedded ChromaDB (`backend/data/chroma_db/`).
  - Cloud Mode: Dynamic `DATABASE_URL` switch to PostgreSQL / Supabase `pgvector` with zero codebase alterations.

### 4. Windows NTFS File Lock Safety with Vector Indices
- **Observation**: On Windows OS, ChromaDB background workers hold file handles open on `data_level0.bin`, leading to `[WinError 32]` during rapid session resets or test teardowns.
- **Permanent Invariant**: Teardown and cleanup routines must explicitly invoke `gc.collect()`, call `vector_store.close()`, and configure test directories with `tempfile.TemporaryDirectory(ignore_cleanup_errors=True)`.

### 5. ChromaDB Native ONNX MiniLM Engine (Zero-PyTorch Architecture)
- **Observation**: PyTorch (`torch`, `torchvision`, `torchaudio`), `transformers`, `scipy`, and `pandas` accounted for >750MB of disk bloat and inflated PyInstaller compile time to >12 minutes, despite only needing 384-dimensional dense sentence embeddings.
- **Permanent Invariant**: ChromaDB is explicitly configured with `ONNXMiniLM_L6_V2` (`from chromadb.utils.embedding_functions import ONNXMiniLM_L6_V2`). Embeddings run via C++ ONNX Runtime and Tokenizers with zero PyTorch dependencies.
- **Results**:
  - Semantic retrieval latency: ~50ms total query time (sub-15ms embedding inference).
  - 100% offline local inference with zero network hops.
  - Full backward compatibility with existing Chroma SQLite and HNSW cosine indices.
  - PyInstaller build time slashed from 12+ minutes to <1 minute.
  - Standalone `ROSY.exe` reduced to 62 MB, and `dist/ROSY/` size trimmed by over 750 MB.
  - Explicit exclusions in `scripts/build_desktop_exe.py` and `ROSY.spec` permanently prevent re-import of PyTorch/Transformers.

---

## Phase 5 Architectural Invariants & Desktop Transformation Post-Mortems

### 1. GPU-Accelerated WebView2 vs. CPU-Bound Python Graphics
- **Observation**: Pure Python GUI toolkits (Tkinter, wxPython) render on CPU threads, causing 25–40% CPU spikes, lack of 32-bit per-pixel alpha transparency (resulting in ugly cyan fringe borders), and choppy 15 FPS animation loops.
- **Permanent Invariant**: All kinetic companion visuals (🩵 breathing plasma core, volumetric atmospheric fog, and acoustic shockwaves) are rendered using hardware-accelerated HTML5 Canvas via Microsoft Edge WebView2 Evergreen runtime (`companion.js`). Python manages the native OS window boundaries, Win32 system tray, and global hotkeys, guaranteeing 60 FPS motion with ~0% CPU overhead.

### 2. Dual-Window Lifecycle & Non-Destructive Settings Close
- **Observation**: Clicking the standard window close ('X') on desktop applications typically terminates the master process, which would kill the floating widget if the settings window was closed.
- **Permanent Invariant**: In `DesktopAppManager`, the settings window close event (`closing`) is intercepted and converted to `hide()`. The settings window remains alive in the background and can be re-opened in `<50ms` via right-clicking the widget or pressing `Alt + Space`, while the floating widget stays active on screen.

### 3. Native Win32 Hotkey Registration (Zero-Driver Dependency)
- **Observation**: Third-party keyboard hooking libraries (e.g., `keyboard`) install low-level Windows keyboard hooks (`WH_KEYBOARD_LL`) that often trigger false-positive antivirus warnings or require elevated administrator privileges.
- **Permanent Invariant**: `GlobalHotkeyService` utilizes Windows native `ctypes.windll.user32.RegisterHotKey` for `Alt + Space` (`MOD_ALT | MOD_NOREPEAT`, `VK_SPACE`). It requires zero elevated privileges, runs on a standard Win32 message loop, and unregisters cleanly on shutdown.

### 4. Clean Professional Typography Guardrail (Zero-Emoji Invariant)
- **Observation**: Casual interfaces often use emoji icons in native desktop context menus or taskbar menus, violating clean professional design guidelines.
- **Permanent Invariant**: Strict compliance with User Rule 4: System tray menus, right-click context menus, and widget controls contain strictly plain text labels (`Settings`, `Widget Size`, `Camera`, `Screen Share`, `Mute Microphone`, `Standby Mode`, `Exit ROSY`) with zero emojis.

### 5. Multi-Path Frozen Asset Resolution & Port Collision Immunity
- **Observation**: Launching `ROSY.exe` produced `{"detail":"Not Found"}` when an orphaned server process held port 8000, and `FRONTEND_DIR` did not resolve `sys._MEIPASS` or `_internal/frontend` in the PyInstaller bundle.
- **Permanent Invariant**:
  - `_resolve_frontend_dir()` in `backend/main.py` searches `sys._MEIPASS` $\rightarrow$ `_internal/frontend` $\rightarrow$ `frontend/` $\rightarrow$ local directory.
  - `find_available_port()` in `run_desktop.py` automatically selects the next free TCP port (8000, 8001, etc.) avoiding address conflicts with stale server daemons.
  - `wait_for_server_healthy()` validates that both `/api/health` and `/widget` return HTTP 200 before launching PyWebView.
  - Asset build pipeline (`scripts/build_desktop_exe.py`) places `frontend/` at both `dist/ROSY/_internal/frontend` and `dist/ROSY/frontend`.


### 6. WinForms Message Pump & STA UI-Thread Invariant (`form.BeginInvoke`)
- **Observation**: Calling WinForms property setters (`form.BackColor`, `form.TransparencyKey`, `form.SetStyle`) from Python background threads caused COM interface casting errors (`0x80004002 E_NOINTERFACE`) and cross-thread message pump deadlocks.
- **Permanent Invariant**: All mutations to WinForms controls and forms must be dispatched via `form.BeginInvoke(Action(...))` onto the form's owner UI thread. Never modify WinForms UI state directly from PyWebView JS bridge methods or async worker threads.

### 7. Edge Chromium Pointer Capture vs. Win32 `ReleaseCapture`
- **Observation**: Edge Chromium child HWND `Chrome_RenderWidgetHostHWND` swallows standard `WM_NCLBUTTONDOWN` messages. Calling `ctypes.windll.user32.ReleaseCapture()` from Python failed because PyWebView's JS bridge runs on background thread pool threads. Fast cursor sweeps resulted in mouse event loss.
- **Permanent Invariant**: Window drag tracking must be initiated client-side using the HTML5 Pointer Capture API (`e.target.setPointerCapture(e.pointerId)`). Relative offsets `(dx, dy)` are scaled by physical monitor DPI (`phys_dx = int(round(dx * scale))`) and translated on the WinForms STA thread.

### 8. Decoupled Multi-Window Screen Edge Collision Avoidance
- **Observation**: Expanding an integrated side panel within a single window enlarged the viewport from 390px to 710px, causing the menu to clip past the monitor's right boundary when the companion was parked near the edge.
- **Permanent Invariant**: Floating companions and control menus must be decoupled into independent PyWebView windows (`widget_window` and `menu_window`). Position calculations in `_position_menu_window` must evaluate the monitor's working area and adaptively flip placement to the left (`wx - mw - 10`) when the companion approaches the right border.

### 9. ChromaDB Rust Extension Fallback & Packaging Resilience
- **Observation**: ChromaDB v0.6+ attempts to load optional compiled rust bindings (`chromadb_rust_bindings`), failing on some Windows environments with `ModuleNotFoundError: No module named 'chromadb.api.rust'`.
- **Permanent Invariant**: `backend/memory/vector_store.py` wraps Chroma initialization in a defensive try/except block. If rust extensions are missing, the vector store automatically falls back to pure-Python SQLite/ONNX execution with zero downtime or memory loss.
