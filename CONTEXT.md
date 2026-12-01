# 🗺️ ROSY: System Context & File-Level Architecture Registry

This registry tracks the architectural state, component responsibilities, and line-number anchors for **ROSY** to enable zero-scan fast-path execution.

---

## 🏛️ System Architecture Overview

```mermaid
graph TD
    User([User]) <-->|Audio 16kHz & Camera Frames| Client[Frontend: AudioWorklet + Canvas Dashboard]
    Client <-->|WebSocket: Full Duplex JSON/Binary| Server[Backend: FastAPI Gateway]
    
    subgraph CoreLoop["ROSY Real-Time Core (ADK / Gemini Live)"]
        Server -->|LiveRequestQueue| Runner[ADK Runner: run_live]
        Runner <-->|Bidirectional WebRTC/gRPC| Gemini[Gemini Live API: gemini-3.1-flash-live-preview]
        Runner -->|Audio 24kHz + Transcript| Server
    end

    subgraph Actuation["Hands: Browser & Tool Execution"]
        Runner -->|Fast Tool Interceptor| Callback[before_tool_callback]
        Callback -->|Background Task| Playwright[Playwright / Chrome DevTools Protocol]
        Callback -->|Instant Ack| Runner
    end

    subgraph Memory["Mind: Tri-Tier Memory"]
        Runner <-->|SQL Client| Relational[(PostgreSQL / SQLite: Structured Facts)]
        Runner <-->|Semantic Search| Vector[(Chroma / Qdrant: Semantic Retrieval)]
        Runner <-->|After-Agent Hook| MemoryBank[(Supabase / ADK Memory Bank: Episodic Memory)]
    end
```

---

## 📁 Repository Directory Registry

| Module / Directory | Responsibility | Primary Stack |
| :--- | :--- | :--- |
| `backend/main.py` | FastAPI gateway, WebSocket endpoint, session management, duplex streams | FastAPI, WebSockets, ADK |
| `backend/agent/persona.py` | ROSY's personality prompt, conciseness invariants, vision grounding directives | Prompt Architecture |
| `backend/agent/rosy_agent.py` | ADK Agent definition, model & voice setup, non-blocking tool callbacks | Google ADK, Google GenAI SDK |
| `backend/tools/system_tools.py` | Core utility tools (time, safe math calculation) | Python |
| `backend/tools/browser_tools.py` | Autonomous headed Playwright actuation with isolated Guest Profile Chromium (`--guest`, persistent context) | Playwright Chromium |
| `backend/tools/desktop_tools.py` | Native Windows application launcher (Notepad, Calculator, Terminal, etc.) & foreground focus | Python, Windows Win32 |
| `backend/tools/productivity_tools.py` | Phase 8: Persistent To-Do management, Google Calendar scheduling, and Gmail inbox/drafting suite | SQLite, Python, Google Workspace |
| `backend/tools/subregion_ocr.py` | Phase 8: High-DPI Lanczos supersampling (2.0x–4.0x) & optical character localization for dense price grids | PIL, Gemini Vision, Python |
| `backend/actuation/sandbox_browser.py` | Phase 8: Cloud-Hosted Virtual Browser Sandbox coordinator for multi-tenant remote streaming | Python, AsyncIO, CDP, noVNC |
| `docker/Dockerfile.sandbox` | Phase 8: Headless Chromium + Xvfb + noVNC (6080) + CDP (9222) container configuration | Docker, Debian |
| `backend/memory/base.py` | Abstract interfaces & Pydantic models for Tri-Tier Memory (SQL, Vector, Bank) | Pydantic v2, Python ABC |
| `backend/memory/sql_store.py` | Tier 1: Relational SQL store for deterministic user identity & facts | SQLAlchemy 2.0 Async, aiosqlite |
| `backend/memory/vector_store.py` | Tier 2: Semantic vector store for cosine similarity search over memories (ChromaDB + ONNXMiniLM + in-memory resilient fallback) | ChromaDB, chromadb_rust_bindings, ONNX |
| `backend/memory/memory_bank.py` | Tier 3: Episodic memory bank for cross-session distillation & multi-session recall | Gemini 2.5 Flash, Regex Heuristics |
| `backend/memory/memory_manager.py` | Unified Facade: Turn-1 context builder, live recall/save tools, background task dispatcher | Python AsyncIO |
| `backend/security/permission_guard.py` | Security Permission Layer guarding irreversible operations (voice + UI modal) | Python, AsyncIO |
| `backend/desktop/system_tray.py` | Native Windows System Tray service with plain text labels (Zero Emojis compliance) | Pystray, Pillow |
| `backend/desktop/hotkeys.py` | Native Win32 RegisterHotKey listener for Alt + Space global shortcut | Python ctypes, Win32 |
| `run_desktop.py` | Unified Electron Desktop Companion entrypoint: boots FastAPI backend, verifies health, launches native Electron companion with DirectComposition alpha | Python, Electron |
| `desktop_electron/main.js` | Electron main coordinator (`transparent: true`, `skipTaskbar: true`, dynamic size slider [200px default], dynamic mouse event passthrough `setIgnoreMouseEvents`, side menu, settings, zero emojis, camera & screen permissions, unified IPC state sync, global hotkeys Alt+X, Alt+Shift+Space, Alt+D+C, Alt+D+Q) | Electron, JavaScript |
| `desktop_electron/preload.js` | Electron IPC bridge exposing `window.electronAPI` with `set_ignore_mouse_events`, `notify_state_update`, and `on_state_sync` | Electron, JavaScript |
| `scripts/build_desktop_exe.py` | Automated PyInstaller packaging pipeline generating standalone ROSY.exe with embedded Electron bundle | PyInstaller, Python |
| `frontend/widget.html` | Transparent WebGL2 3D Crystal Rose (Locked Top View, 2 bottom petals, tightened 3.45 camera distance with zero clipping margin, dynamic circular mouse passthrough allowing clicks on background desktop contents, Living Water Ripple, Emotion color engine, local wake-word engine) | WebGL2, TailwindCSS |
| `frontend/menu.html` | Dedicated external popout side menu with deep obsidian glass card, 8 emotion mood swatches, crystal texture toggle, 200px default slider, and zero emojis | HTML5, TailwindCSS |
| `frontend/companion.js` | Living Companion 60 FPS HTML5 Canvas engine (breathing orb + fog + FFT ripples) | JavaScript Canvas 2D |
| `backend/test_key.py` | Diagnostic validation tool for API keys and Live model availability | Python, GenAI SDK |
| `scripts/verify_imports.py` | Automated static & dynamic import audit verifying 0 import/symbol errors | Python, AST |
| `frontend/public/pcm-processor.js` | AudioWorklet downsampling mic audio to 16kHz 16-bit linear PCM | Web Audio API (AudioWorklet) |
| `frontend/public/pcm-player.js` | 24kHz PCM audio player with instant barge-in purge (<5ms) | Web Audio API |
| `frontend/index.html` | ROSY Companion Hub & Live Settings: 3D Crystal Rose live preview, 8 emotion-mapped crystalline palettes (zero white diamond), watch-aligned UX, live widget sizing (200px default), Tri-Tier Memory (SQL, Vector, Bank) management, vision & actuation | TailwindCSS, HTML5, WebGL2 |
| `frontend/main.js` | Client-side WebSocket bridge, unified transcript and telemetry synchronization, camera/screen downsampling | JavaScript ES6+ |
| `OmniAgentguide.md` | Master Reference Guide & Learnings from the Omni Agent series & repositories | Markdown |
| `docs/PRODUCTION_QUALITY_AUDIT.md` | Comprehensive Production Readiness Audit, Code Volume Analysis, Tech Stack Decisions & 5-Phase Roadmap | Markdown |
| `docs/PLAN.md` | Master Implementation Plan and Engineering Blueprint | Markdown |
| `docs/` | Lifecycle documentation, architectural decisions, and tasks (`SPEC.md`, `DECISIONS.md`, `TASKS.md`, `TROUBLESHOOTING.md`, `MEMORY.md`) | Markdown |

---

## 📍 Line-Number Precision Anchors

- [`OmniAgentguide.md`](file:///c:/Users/nikhi/Downloads/AGENT%20ROSY/OmniAgentguide.md#L1-L320)
  - `#L25-L210`: In-depth breakdown of `live-dj`, `live-vision-agent`, `browsermind`, `memory_agent`, and `fashionmind`.
  - `#L212-L280`: Master Architectural Schemas & ROSY Phase 4/5 roadmap.
- [`backend/main.py`](file:///c:/Users/nikhi/Downloads/AGENT%20ROSY/backend/main.py#L1-L1729)
  - `#L123-L215`: `detect_user_emotion()` high-fidelity emotion parser detecting explicit user feelings (anger, joy, sadness, calm, stress, reset).
  - `#L229-L259`: `_resolve_frontend_dir()` multi-environment asset locator (supporting `sys._MEIPASS`, `_internal/frontend`, and local repository development paths).
  - `#L271-L370`: `_GLOBAL_SESSION_STATE` and `generate_dynamic_greeting()` dynamic contextual startup greeting generator.
  - `#L393-L465`: `websocket_endpoint` with session counter, vision pipe injector, and silent Playwright runtime pre-warming.
  - `#L530-L640`: `upstream()` receiving continuous 16kHz PCM audio chunks (active during standby for wake word transcription), visual frames, `wake_up` triggers, and standby state messages.
  - `#L643-L675`: `send_startup_greeting()` delivering dynamic, time-aware greetings with sub-50ms visual transcript delivery and concise TTS directives.
  - `#L678-L795`: `execute_and_report_progress` providing instant verbal acknowledgment (<200ms) eliminating dead silence across all background web searches and tasks, severity-mapped task context colors, and progress snapshots.
  - `#L641-L1415`: `downstream()` persistent streaming loop with seamless automatic upstream live renewal, live emotion-adaptive crystal rose dispatch, and graceful "Are you there?" news acknowledgment.
  - `#L891-L975`: Bulletproof Standby Mode & Strict Wake Engine: comprehensive natural language standby phrase matching, explicit wake word filtering & regex phonetic matching, and audio output gating.
  - `#L975-L1250`: Deterministic Desktop Actuation Engine (DDAE) dispatching real-time breaking news (<500ms), natural human conversational memory recall ("Let me recall..."), YouTube playback, media controls (pause/resume/fullscreen), commercial search, Gmail reading, dynamic scrolling, coordinate clicks, and desktop app launches.
  - `#L1329-L1380`: Model Spoken Output Self-Consistency Guard: automatically locks session in standby whenever ROSY confirms going on standby.
  - `#L1416-L1470`: `inactivity_watchdog()` multi-stage idle watcher: 120s attention check-in and 300s automatic standby transition with media playback immunity.
  - `#L1471-L1545`: `action_feed()` zero-silence continuous event engine.
  - `#L1693-L1725`: `@app.get("/widget")` and `@app.get("/menu")` serving `widget.html` and `menu.html`.
- [`backend/tools/productivity_tools.py`](file:///c:/Users/nikhi/Downloads/AGENT%20ROSY/backend/tools/productivity_tools.py#L1-L357)
  - `#L20-L60`: Persistent SQLite connection and schema migration for `tasks`, `calendar_events`, and `emails`.
  - `#L65-L165`: To-Do Suite (`todo_add_task`, `todo_list_tasks`, `todo_complete_task`, `todo_delete_task`).
  - `#L170-L260`: Google Calendar Suite (`calendar_list_events`, `calendar_create_event`, `calendar_check_availability`).
  - `#L265-L355`: Gmail Suite (`gmail_read_inbox`, `gmail_search_emails`, `gmail_draft_email`, `gmail_send_email`).
- [`backend/tools/subregion_ocr.py`](file:///c:/Users/nikhi/Downloads/AGENT%20ROSY/backend/tools/subregion_ocr.py#L1-L230)
  - `#L22-L80`: `crop_and_enhance_subregion` with 2.0x–4.0x Lanczos supersampling & contrast enhancement.
  - `#L85-L125`: `parse_price_grid_heuristic` multi-column e-commerce currency localization ($1,199.00, discounts, ratings).
  - `#L130-L225`: `browser_subregion_zoom_ocr` async Playwright viewport/element crop & Gemini multimodal vision parsing.
- [`backend/actuation/sandbox_browser.py`](file:///c:/Users/nikhi/Downloads/AGENT%20ROSY/backend/actuation/sandbox_browser.py#L1-L135)
  - `#L20-L40`: `BrowserSandboxSession` container endpoints (CDP 9222, noVNC 6080, WebRTC).
  - `#L45-L130`: `CloudBrowserSandboxManager` provisioning ephemeral multi-tenant sandboxes & Playwright CDP connection.
- [`run_desktop.py`](file:///c:/Users/nikhi/Downloads/AGENT%20ROSY/run_desktop.py#L1-L260)
  - `#L20-L50`: `find_available_port()` dynamic TCP port discovery preventing port collision with stale dev server daemons.
  - `#L55-L95`: `wait_for_server_healthy()` dual verification ensuring both `/api/health` and `/widget` return HTTP 200 before launching Electron.
  - `#L118-L150`: `acquire_single_instance_lock()` Win32 Named Mutex (`Local\ROSY_DESKTOP_SINGLE_INSTANCE_MUTEX`) preventing multi-click collision.
  - `#L152-L175`: `cleanup_stale_electron_processes()` automatically terminating orphaned headless Electron processes.
  - `#L178-L260`: `main()` booting FastAPI daemon, launching Electron binary, and clean lifecycle shutdown with `os._exit(0)` ensuring 0 orphan background processes.
- [`desktop_electron/main.js`](file:///c:/Users/nikhi/Downloads/AGENT%20ROSY/desktop_electron/main.js#L1-L712)
  - `#L28-L75`: `isAppQuitting` flag & centralized `exitAppCompletely()` routine destroying tray icon, unregistering shortcuts, destroying all windows, and executing clean process termination.
  - `#L80-L105`: Single-instance lock enforcement (`app.requestSingleInstanceLock()`) with auto window focus on `second-instance`.
  - `#L120-L195`: Companion Window (`transparent: true`, `frame: false`, `skipTaskbar: true`, DWM `WS_THICKFRAME` preservation, right-click `context-menu` popout toggle).
  - `#L200-L285`: Dedicated Popout Side Menu with blur auto-close and guarded `on('close')` event handler preventing exit abortion.
  - `#L290-L335`: Settings Window with guarded `on('close')` event handler.
  - `#L340-L425`: `createTray()` creating Windows system tray icon with clean professional menu labels (Zero Emojis compliance), ampersand display fix, and unblockable exit callback.
  - `#L430-L540`: Clamped window movement and dynamic sizing within Win32 workArea bounds.
  - `#L620-L712`: IPC exit listener, Alt+D+Q global hotkey, and clean lifecycle shutdown.
- [`frontend/widget.html`](file:///c:/Users/nikhi/Downloads/AGENT%20ROSY/frontend/widget.html#L1-L1400)
  - `#L248-L253`: Grounded stable anchor (`idleBreathe = 0.0`) eliminating vertical floating/flying drift (Zero-Flying invariant).
  - `#L280-L290`: Enhanced dual-frequency water ripple displacement (`wave1 + 0.38 * wave2` * `0.024 * uRipple`).
  - `#L765-L775`: Camera distance anchor (`camDist = 4.15`) providing generous margin and zero edge clipping on all 5 petals at 400px.
  - `#L1220-L1280`: Smooth Pointer Capture window dragging with right-click mouse listeners.
  - `#L1295-L1325`: Right-click `contextmenu` and `e.button === 2` trigger opening the controls popout menu.
- [`frontend/menu.html`](file:///c:/Users/nikhi/Downloads/AGENT%20ROSY/frontend/menu.html#L1-L280)
  - `#L72-L80`: Sizing slider configured for `min="150" max="400" step="5" value="360"`.
- [`frontend/public/pcm-processor.js`](file:///c:/Users/nikhi/Downloads/AGENT%20ROSY/frontend/public/pcm-processor.js#L1-L50)
  - `#L9-L16`: AudioWorklet downsampler emitting 1024-sample (64ms) chunks to cut mic buffering latency by 50%.
- [`frontend/public/pcm-player.js`](file:///c:/Users/nikhi/Downloads/AGENT%20ROSY/frontend/public/pcm-player.js#L1-L145)
  - `#L90-L98`: 40ms lead-in anti-jitter buffer on speech onset and gap recovery, preventing audio underruns and broken voice.
- [`backend/tools/browser_tools.py`](file:///c:/Users/nikhi/Downloads/AGENT%20ROSY/backend/tools/browser_tools.py#L1-L2131)
  - `#L140-L190`: `BrowserManager.get_page()` with self-healing automated Playwright Chromium installation, `--test-type`, and `--disable-infobars`.
  - `#L420-L435`: `bring_browser_to_foreground()` with non-interference guard preventing focus stealing from user's parallel Chrome tabs.
  - `#L807-L885`: `browser_skip_ad()` 16x fast-forward ad bypass, non-anchor button clicking, and Google accounts redirect immunity.
  - `#L1085-L1150`: `browser_click()` with auto-routing for ad-skip requests and critical button permission guard.
- [`frontend/main.js`](file:///c:/Users/nikhi/Downloads/AGENT%20ROSY/frontend/main.js#L1-L940)
  - `#L455-L465`: Worklet PCM audio sender gated by `!isStandbyMode` so zero room audio leaks during standby.
  - `#L595-L670`: Local Standby Mode Lifecycle Engine with continuous `webkitSpeechRecognition` wake-phrase detector ("Hey Rosie", "Hey Rosy", "Wake up") and click-to-wake orb listener.
- [`backend/memory/base.py`](file:///c:/Users/nikhi/Downloads/AGENT%20ROSY/backend/memory/base.py#L1-L125)
  - `#L15-L45`: Typed Pydantic models: `UserProfileModel`, `UserFactModel`, and `SessionLogModel`.
  - `#L46-L120`: Abstract base contracts: `BaseSQLStore`, `BaseVectorStore`, and `BaseMemoryBank` guaranteeing desktop local-first and cloud synchronization decoupling.
- [`backend/memory/sql_store.py`](file:///c:/Users/nikhi/Downloads/AGENT%20ROSY/backend/memory/sql_store.py#L1-L400)
  - `#L40-L125`: SQLAlchemy 2.0 ORM Table Models: `UserProfile`, `UserFact`, and `SessionLog`.
  - `#L130-L200`: `RelationalSQLStore` async engine initialization with automated SQLite WAL/foreign keys and dynamic `DATABASE_URL` resolution (local SQLite vs cloud PostgreSQL/Supabase).
  - `#L201-L260`: `get_or_create_profile` & `update_profile` managing user identity and settings.
  - `#L261-L360`: Fact CRUD: `set_fact`, `get_fact`, `get_all_facts` with importance ordering, and `delete_fact` soft-deletion.
  - `#L361-L400`: `record_session` session logging and `close()` engine disposal.
- [`backend/memory/vector_store.py`](file:///c:/Users/nikhi/Downloads/AGENT%20ROSY/backend/memory/vector_store.py#L1-L230)
  - `#L30-L75`: `SemanticVectorStore` with persistent ChromaDB client, cosine space (`hnsw:space: cosine`), and embedded collection management.
  - `#L76-L150`: `add_memory`, `search_memories`, `delete_memory`, `count`, and user/category metadata isolation.
- [`backend/memory/memory_bank.py`](file:///c:/Users/nikhi/Downloads/AGENT%20ROSY/backend/memory/memory_bank.py#L1-L300)
  - `#L40-L120`: `DISTILLATION_SYSTEM_PROMPT` structured JSON schema.
  - `#L121-L202`: `distill_session` committing profile updates, structured facts, and vector learnings across tiers.
  - `#L203-L228`: `_run_llm_distillation` using Gemini 2.5 Flash with structured output.
  - `#L230-L298`: `_run_heuristic_distillation` deterministic offline regex fallback for 100% offline reliability.
- [`backend/memory/memory_manager.py`](file:///c:/Users/nikhi/Downloads/AGENT%20ROSY/backend/memory/memory_manager.py#L1-L260)
  - `#L45-L95`: `build_turn1_context` Markdown cross-session truth synthesizer for Turn-1 prompt injection.
  - `#L96-L150`: `recall_user_memory` querying profile, structured facts, and semantic vector memories.
  - `#L151-L195`: `save_user_memory` dual-write tool for SQL facts and Chroma vector embeddings.
  - `#L196-L215`: `trigger_background_distillation` non-blocking post-session task dispatcher.
- [`tests/test_memory_sql.py`](file:///c:/Users/nikhi/Downloads/AGENT%20ROSY/tests/test_memory_sql.py#L1-L159)
  - `#L15-L50`: Schema initialization, SQLite WAL mode, and profile lifecycle tests.
  - `#L51-L125`: Facts CRUD, importance ranking, category filtering, and soft-deletion tests.
  - `#L126-L159`: Session log lifecycle and summary updates test suite.
- [`tests/test_memory_vector.py`](file:///c:/Users/nikhi/Downloads/AGENT%20ROSY/tests/test_memory_vector.py#L1-L125)
  - `#L20-L55`: Vector store initialization and memory upsert.
  - `#L56-L95`: Semantic similarity search, cosine score conversion, and threshold filtering.
  - `#L96-L125`: User isolation and deletion tests.
- [`tests/test_memory_bank.py`](file:///c:/Users/nikhi/Downloads/AGENT%20ROSY/tests/test_memory_bank.py#L1-L150)
  - `#L25-L60`: Turn-threshold safety guardrail tests (< 2 turns skipped).
  - `#L61-L140`: Heuristic distillation and cross-tier persistence tests.
- [`tests/test_memory_manager.py`](file:///c:/Users/nikhi/Downloads/AGENT%20ROSY/tests/test_memory_manager.py#L1-L115)
  - `#L25-L75`: Turn-1 Markdown context injection and live tool tests (`recall_user_memory`, `save_user_memory`).
  - `#L76-L115`: Non-blocking background distillation task dispatch.
- [`tests/test_memory_live_integration.py`](file:///c:/Users/nikhi/Downloads/AGENT%20ROSY/tests/test_memory_live_integration.py#L1-L195)
  - `#L45-L80`: DDAE voice memory intent detection tests (`save_memory`, `recall_memory`).
  - `#L81-L155`: End-to-end multi-session lifecycle: Session 1 saves + distillation $\rightarrow$ Session 2 Turn-1 injection + recall.
  - `#L156-L195`: Multi-factor semantic retrieval testing alternative phrasing.
- [`backend/agent/rosy_agent.py`](file:///c:/Users/nikhi/Downloads/AGENT%20ROSY/backend/agent/rosy_agent.py#L1-L255)
  - `#L53-L93`: Non-blocking tool wrappers for all Playwright browser tools and native desktop tools with `types.Behavior.NON_BLOCKING`.
  - `#L94-L165`: `_run_tool_in_background` and Non-blocking `fast_tool_callback` executing heavy tools asynchronously, returning instant $<1\text{ms}$ status acknowledgments, and preventing live audio stream freezes.
- [`backend/security/permission_guard.py`](file:///c:/Users/nikhi/Downloads/AGENT%20ROSY/backend/security/permission_guard.py#L1-L225)
  - `#L15-L27`: `CRITICAL_BUTTON_KEYWORDS` guarding purchases, deletions, checkouts, and `SENSITIVE_DESKTOP_APPS`.
  - `#L68-L135`: `request_permission` dispatching visual UI cards and emitting `permission_required` to `action_events` for instant verbal confirmation prompting.
  - `#L160-L205`: `resolve_by_voice` multi-lingual verbal approval/denial resolution ("Yes proceed", "Cancel", "Sare", "Vaddu").
- [`backend/tools/browser_tools.py`](file:///c:/Users/nikhi/Downloads/AGENT%20ROSY/backend/tools/browser_tools.py#L1-L2066)
  - `#L55-L215`: `BrowserManager` with 1280x850 desktop viewport, dedicated Windows `ProactorEventLoop` worker thread, multi-tab auto-tracking via `context.on("page")`, `document.visibilityState` active-tab tracking, `get_all_tabs()`, `switch_tab(target)`, and `close_tab(index)`.
  - `#L240-L380`: `browser_search` and `browser_navigate` running via `browser_mgr.run(_impl())` with full DOM paint completion (`wait_for_load_state('load')`), genuine Google Chrome window launch, and title-specific foreground popping.
  - `#L578-L670`: `browser_play_youtube(query)` navigating to YouTube search results, auto-clicking top video match, starting physical playback, bringing window to front, and streaming live vision.
  - `#L671-L740`: `browser_search_youtube(query)` displaying YouTube results list without auto-playing, and `browser_click_youtube_video(index)` clicking videos by 1-based index (1st, 2nd, 3rd) on the active YouTube page.
  - `#L741-L790`: `browser_go_home()` navigating directly to the website root URL or Chrome homepage without clicking on random video thumbnails or cards.
  - `#L791-L975`: Infallible Token Bag-of-Words, Sticky Header Clearance & Anchor Resolver: auto-dismisses overlays, resolves parent `<a>` anchors and `href`, provides semantic e-commerce boost, and computes exact hardware coordinates $(cx, cy)$.
  - `#L976-L1005`: Strictly Coordinate-Based `browser_click` drawing neon feedback ring and firing single hardware mouse click via Playwright CDP `page.mouse.move()` + `page.mouse.click()`.
  - `#L1035-L1085`: Multi-tab tracking detecting newly opened product tabs (`target="_blank"`) with dynamic 1.2s polling.
  - `#L1086-L1115`: Infallible Direct Navigation Fallback: if physical coordinate click is swallowed by e-commerce single-page apps, executes deterministic `page.goto(target_href)`.
  - `#L1200-L1280`: Natural Dynamic `browser_scroll(direction, amount)` calibrated to 220px default, 3 micro-step mouse wheel increments, top/bottom support, and 0 PageDown jump.
  - `#L1360-L1435`: `browser_read_page(focus)` structured DOM reader for Gmail (extracting sender, subject, snippet) and general web pages.
- [`backend/tools/desktop_tools.py`](file:///c:/Users/nikhi/Downloads/AGENT%20ROSY/backend/tools/desktop_tools.py#L1-L1393)
  - `#L130-L140`: `COMMON_WEBSITES` including Gmail, YouTube, Flipkart, Amazon, Wikipedia.
  - `#L570-L680`: `normalize_calc_expression` handling exact mathematical evaluation including square roots ($5\sqrt{3} \approx 8.660254$), powers, and standard arithmetic, clipboard paste insertion into Windows Calculator, and zero-garble equation adherence.
  - `#L681-L745`: `generate_structured_essay` structuring essays and notes with clean, professional side headings (`--- INTRODUCTION ---`, `--- KEY MILESTONES ---`, `--- VISION & LEGACY ---`).
  - `#L746-L920`: `desktop_type_text` handling Calculator exact paste, fresh Notepad document creation with `Ctrl+N` and unique files in `%TEMP%\rosy_docs\`, and native Microsoft Word (`winword.exe`) mode.
  - `#L1080-L1100`: Standby, Wake Intent, and Home Page parsing in `detect_desktop_actuation`.
  - `#L1210-L1345`: `detect_desktop_actuation` parsing YouTube search without auto-play, ordinal video selection (`click_yt_index`), Gmail inbox reading, YouTube media playback, dynamic scroll amounts (120px "a little", 400px "more", top/bottom), coordinate clicks, multi-tab switching, window closing, calculator math, essay writing, and native desktop app launches.
- [`frontend/index.html`](file:///c:/Users/nikhi/Downloads/AGENT%20ROSY/frontend/index.html#L1-L276)
  - `#L82-L130`: Dual sliding tab navigation bar (`#tabComputerUse` vs `#tabVisualEffects`) with animated sliding pill (`#deckTabPill`), Computer Use viewport snapshot card (`#browserPreview`), and live status badge.
  - `#L132-L185`: Visual Perception Deck (`#visualStreamSection`) with camera/screen share toggles, preview box, and snapshot controls.
- [`frontend/main.js`](file:///c:/Users/nikhi/Downloads/AGENT%20ROSY/frontend/main.js#L1-L865)
  - `#L35-L95`: UI element references and `switchDeckTab(tab)` for sliding pill transition.
  - `#L225-L245`: Auto-switching to Visual Stream on camera/screen start.
  - `#L480-L515`: `browser_viewport` frame ingestion with auto-switch to Computer Use deck.
- [`backend/agent/persona.py`](file:///c:/Users/nikhi/Downloads/AGENT%20ROSY/backend/agent/persona.py#L1-L175)
  - `#L6-L58`: `ROSY_INSTRUCTION` core directives: Strict Grounding & Anti-Hallucination Guardrails, prohibition on unprompted assumptions or time searches, direct clarifying questions for incomplete speech, ban on self-harassment/apologetic rambling, YouTube instant playback, and zero pretending.
- [`tests/test_desktop_and_status.py`](file:///c:/Users/nikhi/Downloads/AGENT%20ROSY/tests/test_desktop_and_status.py#L1-L386)
  - `#L15-L135`: Intent detection, Gmail inbox reading, dynamic scroll amounts, YouTube play parsing, and commercial/desktop speech normalization test suite.
  - `#L140-L205`: Physical app launch, debounce/deduplication, and structured essay writing tests.
  - `#L206-L235`: DDAE actuation symbols contract test verifying all 18 actuation tools are imported and callable in `main.py`.
  - `#L236-L285`: Codebase-wide AST symbol-table verification ensuring 0 undefined global variables exist across `backend/`.
  - `#L286-L325`: Dynamic import & symbol existence verification (`test_all_imports_and_symbols_resolve_cleanly`) across all repository modules.
  - `#L326-L358`: Grounding & anti-hallucination guardrail tests (`test_grounding_and_anti_hallucination_guardrails`) blocking blank/filler queries from invoking search or computer use.
  - `#L359-L386`: Dynamic contextual greeting test (`test_dynamic_contextual_greeting_engine`) verifying time-awareness, reconnect detection, and consecutive rotation.
- [`frontend/main.js`](file:///c:/Users/nikhi/Downloads/AGENT%20ROSY/frontend/main.js#L1-L810)
  - `#L550-L595`: `appendTranscript` with turn deduplication guard (`lastFinishedText`) preventing duplicate speech bubbles in real-time UI.
- [`backend/agent/rosy_agent.py`](file:///c:/Users/nikhi/Downloads/AGENT%20ROSY/backend/agent/rosy_agent.py#L1-L142)
  - `#L24-L25`: `LIVE_MODEL` (`gemini-3.1-flash-live-preview`) and `LIVE_VOICE` (`Aoede`).
  - `#L29`: `action_events` queue for live UI telemetry.
  - `#L32-L46`: `non_blocking_browser_tools` and `non_blocking_desktop_tools` wrapping computer use tools with `behavior=types.Behavior.NON_BLOCKING` and `response_scheduling=WHEN_IDLE`.
  - `#L60-L85`: `fast_tool_callback` non-blocking tool interceptor.
  - `#L86-L119`: `after_tool_callback` and `on_tool_error_callback` for live status lifecycle.
  - `#L121-L142`: `root_agent` ADK Agent initialization.
- [`backend/tools/browser_tools.py`](file:///c:/Users/nikhi/Downloads/AGENT%20ROSY/backend/tools/browser_tools.py#L1-L745)
  - `#L22-L42`: `register_vision_injector` & `capture_and_inject_viewport` automatic vision feedback loop.
  - `#L50-L140`: `BrowserManager` singleton with `warmup()` and CDP connection to genuine Google Chrome on dedicated port 9333 with `--remote-allow-origins=*` and `--new-window`.
  - `#L170-L190`: `bring_browser_to_foreground()` popping Chrome to foreground on current virtual desktop (`cloaked == 0`).
  - `#L196-L297`: `browser_search(query, engine)` pure authentic browser search via live Chromium DOM extraction and vision pipe.
  - `#L298-L345`: `browser_navigate(url)` opening URLs with foreground window popping and vision feedback.
- [`backend/tools/system_tools.py`](file:///c:/Users/nikhi/Downloads/AGENT%20ROSY/backend/tools/system_tools.py#L1-L50)
  - `#L5-L9`: `get_current_time()` formatted time string.
  - `#L10-L26`: `calculate(expression)` safe arithmetic evaluator.
  - `#L28-L50`: `get_battery_status()` genuine hardware battery percentage, power plugged state, and remaining life reader.
- [`backend/tools/desktop_tools.py`](file:///c:/Users/nikhi/Downloads/AGENT%20ROSY/backend/tools/desktop_tools.py#L1-L880)
  - `#L18-L50`: `COMMON_APPS` and `COMMON_WEBSITES` Windows application & web destination registries.
  - `#L51-L68`: `ensure_interactive_desktop()` attaching thread to `WinSta0\Default`.
  - `#L70-L135`: `launch_on_default_desktop(cmd)` creating GUI processes directly on user's interactive desktop.
  - `#L182-L265`: `bring_app_to_foreground(app_name, target_pid, specific_title)` with cloaked check (`cloaked.value == 0`), user-tab exclusion, and Alt-Tab popup motion.
  - `#L295-L465`: `desktop_open_app(app_name)` with async app lock, atomic debounce, window polling, deduplication, and Default desktop dispatch.
  - `#L466-L530`: `desktop_close_app(app_name, close_all)` Win32 `WM_CLOSE` window closer.
  - `#L532-L570`: `set_windows_clipboard_text(text)` native Win32 clipboard setter in <1ms.
  - `#L572-L730`: `desktop_type_text(app_name, text)` & `desktop_press_key(app_name, key)` typing numbers/equations into Calculator or essay/notes into Notepad via native Win32 clipboard & virtual keys.
  - `#L732-L880`: `detect_desktop_actuation(user_lower)` deterministic regex intent extractor handling combined open+type commands, acoustic normalizations, commercial search, and app control.
- [`backend/security/permission_guard.py`](file:///c:/Users/nikhi/Downloads/AGENT%20ROSY/backend/security/permission_guard.py#L1-L195)
  - `#L15-L26`: `CRITICAL_BUTTON_KEYWORDS` and `SENSITIVE_DESKTOP_APPS` lists.
  - `#L28-L70`: `PermissionRequest` and `PermissionGuard` singleton class.
  - `#L71-L125`: `request_permission()` non-blocking future dispatcher with timeout auto-termination.
  - `#L126-L195`: `resolve_permission()`, `resolve_by_voice()`, and `_notify_resolved()` multi-modal resolution.
- [`tests/test_live_handshake_resilience.py`](file:///c:/Users/nikhi/Downloads/AGENT%20ROSY/tests/test_live_handshake_resilience.py#L1-L30)
  - `#L1-L30`: Unit & integration tests verifying opening handshake timeout configuration ($\ge 30\text{s}$) across `websockets.asyncio` and `websockets.client` to eliminate handshake timeout drops.
- [`tests/test_permission_flow.py`](file:///c:/Users/nikhi/Downloads/AGENT%20ROSY/tests/test_permission_flow.py#L1-L135)
  - `#L1-L135`: Multi-modal test suite verifying voice approval, voice denial, UI click resolution, administrative app gating, and countdown timeout auto-termination.
- [`tests/test_desktop_and_status.py`](file:///c:/Users/nikhi/Downloads/AGENT%20ROSY/tests/test_desktop_and_status.py#L1-L271)
  - `#L15-L80`: Intent detection and commercial/desktop speech normalization test suite.
  - `#L85-L160`: Physical app launch, debounce/deduplication, and structured essay writing tests.
  - `#L165-L215`: DDAE actuation symbols contract test verifying all actuation tools are imported and callable in `main.py`.
  - `#L216-L260`: Codebase-wide AST symbol-table verification ensuring 0 undefined global variables exist across `backend/`.
- [`tests/test_browser_live.py`](file:///c:/Users/nikhi/Downloads/AGENT%20ROSY/tests/test_browser_live.py#L1-L86)
  - `#L15-L86`: End-to-end computer use test suite covering search, navigation, coordinate clicks, key presses, history, and teardown.
- [`frontend/main.js`](file:///c:/Users/nikhi/Downloads/AGENT%20ROSY/frontend/main.js#L1-L650)
  - `#L552-L615`: Enhanced `appendActionLog` displaying real-time task progress sub-messages (`opening_window`, `navigating`, `loading`, `completed`).
- [`backend/main.py`](file:///c:/Users/nikhi/Downloads/AGENT%20ROSY/backend/main.py#L1-L324)
  - `#L39-L55`: `get_run_config` full-duplex bidi run configuration with `language_codes=["en-US", "te-IN"]`.
  - `#L80-L100`: `/ws` WebSocket endpoint with background `browser_mgr.warmup()`.
  - `#L225-L255`: Deterministic Desktop Actuation Engine (DDAE) dispatching physical browser search, native desktop app launches, and auto-focus re-assertion on user speech.
- [`frontend/public/pcm-processor.js`](file:///c:/Users/nikhi/Downloads/AGENT%20ROSY/frontend/public/pcm-processor.js#L1-L41)
  - `#L9-L39`: `PCMProcessor.process()` downsampling audio to 16kHz PCM chunks.
- [`frontend/public/pcm-player.js`](file:///c:/Users/nikhi/Downloads/AGENT%20ROSY/frontend/public/pcm-player.js#L1-L85)
  - `#L24-L59`: `PCMPlayer.feed()` scheduling 24kHz audio buffers on audio timeline.
  - `#L64-L77`: `PCMPlayer.interrupt()` instant barge-in purge (<5ms).
- [`frontend/companion.js`](file:///c:/Users/nikhi/Downloads/AGENT%20ROSY/frontend/companion.js#L1-L260)
  - `#L25-L65`: `initFogParticles()` 24-cluster atmospheric volumetric fog particle bed beneath the orb.
  - `#L70-L150`: `render()` master kinetic loop with dynamic sine-wave breathing, DPR scaling, and Web Audio RMS energy analysis.
  - `#L151-L200`: `renderFogBed()` rendering screen-blended feathered Gaussian mist particles.
  - `#L201-L235`: `renderAcousticRings()` voice-reactive frequency shockwave ripples.
  - `#L236-L260`: `renderCelestialAura()` and `renderSphericalCore()` sky-cyan radiant plasma core (`#38BDF8`).
- [`frontend/widget.html`](file:///c:/Users/nikhi/Downloads/AGENT%20ROSY/frontend/widget.html#L1-L1375)
  - `#L78-L92`: Pure 3D rose blossom container (dock removed per design); dynamic overhead & underneath glassy conversation bubble (`#messagePopup`).
  - `#L80-L150`: Pointer Capture Delta Tracking dragging engine (`setPointerCapture(e.pointerId)` on `#roseContainer` and `#companionCanvas`).
  - `#L155-L850`: WebGL2 3D Crystal Rose procedural shader (locked top-down view, 2 bottom petals, Living Water Ripple sinusoidal normal distortion, Smooth vs Hard surface frost, and adaptive natural rose studio lighting).
  - `#L855-L1375`: WebSocket bridge, audio visualizer, dynamic overhead screen-aware speech bubble, and Electron API bridge calls.
- [`frontend/menu.html`](file:///c:/Users/nikhi/Downloads/AGENT%20ROSY/frontend/menu.html#L1-L290)
  - `#L15-L60`: Dedicated popout window layout with deep obsidian glass card (`rgba(11, 17, 32, 0.96)`) and glowing cyan border (`#38bdf8`).
  - `#L65-L135`: Controls UI: surface frost toggle (Smooth vs Hard), zero-flicker size slider (150px–400px), 8 authentic rose palettes (Red, Black, Blue, Pink, White, Gold, Emerald, Violet), prominent Terminate ROSY button, and zero emojis.
  - `#L140-L290`: Electron API bridge event dispatcher, auto-close menu triggers, and status synchronization.
- [`backend/desktop/system_tray.py`](file:///c:/Users/nikhi/Downloads/AGENT%20ROSY/backend/desktop/system_tray.py#L1-L95)
  - `#L15-L35`: `create_tray_icon_image()` dynamic high-resolution sky-cyan PIL tray icon generator.
  - `#L36-L95`: `SystemTrayService` running Pystray menu on a background thread with clean text controls (zero emojis).
- [`backend/desktop/hotkeys.py`](file:///c:/Users/nikhi/Downloads/AGENT%20ROSY/backend/desktop/hotkeys.py#L1-L85)
  - `#L20-L85`: `GlobalHotkeyService` Win32 `RegisterHotKey` listener for `Alt + Space` (`MOD_ALT | MOD_NOREPEAT`, `VK_SPACE`) on a dedicated thread.
- [`backend/tools/productivity_tools.py`](file:///c:/Users/nikhi/Downloads/AGENT%20ROSY/backend/tools/productivity_tools.py#L1-L357)
  - `#L20-L60`: Persistent SQLite connection and schema migration for `tasks`, `calendar_events`, and `emails`.
  - `#L65-L165`: To-Do Suite (`todo_add_task`, `todo_list_tasks`, `todo_complete_task`, `todo_delete_task`).
  - `#L170-L260`: Google Calendar Suite (`calendar_list_events`, `calendar_create_event`, `calendar_check_availability`).
  - `#L265-L355`: Gmail Suite (`gmail_read_inbox`, `gmail_search_emails`, `gmail_draft_email`, `gmail_send_email`).
- [`backend/tools/subregion_ocr.py`](file:///c:/Users/nikhi/Downloads/AGENT%20ROSY/backend/tools/subregion_ocr.py#L1-L230)
  - `#L22-L80`: `crop_and_enhance_subregion` with 2.0x–4.0x Lanczos supersampling & contrast enhancement.
  - `#L85-L125`: `parse_price_grid_heuristic` multi-column e-commerce currency localization ($1,199.00, discounts, ratings).
  - `#L130-L225`: `browser_subregion_zoom_ocr` async Playwright viewport/element crop & Gemini multimodal vision parsing.
- [`backend/actuation/sandbox_browser.py`](file:///c:/Users/nikhi/Downloads/AGENT%20ROSY/backend/actuation/sandbox_browser.py#L1-L135)
  - `#L20-L40`: `BrowserSandboxSession` container endpoints (CDP 9222, noVNC 6080, WebRTC).
  - `#L45-L130`: `CloudBrowserSandboxManager` provisioning ephemeral multi-tenant sandboxes & Playwright CDP connection.
- [`run_desktop.py`](file:///c:/Users/nikhi/Downloads/AGENT%20ROSY/run_desktop.py#L1-L260)
  - `#L20-L50`: `find_available_port()` dynamic TCP port discovery preventing port collision with stale dev server daemons.
  - `#L55-L95`: `wait_for_server_healthy()` dual verification ensuring both `/api/health` and `/widget` return HTTP 200 before launching Electron.
  - `#L118-L150`: `acquire_single_instance_lock()` Win32 Named Mutex (`Local\ROSY_DESKTOP_SINGLE_INSTANCE_MUTEX`) preventing multi-click collision.
  - `#L152-L175`: `cleanup_stale_electron_processes()` automatically terminating orphaned headless Electron processes.
  - `#L178-L260`: `main()` booting FastAPI daemon, launching Electron binary, and clean lifecycle shutdown with `os._exit(0)` ensuring 0 orphan background processes.
- [`desktop_electron/main.js`](file:///c:/Users/nikhi/Downloads/AGENT%20ROSY/desktop_electron/main.js#L1-L712)
  - `#L28-L75`: `isAppQuitting` flag & centralized `exitAppCompletely()` routine destroying tray icon, unregistering shortcuts, destroying all windows, and executing clean process termination.
  - `#L80-L105`: Single-instance lock enforcement (`app.requestSingleInstanceLock()`) with auto window focus on `second-instance`.
  - `#L120-L195`: Companion Window (`transparent: true`, `frame: false`, `skipTaskbar: true`, DWM `WS_THICKFRAME` preservation, right-click `context-menu` popout toggle).
  - `#L200-L285`: Dedicated Popout Side Menu with blur auto-close and guarded `on('close')` event handler preventing exit abortion.
  - `#L290-L335`: Settings Window with guarded `on('close')` event handler.
  - `#L340-L425`: `createTray()` creating Windows system tray icon with clean professional menu labels (Zero Emojis compliance), ampersand display fix, and unblockable exit callback.
  - `#L430-L540`: Clamped window movement and dynamic sizing within Win32 workArea bounds.
  - `#L620-L712`: IPC exit listener, Alt+D+Q global hotkey, and clean lifecycle shutdown.
- [`frontend/widget.html`](file:///c:/Users/nikhi/Downloads/AGENT%20ROSY/frontend/widget.html#L1-L1400)
  - `#L248-L253`: Grounded stable anchor (`idleBreathe = 0.0`) eliminating vertical floating/flying drift (Zero-Flying invariant).
  - `#L280-L290`: Enhanced dual-frequency water ripple displacement (`wave1 + 0.38 * wave2` * `0.024 * uRipple`).
  - `#L765-L775`: Camera distance anchor (`camDist = 4.15`) providing generous margin and zero edge clipping on all 5 petals at 400px.
  - `#L1220-L1280`: Smooth Pointer Capture window dragging with right-click mouse listeners.
  - `#L1295-L1325`: Right-click `contextmenu` and `e.button === 2` trigger opening the controls popout menu.
- [`frontend/menu.html`](file:///c:/Users/nikhi/Downloads/AGENT%20ROSY/frontend/menu.html#L1-L280)
  - `#L72-L80`: Sizing slider configured for `min="150" max="400" step="5" value="360"`.
- [`frontend/public/pcm-processor.js`](file:///c:/Users/nikhi/Downloads/AGENT%20ROSY/frontend/public/pcm-processor.js#L1-L50)
  - `#L9-L16`: AudioWorklet downsampler emitting 1024-sample (64ms) chunks to cut mic buffering latency by 50%.
- [`frontend/public/pcm-player.js`](file:///c:/Users/nikhi/Downloads/AGENT%20ROSY/frontend/public/pcm-player.js#L1-L145)
  - `#L90-L98`: 40ms lead-in anti-jitter buffer on speech onset and gap recovery, preventing audio underruns and broken voice.
- [`backend/tools/browser_tools.py`](file:///c:/Users/nikhi/Downloads/AGENT%20ROSY/backend/tools/browser_tools.py#L1-L2131)
  - `#L140-L190`: `BrowserManager.get_page()` with self-healing automated Playwright Chromium installation, `--test-type`, and `--disable-infobars`.
  - `#L420-L435`: `bring_browser_to_foreground()` with non-interference guard preventing focus stealing from user's parallel Chrome tabs.
  - `#L807-L885`: `browser_skip_ad()` 16x fast-forward ad bypass, non-anchor button clicking, and Google accounts redirect immunity.
  - `#L1085-L1150`: `browser_click()` with auto-routing for ad-skip requests and critical button permission guard.
- [`scripts/build_desktop_exe.py`](file:///c:/Users/nikhi/Downloads/AGENT%20ROSY/scripts/build_desktop_exe.py#L1-L179)
  - `#L18-L55`: `ensure_icon_exists()` multi-resolution `.ico` icon builder (16x16 to 256x256).
  - `#L67-L179`: `build_exe()` automated PyInstaller compilation pipeline producing standalone `dist/ROSY/ROSY.exe`.
- [`docs/PRODUCTION_QUALITY_AUDIT.md`](file:///c:/Users/nikhi/Downloads/AGENT%20ROSY/docs/PRODUCTION_QUALITY_AUDIT.md#L1-L350)
  - `#L25-L60`: Executive Evaluator Summary & C+ Readiness Rating.
  - `#L62-L185`: Strict Code Volume Audit & Deep Dives (Why 800–2,000 lines/file is an anti-pattern and how to deconstruct God Files).
  - `#L186-L235`: Comprehensive Inventory of Unnecessary Things (35+ test scripts, 464MB binaries, root dumps, overfitted DDAE regexes).
  - `#L236-L290`: Complete Inventory of Necessary Gaps (Missing `.gitignore`, omitted dependencies, unsafe `eval`, Playwright auto-install).
  - `#L291-L330`: Desktop Widget Tech Stack Decisions (Electron DirectComposition canonical standard, PyWebView deprecation, WebGL2 shader retention).
  - `#L331-L350`: 5-Phase Step-by-Step Production Roadmap & Quality Gate Checklist.
- [`docs/DECISIONS.md`](file:///c:/Users/nikhi/Downloads/AGENT%20ROSY/docs/DECISIONS.md#L1-L320)
  - `#L256-L280`: ADR-020 (WinForms DWM Alpha Transparency, Pre-Environment Configuration & Standalone PyInstaller Packaging).
  - `#L281-L299`: ADR-021 (Pointer-Capture Delta Tracking Drag Engine & Decoupled External Popout Controls Menu).
  - `#L300-L320`: ADR-022 (Chrome Sandbox Flag Enforcement, Personal Tab Isolation, and Dual-Engine Window Movement).
- [`docs/TASKS.md`](file:///c:/Users/nikhi/Downloads/AGENT%20ROSY/docs/TASKS.md#L1-L123)
  - `#L96-L123`: Phase 5 Desktop Transformation & Modular Companion Widget (Completed & Verified).
- [`docs/TROUBLESHOOTING.md`](file:///c:/Users/nikhi/Downloads/AGENT%20ROSY/docs/TROUBLESHOOTING.md#L1-L360)
  - `#L136-L165`: Incident: PyWebView Solid Charcoal Background Box (`#202020`) in Windows Dark Mode.
  - `#L166-L185`: Incident: `#00000000 is not a valid hex triplet color` Crash on Startup.
  - `#L186-L205`: Incident: Window Un-Draggable & Mouse Capture Dropping in Edge Chromium.
  - `#L206-L224`: Incident: Side Controls Menu Cut Off / Clipped at Display Edge.
  - `#L225-L245`: Incident: Chrome `--no-sandbox` Security Warning Banner & Parallel Browser Focus Disruption.
  - `#L246-L265`: Incident: WinForms TransparencyKey Click-Through ("Refresh" Button) & Side Menu Routing.
  - `#L337-L358`: Incident: Cursor Drag-Lock Selection, "Not-Allowed" Drop Cursor, and Trackpad Two-Finger Rapid Menu Flashing.
- [`docs/SPEC.md`](file:///c:/Users/nikhi/Downloads/AGENT%20ROSY/docs/SPEC.md#L1-L84)
  - `#L48-L84`: Section 4 Desktop Client & Multi-Window Architecture.
- [`docs/MEMORY.md`](file:///c:/Users/nikhi/Downloads/AGENT%20ROSY/docs/MEMORY.md#L1-L120)
  - `#L104-L120`: Phase 5 Post-Mortems 6–9 (WinForms STA UI-thread invariant, Pointer capture vs Win32, Screen edge collision, ChromaDB rust fallback).
- [`tests/test_desktop_transformation.py`](file:///c:/Users/nikhi/Downloads/AGENT%20ROSY/tests/test_desktop_transformation.py#L1-L180)
  - `#L15-L30`: DesktopAppManager specs & DesktopApi clamping tests.
  - `#L31-L45`: System tray zero-emojis compliance test.
  - `#L46-L75`: Companion canvas & AnalyserNode contract verification.
  - `#L76-L88`: Widget side menu zero-emojis compliance test.
  - `#L89-L95`: FastAPI `/widget` endpoint verification.
  - `#L150-L180`: Anti-stub wiring and bidirectional state synchronization test contract.
- [`frontend/main.js`](file:///c:/Users/nikhi/Downloads/AGENT%20ROSY/frontend/main.js#L1-L640)
  - `#L56-L66`: Mouse tracking listener for in-browser tab cursor overlay.
  - `#L485-L505`: `handleStandbyChange()` managing Standby UI state and Orb visual transitions.
  - `#L550-L585`: `appendActionLog()` with dynamic status badge updates (`executing` -> `completed`).
  - `#L132-L177`: `startVideo()` and `stopVideo()`.
  - `#L250-L330`: `captureAndSendFrame()` with 1920px screen capture, 0.88-0.92 quality, and high-visibility cursor arrow overlay.
  - `#L335-L440`: `connectSession()` Web Audio + WebSocket initialization.
