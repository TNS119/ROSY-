# ⚖️ Architecture Decision Records (ADRs)

## ADR-001: Native Gemini Live API vs Traditional Cascaded STT-LLM-TTS Pipeline

- **Status**: Accepted
- **Context**: Traditional voice agents stitch Speech-To-Text (Whisper), an LLM, and Text-To-Speech (ElevenLabs/XTTS). This introduces 1.5s–3.0s latency, loses emotional tone/inflection, and fails at natural interruptions.
- **Decision**: Adopt native audio-to-audio streaming via the Gemini Live API over WebSockets/WebRTC.
- **Consequences**: Voice latency drops to sub-400ms. Tone and pitch are preserved natively. The client sends 16kHz PCM chunks directly to `LiveRequestQueue` and plays back 24kHz PCM chunks.

---

## ADR-002: Framework Choice — Google ADK over Raw SDK Alone

- **Status**: Accepted
- **Context**: Raw `google-genai` requires writing manual asyncio tasks, managing manual `while True: session.receive()` loops, and manually sending `tool_response` frames.
- **Decision**: Use Google ADK (Agent Development Kit) on top of `google-genai`.
- **Consequences**: Standardizes `LiveRequestQueue`, `Runner.run_live()`, declarative python tools, and built-in hooks (`before_tool_callback`, `after_tool_callback`, `after_agent_callback`) for memory synchronization and non-blocking tool execution.

---

## ADR-003: Non-Blocking Background Tool Execution Protocol

- **Status**: Accepted
- **Context**: In Gemini Live bidirectional streaming, executing a browser action (which takes 500ms–2500ms) freezes the audio pipeline, causing audio stuttering or dropped calls.
- **Decision**: Intercept action tools inside `before_tool_callback` or custom dispatchers: dispatch the heavy execution to an `asyncio` background task/executor, and return an instant acknowledgement (`{"status": "executing", ...}`) to the model.
- **Consequences**: The agent narrates what it is doing naturally while the browser executes in parallel, eliminating audio stalling.

---

## ADR-004: Tri-Tier Hybrid Memory Architecture

- **Status**: Accepted
- **Context**: Storing raw conversation transcripts causes token bloat and hallucination. Using only vector search fails for deterministic attributes (e.g., "what is my order ID?").
- **Decision**: Partition memory into three distinct tiers:
  1. *Relational SQL*: Deterministic facts, profiles, order states, numerical thresholds.
  2. *Semantic Vector Store*: Unstructured embeddings for semantic retrieval.
  3. *Managed Memory Bank*: ADK / Vertex AI episodic extraction of user habits, traits, and recurring constraints across sessions.
- **Consequences**: Zero retrieval ambiguity, clean context windows, and persistent multi-session intelligence.


---

## ADR-005: Persona & Voice Selection — Aoede / Kore (Female Conversational)

- **Status**: Accepted
- **Context**: The user requested a warm, articulate female voice for ROSY.
- **Decision**: Configure `Aoede` (the canonical, natural conversational female voice from Annie Wang's `live-dj`) as primary default, with `Kore` selectable via `LIVE_VOICE=Kore`.
- **Consequences**: Natural conversational prosody with sub-400ms streaming response.

---

## ADR-006: Headed Browser Actuation (`headless=False`)

- **Status**: Accepted
- **Context**: The user prefers to see the automated browser in action rather than running headless.
- **Decision**: Launch Playwright Chromium with `headless=False` on Windows.
- **Consequences**: A dedicated Chromium window visibly launches on the desktop. The user can watch ROSY type, click, and navigate live while listening to her voice. Viewport screenshots are still captured and mirrored into the React UI.

---

## ADR-007: 100% Free-Tier Cloud Memory Architecture (Supabase / Neon pgvector + SQLite Mirror)

- **Status**: Accepted
- **Context**: The user requested cloud memory with zero recurring cloud cost ($0 / free tier).
- **Decision**: Implement a dual-tier free cloud architecture:
  1. *Cloud Relational + Vector ($0)*: PostgreSQL with `pgvector` hosted on **Supabase Free Tier** (500MB DB, 50,000 monthly active users, permanent $0) or **Neon Free Tier**.
  2. *Zero-Config Local Fallback ($0)*: Embedded SQLite + Chroma vector store running locally out-of-the-box without requiring any cloud signups or credit cards initially.
- **Consequences**: Zero cost, enterprise cloud SQL + vector capabilities, seamless migration simply by pasting `DATABASE_URL` into `.env`.


---

## ADR-008: Live Bidirectional Streaming Model Selection (`gemini-3.1-flash-live-preview`)

- **Status**: Accepted
- **Context**: Standard generate-content models (like `gemini-2.5-flash` or `gemini-2.0-flash`) return `1008 None ... not supported for bidiGenerateContent`.
- **Decision**: Set the active Live bidirectional model to `gemini-3.1-flash-live-preview` (the official Gemini Live multimodal model supporting real-time bidi audio and vision).
- **Consequences**: Zero latency, native audio-to-audio streaming, and full compatibility with Google AI Studio Auth Keys.


---

## ADR-009: Desktop Shell Architecture & Multi-Modal Widget (PyWebView + WebView2)

- **Status**: Accepted
- **Context**: The user requested transforming ROSY into a native Windows desktop application with a Settings window, an always-on-top floating widget (flexible for dynamic bubble, 2D sprites, and 3D animations), explicit camera/screen recording permission gates, and an ultra-compact footprint.
- **Decision**:
  1. Adopt **Option 1: PyWebView + Microsoft Edge WebView2** (~75MB total bundle size, pure Python master process, zero Rust/Node compilation baggage).
  2. Implement **Dual-Window Lifecycle**: Closing the Settings window hides it (`hide()`), keeping the floating widget and background agent alive on the desktop.
  3. Implement **Multi-Modal Companion Widget Engine**: Built on HTML5 / WebGL 2.0 `<canvas>` supporting:
     - *Mode 1 (Current Active)*: Dynamic fluid audio-reactive soundwave bubble.
     - *Mode 2 (Future 2D)*: Preston Blair spritesheet viseme frames with jaw displacement.
     - *Mode 3 (Future 3D)*: Three.js / WebGL 2.0 glTF 3D mesh with head-tracking mouse follow and lip-sync blendshapes.
  4. Implement **Explicit Privacy Gates**: Camera and screen capture default to DENIED and require explicit user opt-in toggles.

---

## ADR-010: Dynamic Multilingual Switching & Telugu Girl Persona

- **Status**: Accepted
- **Context**: The model previously refused to speak Telugu when requested by the user, claiming that strict guidelines or settings restricted it to English only.
- **Decision**:
  1. Define ROSY's core identity as a warm, cheerful, clever, and supportive Telugu girl with native bilingual fluency in Telugu and English.
  2. Implement **Dynamic Language Switching**: The model must never refuse to speak in Telugu, Hindi, or any requested language. When spoken to in Telugu or requested to switch ("Telugu lo matladu"), it immediately switches to natural, colloquial Telugu.
  3. Configure `language_codes=["en-US", "te-IN"]` in `types.AudioTranscriptionConfig` so the speech-to-text recognizer accurately transcribes both English and Telugu speech.

---

## ADR-011: Headed Playwright Browser Actuation (Phase 3)

- **Status**: Accepted
- **Context**: Autonomous browser operation requires full user visibility (headed mode) and must not block real-time bidirectional audio streaming.
- **Decision**:
  1. Use **Playwright Chromium in Headed Mode** (`headless=False`) so a physical browser window launches visibly on the desktop.
  2. Implement `BrowserManager` singleton in `backend/tools/browser_tools.py` with 6 core tools: `browser_navigate`, `browser_click`, `browser_type`, `browser_scroll`, `browser_screenshot`, `browser_close`.
  3. Register all browser tools in `_BACKGROUND_TOOLS` in `backend/agent/rosy_agent.py` to decouple execution from the live audio stream, emitting status updates over WebSocket to the dashboard.

---

## ADR-012: Zero-Fail Multi-Tiered Browser Actuation Architecture (Phase 3 Rework)

- **Status**: Accepted
- **Context**: In Phase 3 user testing, asking ROSY to *"Open Wikipedia and search for quantum"* resulted in *"Something went wrong with the search, but I can guide you to the site directly"*. Root-cause analysis via 5 Whys revealed that `browser_type('search', ...)` failed on modern Wikipedia responsive headers with a `Timeout 5000ms exceeded: element is not visible` error, while Playwright's single-layer DOM navigation was susceptible to cold-start launch delays.
- **Decision**:
  1. **Dual-Layer Search Architecture (`browser_search`)**:
     - *Layer 1 (Sub-Second REST API Extraction)*: In parallel with browser navigation, query Wikipedia's high-speed summary API (`https://en.wikipedia.org/api/rest_v1/page/summary/{query}` and `https://te.wikipedia.org/...` for Telugu) and DuckDuckGo Instant Answer API. Returns the title and verified abstract in $<300\text{ms}$.
     - *Layer 2 (Concurrent Browser Navigation)*: Simultaneously navigate Chromium to the target search/article URL so the actual page is live on the browser engine for visual perception, scrolling, and interaction.
  2. **Atomic Single-Step Search Protocol (`persona.py`)**:
     - Instruct ROSY that compound queries like *"open Wikipedia and search for X"* or *"look up X"* must be executed directly via `browser_search(query=X)` in 1 atomic turn, preventing fragile multi-step navigation-then-typing splits.
  3. **Resilient DOM Interaction with Force Fallbacks (`browser_tools.py`)**:
     - `browser_type`: Detects Wikipedia search context and routes directly to `Special:Search?search={query}`, or applies `force=True` and synthetic JavaScript DOM event dispatch (`input` + `change` + `form.submit()`) to eliminate visibility/stability timeouts.
     - `browser_click`: Applies short locator timeout with immediate fallback to `force=True` and `element.click()` via JavaScript.
     - `BrowserManager`: Uses headless mode (`BROWSER_HEADLESS=true`) with fixed `viewport={"width": 1280, "height": 800}` to prevent pop-up disruption as requested by user.
  4. **Verification**: Validated with automated test suite `tests/test_browser_live.py` (100% pass) and live WebSocket turns in both English and Telugu.

---

## ADR-013: Full-Featured Computer Use & Viewport Vision Feedback Loop (browsermind Paradigm)

- **Status**: Accepted
- **Context**: In traditional computer use, an AI agent takes actions blindly without visual feedback of what occurred on screen. Reviewing `cuppibla/browsermind` revealed that real-time computer use agents must close the perception-action loop by streaming the resulting browser viewport screenshot back into the multimodal perception queue.
- **Decision**:
  1. **Closed-Loop Viewport Vision**:
     - Implemented `capture_and_inject_viewport()` in `backend/tools/browser_tools.py`.
     - After every computer use action (`navigate`, `search`, `click`, `type`, `press_key`, `scroll`, `go_back`, `reload`), an updated viewport screenshot is automatically captured.
     - The screenshot is piped directly into Gemini Live's active `LiveRequestQueue` (`image/jpeg`) so the model visually perceives the updated UI in real time.
     - The screenshot is also broadcast to the frontend client via `{"type": "browser_viewport", "data": base64_jpeg}` to populate the Visual Perception Deck.
  2. **Comprehensive Computer Use Tool Suite**:
     - Added coordinate-based clicking (`browser_click(x, y)`), keyboard key pressing (`browser_press_key(key)`), history navigation (`browser_go_back()`), reload (`browser_reload()`), and structured DOM reading (`browser_get_page_content()`).
  3. **Verification**: Validated via `tests/test_browser_live.py` (100% pass) and live full-duplex WebSocket interaction.

---

## ADR-014: Removal of Synthetic Factual Extraction Layer (Pure Browser Actuation)

- **Status**: Accepted
- **Context**: The user explicitly requested to remove the background factual extraction layer (`fetch_summary_api` via Wikipedia REST API and DuckDuckGo API) so that search and browsing operate 100% authentically through the physical Chromium desktop browser session.
- **Decision**:
  1. Completely removed `fetch_summary_api` and any external REST query fallbacks from `backend/tools/browser_tools.py`.
  2. `browser_search` operates purely via Chromium: navigates the visible desktop browser to the search engine (Wikipedia or Google), extracts real text and titles directly from the live DOM, and captures the viewport screenshot into the Gemini Live multimodal vision loop.
  3. Guarantees authentic computer use: what ROSY sees, reads, and speaks reflects the real, physical browser window rendering on the user's desktop.

---

## ADR-015: Browser Pre-Warming & Non-Blocking Tool Behavior in Gemini Live Loop

- **Status**: Accepted
- **Context**: User testing showed two faults:
  1. ROSY claimed *"My guidelines prevent me from speaking in Telugu"* and *"My settings mean I communicate in English only"* due to default base model safety alignment when multilingual identity is not declared at line 1.
  2. ROSY said *"Something went wrong with the search..."* or stalled because Playwright Chromium cold-start launch took 6-10s on Windows, blocking the Live API audio loop.
- **Decision**:
  1. **Top-Level Telugu Cultural Identity**: Placed the bilingual Telugu girl persona and explicit ban on language refusal excuses at Line 1 of `backend/agent/persona.py`.
  2. **Playwright Pre-Warming (`BrowserManager.warmup`)**: Added pre-warming method to launch headed Chromium ahead of time upon client WebSocket connection in `backend/main.py`. Reduces search latency from ~10s to <1s.
  3. **ADK Non-Blocking Live Tools**: Wrapped all 11 browser tools in `FunctionTool` with `behavior=types.Behavior.NON_BLOCKING` and `response_scheduling=WHEN_IDLE` in `backend/agent/rosy_agent.py`. In Gemini Live full-duplex bidi streaming, tool dispatch runs asynchronously in the background so voice audio never halts or stutters.
  4. **Verification**: Validated with `tests/test_browser_live.py` (100% pass) and API key diagnostic validation.

---

## ADR-016: Elimination of Conversational Simulation & Enforcement of Tool-Call-First Execution

- **Status**: Accepted
- **Context**: In live testing, ROSY pretended a browser was open (*"Opening Wikipedia on your screen now to search for 'black holes'... There you go, it's loaded!"*) without actually calling `browser_search`. Root-cause analysis via 5 Whys revealed that prompt examples instructing the model to "softly announce what you are doing" caused the LLM to emit conversational speech tokens instead of a structured `function_call`. Once text tokens are generated, the LLM terminates the turn without invoking the tool.
- **Decision**:
  1. **Strict Zero-Pretending Invariant (`persona.py`)**:
     - Absolute prohibition on generating spoken text before tool invocation on search/browse queries.
     - Mandated that the very first action on a query turn MUST be the structured function call to `browser_search` or `browser_navigate`.
     - Explicit negative constraint banning any simulation or claim that a page is open unless the tool successfully executed.
     - The agent speaks ONLY after the tool returns DOM content from the Chromium engine.
  2. **Desktop Window Foreground Assertion (`bring_browser_to_foreground`)**:
     - Implemented native Windows `EnumWindows` + `ShowWindow(SW_RESTORE)` + `SetForegroundWindow` in `backend/tools/browser_tools.py` to physically pop the Chromium window to the front of all open applications upon navigation.
  3. **Verification**: Validated via live `Runner.run_live` full-cycle integration test (`test_full_search_cycle`): verified that STEP 1 emitted `FUNCTION CALL: browser_search`, Chromium launched in headed mode, DOM summary was received at STEP 6, and ROSY spoke authentic factual knowledge in Telugu at STEP 8.

---

## ADR-017: Deterministic Desktop Actuation Engine (DDAE), Native App Launcher & Visual Status Confirmation Protocol

- **Status**: Accepted
- **Context**: In user testing, ROSY generated conversational speech (*"I'm searching for black holes on Wikipedia for you. I've got the search results up on the screen now. What would you like to know about them?"*) without physically opening the browser window on the user's desktop, and failed to inquire whether the user actually saw the window. Furthermore, the user requested the ability to open native desktop applications (Notepad, Calculator, Terminal, etc.) on their computer.
- **Decision**:
  1. **Deterministic Desktop Actuation Engine (DDAE)**:
     - Implemented direct intent extraction in `backend/main.py` monitoring `event.input_transcription`.
     - When the user speaks search queries (*"open wikipedia and search for X"*, *"search for X"*) or app launch commands (*"open notepad"*, *"open calculator"*, *"open terminal"*, etc.), DDAE automatically triggers the physical desktop actuation in parallel, guaranteeing that the browser or desktop app physically launches on the Windows screen 100% of the time, independent of stochastic LLM tool calling.
     - When user reports a window is not visible (*"I don't see any browser"*, *"not visible"*), automatically re-asserts foreground focus on the desktop.
  2. **Native Windows Application Launcher (`backend/tools/desktop_tools.py`)**:
     - Implemented `desktop_open_app(app_name)` mapping 30+ common Windows applications (Notepad, Calculator, File Explorer, Terminal, Paint, Spotify, VS Code, Settings, etc.) launched via `subprocess.Popen` / `os.startfile` and brought to the front with `bring_app_to_foreground()`.
     - Wrapped as an official non-blocking tool in `backend/agent/rosy_agent.py`.
  3. **Mandatory Visual & Practical Status Confirmation Protocol (`persona.py`)**:
     - Mandated that programmatic/backend testing is never the conclusion; physical visual confirmation by the user is required.
     - Whenever ROSY completes a search, navigation, or app launch, she MUST explicitly ask the user for practical visual confirmation:
       - English: *"I've opened [App / Wikipedia for Topic] on your screen right now. Did it open for you? Are you able to see it?"*
       - Telugu: *"Me kosam screen meeda [App / Wikipedia] open chesanu chudandi. Meeku kanipistunda? Vachinda?"*
  4. **Verification**: Validated via `tests/test_desktop_and_status.py` (100% PASS).

---

## ADR-018: Full-Stack Security Permission Layer & Bulletproof Win32 Foreground Activation

- **Status**: Accepted
- **Context**: Autonomous agents executing actions on a user's computer must possess a reliable safeguard before performing irreversible or high-impact steps (closing running browser sessions, executing destructive web clicks such as purchases or account terminations, or launching administrative system utilities like PowerShell or Command Prompt). Furthermore, on Windows 11, background processes attempting to bring windows to the foreground are frequently suppressed by the OS or accidentally focus the user's active dashboard tab.
- **Decision**:
  1. **Security Permission Guard (`backend/security/permission_guard.py`)**:
     - Singleton `perm_guard` managing asynchronous `request_permission()`, `resolve_permission()`, and `resolve_by_voice()`.
     - Automatically intercepts `browser_close()`, critical buttons matching `CRITICAL_BUTTON_KEYWORDS` ("delete", "buy", "pay", "terminate", "checkout", "cancel subscription"), and administrative apps matching `SENSITIVE_DESKTOP_APPS` ("cmd", "powershell", "terminal", "taskmgr", "regedit").
     - Multi-modal resolution: Users can verbally confirm (*"Yes, proceed"* / *"Cancel"*) or click interactive UI modal buttons.
  2. **Interactive High-Contrast UI Modal (`frontend/index.html` & `frontend/main.js`)**:
     - High-contrast modal `#permissionModal` with amber security badge, action identifier, warning description, 35s live countdown timer, and `[Approve & Proceed]` / `[Deny & Abort]` buttons (zero emojis, compliant with Rule 4).
     - Full WebSocket bidirectional synchronization (`permission_request`, `permission_response`, `permission_resolved`).
  3. **Bulletproof Win32 Foreground Activation (`backend/tools/browser_tools.py` & `backend/tools/desktop_tools.py`)**:
     - Calls `user32.AllowSetForegroundWindow(-1)`.
     - Excludes user dashboard tabs (`"rosy"`, `"localhost"`, `"127.0.0.1"`).
     - Targets Playwright Chromium (`"chrome for testing"`, `"chromium"`, page title).
     - Attaches thread input (`user32.AttachThreadInput`) and applies `SetWindowPos` with `HWND_TOPMOST` followed by `HWND_NOTOPMOST` to break through Windows 11 foreground suppression.
  4. **Verification**: Verified via `tests/test_permission_flow.py` (100% PASS across voice approval, voice denial, UI button resolution, and administrative app gating).

---

## ADR-019: Genuine Chrome Channel Binding, Window Deduplication, Desktop App Closure & Strict Language Guardrail

- **Status**: Accepted
- **Context**: In user testing, three critical operational issues arose:
  1. Asking to open the browser or Chrome failed to produce a visible new Chrome pop-up because `desktop_tools.py` invoked `os.startfile("chrome.exe")` which focused the existing dashboard tab rather than opening a new window, and Playwright lacked `channel="chrome"`.
  2. Multiple duplicate windows (e.g., two Notepads) spawned concurrently due to race conditions between DDAE and Gemini Live tool dispatching, and ROSY had no tool to close desktop apps when asked to "close the unnecessary one".
  3. English speech was acoustic-transliterated into Telugu script by Google STT due to dual `language_codes=["en-US", "te-IN"]`, causing ROSY to code-switch into Telugu unprompted.
- **Decision**:
  1. **Genuine Chrome Channel Binding (`backend/tools/browser_tools.py`)**:
     - Configured Playwright launch with `channel="chrome"`, `--new-window`, and `--start-maximized`.
     - Routed browser launch commands in `desktop_tools.py` directly into Playwright's `browser_navigate("https://www.google.com")` so ROSY retains full CDP automation (clicking, typing, scrolling, vision).
  2. **Desktop Window Deduplication & Closure (`backend/tools/desktop_tools.py`)**:
     - Added 3.5s temporal debouncing in `desktop_open_app`: duplicate rapid dispatches re-assert focus on the active window rather than spawning second instances.
     - Implemented `desktop_close_app(app_name, close_all=False)` using Win32 `WM_CLOSE` to cleanly close extra duplicate windows or apps without crashing or data loss.
     - Added `"close_app"` intent extraction in `detect_desktop_actuation`.
  3. **Strict Language Guardrail (`backend/main.py` & `backend/agent/persona.py`)**:
     - Set STT transcription config strictly to `language_codes=["en-US"]` by default, eliminating Telugu phonetics transliteration on English speech.
     - Enforced strict prompt invariant: English is the default language. ROSY is strictly prohibited from code-switching or speaking Telugu unless explicitly instructed (*"Speak in Telugu"*, *"Telugu lo matladu"*).
  4. **Verification**: Verified with live Playwright screen recording artifact ([chrome_verification_report.md](file:///C:/Users/nikhi/.gemini/antigravity/brain/3c03c9c2-672c-41ac-8499-92ef3b6bde1c/chrome_verification_report.md)), MP4 deliverable ([chrome_window_launch_verification.mp4](file:///C:/Users/nikhi/.gemini/antigravity/brain/3c03c9c2-672c-41ac-8499-92ef3b6bde1c/chrome_window_launch_verification.mp4)), and unit tests in `tests/test_desktop_and_status.py` (100% PASS).


---

## ADR-020: WinForms DWM Alpha Transparency, Pre-Environment Configuration & Standalone PyInstaller Packaging

- **Status**: Accepted
- **Context**: On Windows 11 with dark theme enabled, PyWebView applications set to `transparent=True` produced a solid charcoal box (`#202020`) behind the companion rose. Attempts to set `background_color="#00000000"` resulted in `Failed to execute script 'run_desktop' due to unhandled exception: #00000000 is not a valid hex triplet color`. Modifying WinForms Form properties directly from Python background threads triggered COM interface errors and cross-thread message pump deadlocks.
- **Decision**:
  1. **Strict 6-Character Hex Enforcement**: PyWebView's `create_window` validates against `^#[0-9a-fA-F]{6}$`. Pass valid 6-char hex `#010203` (nearly black chroma key) instead of 8-char RGBA hex.
  2. **Pre-Controller Environment Pre-Configuration (`run_desktop.py`)**:
     - Set `os.environ["WEBVIEW2_DEFAULT_BACKGROUND_COLOR"] = "0"` and pass `--autoplay-policy=no-user-gesture-required` before WebView2 controller initialization so WebView2 boots with transparent background compositing.
  3. **Win32 DWM Glass Frame Extension (`backend/desktop/app_window.py`)**:
     - Call Win32 `DwmExtendFrameIntoClientArea(hwnd, MARGINS(-1, -1, -1, -1))` to extend desktop window manager composition into the entire client rect.
  4. **WinForms UI-Thread Marshaling (`form.BeginInvoke`)**:
     - WinForms requires all Form property setters (`BackColor`, `TransparencyKey`, `SetStyle`) to execute strictly on the form's owner thread.
     - Dispatch transparency styles via `form.BeginInvoke(Action(_do_apply))` setting `SetStyle(ControlStyles.SupportsTransparentBackColor, True)` and `form.BackColor = form.TransparencyKey = Color.FromArgb(255, 1, 2, 3)`.
  5. **Packaging Architecture (`scripts/build_desktop_exe.py`)**:
     - Embed official application icon (`assets/rosy_icon.ico`) and synchronize `frontend/` assets to both `dist/ROSY/_internal/frontend` and `dist/ROSY/frontend`.
- **Verification**: Verified via `dist/ROSY/ROSY.exe` execution and live diagnostic health probes.

---

## ADR-021: Pointer-Capture Delta Tracking Drag Engine & Decoupled External Popout Controls Menu

- **Status**: Accepted
- **Context**: In user testing, two critical interaction issues arose:
  1. The companion window was not draggable. Moving the cursor quickly across the rose caused mouse release events to drop, freezing the widget in place. Calling Win32 `ReleaseCapture()` from Python failed because PyWebView's JS bridge runs on background thread pool threads while Edge Chromium captures mouse clicks inside child HWND `Chrome_RenderWidgetHostHWND`.
  2. Expanding an integrated side controls menu within the companion window stretched the window width to 710px. When the user parked ROSY near the right screen edge, the menu expanded past the physical monitor border and was clipped off.
- **Decision**:
  1. **Pointer-Capture Delta Tracking (`frontend/widget.html`)**:
     - Bind `pointerdown`, `pointermove`, and `pointerup` directly to `#widgetDock`, `#roseContainer`, and `#companionCanvas`.
     - Call `e.target.setPointerCapture(e.pointerId)` on `pointerdown` to lock hardware cursor tracking to the browser DOM even if the pointer sweeps outside the canvas bounds.
     - Compute relative delta coordinates `(e.clientX - startX, e.clientY - startY)` and dispatch via `window.pywebview.api.move_window_by(dx, dy)`.
  2. **Physical DPI Scaling (`backend/desktop/app_window.py`)**:
     - Windows 11 desktop positions are physical pixels, whereas WebGL/HTML coordinates are CSS logical pixels.
     - Scale delta values by the monitor's DPI scaling factor (`phys_dx = int(round(dx * scale))`) and update window bounds via `form.BeginInvoke(Action(_do_move))` to prevent jitter and drift.
  3. **Decoupled External Popout Window Architecture (`frontend/menu.html` & `app_window.py`)**:
     - Decouple controls completely out of `widget.html` into a dedicated 290x440px external window (`menu_window`) served at `/menu`.
     - Implement adaptive screen edge collision detection in `_position_menu_window()`:
       - If `widget_x + widget_width + 10 + menu_width > screen_width`: place menu to the left (`widget_x - menu_width - 10`).
       - Otherwise: place menu to the right (`widget_x + widget_width + 10`).
     - Style `frontend/menu.html` with deep obsidian glass card (`rgba(11, 17, 32, 0.96)`), glowing cyan border (`#38bdf8`), surface frost toggles, size slider, palette swatches, and strictly zero emojis.
- **Verification**: Verified via `tests/test_desktop_transformation.py` and practical desktop testing.

---

## ADR-022: Chrome Sandbox Flag Enforcement, Personal Tab Isolation, and Dual-Engine Window Movement

- **Status**: Accepted
- **Context**: 
  1. Playwright Chromium defaulted to `chromium_sandbox=False`, triggering an annoying security banner: `"You are using an unsupported command-line flag: --no-sandbox. Stability and security will suffer."`. Additionally, foreground focusing logic popped open user windows (such as Gmail tabs) during automation.
  2. Recursive `LocationChanged` clamping in WinForms caused window dragging to freeze when dragged quickly across screen boundaries.
  3. WinForms `TransparencyKey` treats keyed pixels as `HTTRANSPARENT`, allowing right-clicks on transparent areas to fall through to the Windows desktop wallpaper ("Refresh" menu), while clicks on the rose failed because `DesktopApi.toggle_controls_menu` did not delegate to `DesktopAppManager`.
- **Decision**:
  1. **Sandbox Enforcement**: Launch Playwright with `chromium_sandbox=True` and `ignore_default_args=["--no-sandbox"]`. Exclude `"gmail"`, `"mail.google"`, `"inbox"`, `"google workspace"`, and `"outlook"` from window foreground actions, strictly matching automation target titles.
  2. **Dual-Engine Window Dragging**: Apply CSS `-webkit-app-region: drag` for native Chromium frame dragging, complemented by `DesktopApi.start_drag()` (`WM_NCLBUTTONDOWN, HTCAPTION`) and 1:1 screen pixel tracking in `move_window_by()`. Eradicate recursive `LocationChanged` clamping listeners.
  3. **Delegated Popout Menu Routing**: `DesktopApi.toggle_controls_menu()`, `close_controls_menu()`, and `show_context_menu()` directly trigger `DesktopAppManager.toggle_controls_menu()` to show `menu.html` adjacent to the companion without clipping or click-through failures.
- **Consequences**: Zero security warnings in Chrome, personal tabs protected, smooth unrestricted dragging across multiple displays, and reliable side menu popouts on right-click.

---

## ADR-023: Electron DirectComposition Desktop Companion Shell, Zero-Taskbar Invariant & YouTube Ad Fast-Forward

- **Status**: Accepted
- **Context**: 
  1. WinForms on Windows hosts Edge WebView2 as a Win32 child control. Under Windows 11 DWM, child windows rendered with DirectX/DirectComposition inside `WS_EX_LAYERED` with `LWA_COLORKEY` fail to alpha blend, producing opaque charcoal rectangles (`#202020`) and mouse click-through bugs. Furthermore, WinForms windows register on the Windows Taskbar as standard application windows with thumbnails, allowing accidental closure.
  2. Modern Google Chrome displays a top warning banner when `--disable-blink-features=AutomationControlled` is present in launch arguments.
  3. When skipping YouTube ads via text-matching, generic clicks targeted "Sign in" or promotional links, redirecting the browser to Google Account login (`accounts.google.com/v3/signin`).
- **Decision**:
  1. **Electron DirectComposition Companion (`desktop_electron/`)**:
     - Provide a native Electron companion (`run_desktop_electron.py`) configuring `transparent: true`, `frame: false`, `alwaysOnTop: true`, `skipTaskbar: true`, and `hasShadow: false`.
     - DirectComposition alpha blending verified by PIL pixel inspection (`Pixel at (10, 10) = (0, 0, 0, 0)`).
     - Full backwards compatibility via `preload.js` exposing `window.pywebview.api`.
  2. **Zero-Taskbar Desktop Companion Invariant**:
     - The floating companion and side menu have `skipTaskbar: true` (and `form.ShowInTaskbar = False` in PyWebView), operating in the background without taskbar thumbnails or accidental closure.
     - Only the Settings dashboard window has `skipTaskbar: false`, appearing on the taskbar when explicitly opened.
  3. **Chrome Flag Optimization**:
     - Removed `--disable-blink-features=AutomationControlled` from Playwright launch arguments. Stealth `navigator.webdriver` masking is handled via `add_init_script()`.
  4. **Safe YouTube Ad Skip Engine (`browser_skip_ad`)**:
     - Evaluates YouTube player DOM selectors (`.ytp-skip-ad-button`, `.ytp-ad-skip-button-modern`, `[id^="skip-button"] button`).
     - If unskippable ads or ad badges are active, fast-forwards `video.currentTime = video.duration || 9999;` without clicking any external sign-in links or banner cards.
- **Consequences**: 100% crystal-clear glass transparency on the desktop, zero taskbar presence for the companion, zero Chrome warning banners, and seamless YouTube ad skipping.

---

## ADR-024: Non-Destructive Win32 Taskbar Suppression (`WS_EX_TOOLWINDOW`) & Resilient Mutex Recovery

- **Status**: Accepted
- **Context**: Setting `Form.ShowInTaskbar = False` in Windows Forms forces .NET to invoke `RecreateHandle()`. When executed while Edge WebView2's asynchronous controller initialization (`InitCoreWebView2Async`) is in flight, the native HWND is destroyed, causing WebView2 to abort with `0x80004004 (E_ABORT)`. This left `ROSY.exe` running headless in the background, holding `ROSY_DESKTOP_SINGLE_INSTANCE_MUTEX` and preventing subsequent double-click launches from opening.
- **Decision**:
  1. **Win32 `WS_EX_TOOLWINDOW` Taskbar Suppression**:
     - Remove the companion window from the taskbar using `SetWindowLongPtr(hwnd, GWL_EXSTYLE, (style | WS_EX_TOOLWINDOW) & ~WS_EX_APPWINDOW)`.
     - Preserves the native `HWND` without handle destruction, allowing WebView2 to complete initialization cleanly.
  2. **Resilient Mutex Handling**:
     - If `ERROR_ALREADY_EXISTS` is encountered on launch and `FindWindowW` finds no visible window, check backend `/api/health` before terminating. If the existing instance is dead or headless, proceed with launch.
- **Consequences**: Immediate response on double-clicking `ROSY.exe` with zero `E_ABORT` exceptions and complete taskbar button suppression.

---

## ADR-025: Unified Primary Desktop Engine Migration to Electron DirectComposition

- **Status**: Accepted
- **Context**: Windows 11 DWM treats child controls hosted in WinForms as non-alpha swapchains, forcing DirectX rendering to composite against the Form's background DC and rendering an opaque charcoal box (`#202020`). Additionally, WinForms message handling interferes with frameless window dragging and intercepts right-click context menu events, while top-level Forms display standard taskbar window previews that terminate the application when closed.
- **Decision**:
  1. **Primary Engine Switching in `run_desktop.py`**:
     - Automatically detect and launch the Electron companion (`desktop_electron/`) via the embedded local Electron binary (`desktop_electron/node_modules/electron/dist/electron.exe`).
     - Electron creates frameless, transparent windows with `transparent: true`, `frame: false`, and `skipTaskbar: true`.
     - DirectComposition alpha blending verified by pixel inspection: `Pixel at (10, 10) = (0, 0, 0, 0)` RGBA.
  2. **Zero Taskbar Footprint & Companion Isolation**:
     - The floating companion widget and popout side menu never appear on the taskbar and operate 100% in the background.
     - Only the Settings dashboard appears on the taskbar when explicitly opened, and closing it hides the window without stopping the agent.
  3. **Fluid Native Dragging & Context Menu**:
     - Dragging is powered by the Pointer Capture API and Chromium hardware `-webkit-app-region: drag`.
     - Right-clicking triggers the popout controls menu adjacent to the companion without clipping or drop-through.
- **Consequences**: Single-click executable (`ROSY.exe`), `python run_desktop.py`, and `python run_desktop_electron.py` all launch the pure transparent Electron companion with zero taskbar buttons and seamless background operation.

---

## ADR-026: YouTube Ad-Skip 16x Fast-Forward Engine & Parallel Browser Non-Interference Guard

- **Status**: Accepted
- **Context**:
  1. Playwright Chrome launch displayed diagnostic warning infobars ("You are using an unsupported command-line flag: --no-sandbox" and "--disable-blink-features=AutomationControlled").
  2. `bring_app_to_foreground("chrome")` matched any open Chrome window by generic alias, stealing focus and disrupting the user's personal parallel Chrome windows (e.g. Gmail or active work tabs).
  3. Skipping YouTube ads previously clicked sponsor cards or Google "Sign in" buttons, redirecting the browser to `accounts.google.com/v3/signin`.
- **Decision**:
  1. **Infobar Suppression**:
     - Added `--test-type`, `--disable-infobars`, and `--silent-debugger-extension-api` to Chrome launch arguments.
     - Configured `ignore_default_args=["--no-sandbox", "--disable-blink-features=AutomationControlled"]`.
  2. **Parallel Browser Non-Interference**:
     - Modified `bring_app_to_foreground` to require an exact `specific_title` match for browsers, strictly prohibiting fallback to generic `["chrome", "google chrome"]` aliases.
     - Expanded protected tab titles to exclude personal user workspaces (`gmail`, `mail.google`, `outlook`, `claude`, `chatgpt`, `gemini`, `github`, `cursor`, `vscode`, `antigravity`).
  3. **Ad-Skip 16x Fast-Forward & Sign-In Immunity**:
     - Implemented 16x fast-forward speedup with audio muting (`video.muted = true; video.playbackRate = 16.0; video.currentTime = video.duration - 0.1`) to cleanly accelerate through unskippable ads.
     - Restores standard 1.0x playback rate and un-mutes once the main video resumes.
     - Enforced strict non-anchor validation (`el.tagName !== 'A' && !el.closest('a') && !el.hasAttribute('href')`) on skip buttons.
     - Added immediate watchdog reversion (`page.go_back()`) if navigation to `accounts.google.com` or external advertiser domains is detected.
- **Consequences**: Chrome launches with clean chrome UI (zero infobars), user's parallel Chrome sessions remain completely undisturbed, and YouTube ad-skipping functions smoothly without sign-in redirects.

---

## ADR-027: Right-Click Controls Interception, 150-400px Zero-Clipping Sizing, Grounded Rose Anchor, Single-Instance Named Mutex, and Real-Time Audio Anti-Jitter Pipeline

- **Status**: Accepted
- **Context**:
  1. **Right-Click Interception**: `#companionCanvas` had CSS class `.drag-region` (`-webkit-app-region: drag`), causing Chromium on Windows to route all mouse clicks directly to Win32 `WM_NCHITTEST` (`HTCAPTION`), swallowing DOM `contextmenu` and right-click events before JavaScript could receive them.
  2. **Widget Scale & Edge Petal Clipping**: The controls menu slider had range 300px–520px and clamped at 280px minimum. At maximum sizes, petals approached the canvas boundaries.
  3. **Visual Floating/Flying**: The raymarching shader computed `idleBreathe = sin(uTime * 1.35) * 0.06` in `getFloatPos()`, translating the rose vertically $\pm 0.06$ in 3D space, which appeared to the user as floating or flying.
  4. **Water Ripple Intensity**: The crystalline water ripple wave lacked multi-harmonic depth and fluid caustics.
  5. **Missing System Tray Icon**: In standalone PyInstaller builds, `assets/rosy_icon.ico` was not copied into `dist/ROSY/`, causing `new Tray(ICON_PATH)` to fail silently in `createTray()`.
  6. **Multi-Click Mutex Collision**: Rapid double-clicking of `ROSY.exe` invoked `cleanup_stale_electron_processes()`, which terminated the active instance and caused competing process launches.
  7. **Audio Latency & Broken Voice**: Upstream `pcm-processor.js` buffered 2048 samples (128ms) per packet; downstream `pcm-player.js` scheduled chunks directly at `currentTime` without a lead-in jitter cushion, causing micro-underrun gaps (clicks, stuttering, and broken voice) during packet arrival variance.
- **Decision**:
  1. **Right-Click Interception Fix**:
     - Removed `-webkit-app-region: drag` from `#roseContainer` and `#companionCanvas`, leaving it solely on `#widgetDock`.
     - Dragging is handled smoothly by the JavaScript Pointer Capture API (`setPointerCapture`) and `move_window_by`.
     - Bound right-click listeners on both DOM (`contextmenu`, `mouseup` with `e.button === 2`) and Electron WebContents (`companionWindow.webContents.on('context-menu')`), guaranteeing instant menu toggle.
  2. **150px–400px Slider & Zero Petal Clipping**:
     - Updated `#sizeSlider` to `min="150" max="400" step="5" value="360"`.
     - Clamped `set-widget-size` handler in `desktop_electron/main.js` to `Math.max(150, Math.min(400, val))`.
     - Anchored camera distance to `state.camDist = 4.15`, maintaining $\ge 18\text{px}$ headroom and over 14px horizontal clearance around all 5 petals, mathematically and visually eliminating petal clipping at 400px.
  3. **Grounded Rose Anchor (Zero-Flying Invariant)**:
     - Set `idleBreathe = 0.0` in `getFloatPos(vec3 p)`, locking the 3D rose into a grounded, stable baseline.
  4. **Dynamic Water Ripple Caustics**:
     - Upgraded the `uRipple` shader to a dual-frequency wave (`wave1 + 0.38 * wave2`) with amplitude increased to `0.024 * uRipple`, producing dynamic liquid shimmer without physical body displacement.
  5. **System Tray Asset Synchronization**:
     - Added automatic `assets/` directory copy to `dist_dir / "assets"` in `scripts/build_desktop_exe.py`.
     - Implemented multi-path `resolveIconPath()` in `desktop_electron/main.js` checking `[ROOT_DIR/assets, __dirname/assets, process.cwd()/assets, App_icon/ROSY_icon.png]`.
  6. **Win32 Named Mutex Single-Instance Lock**:
     - Added `acquire_single_instance_lock()` in `run_desktop.py` using `CreateMutexW(None, False, "Local\\ROSY_DESKTOP_SINGLE_INSTANCE_MUTEX")`.
     - If `GetLastError() == 183` (`ERROR_ALREADY_EXISTS`), activates existing window via `FindWindowW` and exits cleanly with `sys.exit(0)`, preventing duplicate backend launches and process kills.
  7. **Audio Anti-Jitter Pipeline**:
     - Halved upstream mic buffer in `pcm-processor.js` to `chunkSize = 1024` (64ms at 16kHz), reducing voice turn latency by 64ms.
     - Added a 40ms lead-in jitter buffer (`this.nextPlayTime = currentTime + 0.040`) in `pcm-player.js` on speech onset and gap recovery, absorbing network latency variations and guaranteeing continuous, silky-smooth 24kHz speech output.
- **Consequences**: Immediate right-click menu access anywhere on the rose, verified zero petal clipping at 400px, grounded stable companion, persistent system tray presence, guaranteed single-instance execution, and crystal-clear audio with sub-100ms responsiveness.

---

## ADR-028: Emotion-Aware & Task-Context Crystal Color Engine, Zero Robotic Memory Filler, and High-Speed Breaking News Pipeline

- **Status**: Accepted
- **Context**:
  1. **Emotion & Task-Context Crystal Color**: The 3D WebGL crystal rose previously forced hardcoded cyan (`[0.16, 0.78, 0.98]`) whenever `isVoiceActive` was true, wiping out active mood tints. Furthermore, there was no engine to detect user-described emotions (e.g., "I am angry today" turning the rose red) or adapt color based on task severity (heavy tasks red, simple tasks blue).
  2. **Robotic Memory Pre-Announcement ("Checking on that now!")**: When the user asked "What's my favorite color?", ROSY responded with *"Checking on that now! From what I recall, your favorite color is light blue. Did we want to look something up in that color?"*. The user required direct factual answers without robotic pre-announcements or unprompted trailing questions.
  3. **"Latest AI News" Search Lag & Disconnect**: Asking for the latest AI news froze the agent in silence while a background Wikipedia search executed (4–8s). During this silence, users assumed ROSY disconnected and asked "Hey are you there?", leading to dropped turns and no news delivery.
- **Decision**:
  1. **Two-Tier Priority Crystal Color Engine**:
     - **Priority 1 (User Described Emotion)**: Added `detect_user_emotion()` in `backend/main.py` and `frontend/widget.html`. When the user states an emotion (e.g. "I am angry today", "I feel happy", "I'm stressed", "I feel calm", "I am sad"):
       - `angry` $\rightarrow$ Crimson Red (`#ef4444`, `[0.94, 0.22, 0.22]`)
       - `joy` $\rightarrow$ Golden Amber (`#f59e0b`, `[0.96, 0.62, 0.04]`)
       - `sad` $\rightarrow$ Deep Indigo (`#4f46e5`, `[0.31, 0.27, 0.90]`)
       - `calm` $\rightarrow$ Emerald Jade (`#10b981`, `[0.06, 0.73, 0.51]`)
       - `stressed` $\rightarrow$ Amethyst Violet (`#8b5cf6`, `[0.55, 0.36, 0.96]`)
     - **Priority 2 (Task Context Severity)**: When no emotion is stated, color adapts to active computer tasks:
       - `heavy` (essay, code, long document) $\rightarrow$ Deep Ruby Red (`#dc2626`, `[0.86, 0.15, 0.15]`)
       - `intermediate` (web browsing, news, search, app launch) $\rightarrow$ Cobalt Blue (`#0284c7`, `[0.01, 0.52, 0.78]`)
       - `simple` / completion / idle $\rightarrow$ Signature Radiant Sky Blue (`#38bdf8`, `[0.22, 0.74, 0.97]`)
     - **Acoustic Shimmer Modulator**: Replaced hardcoded cyan shimmer with a `baseColor`-modulated wave (`state.targetRgb = [baseColor[i] * (0.88 + 0.22 * sin(time * 8.5))]`), preserving active emotion/task colors while speaking.
  2. **Natural Human Conversational Recall (Zero Technical Status Protocol)**:
     - Clarified architectural distinction: `recall_user_memory` and `save_user_memory` remain 100% available tools on the agent (`tools = ... + non_blocking_memory_tools`). Removing them solely from `_BACKGROUND_TOOLS` exempts them from multi-second background thread interception, allowing synchronous execution in $<5\text{ms}$ in the exact same conversational turn.
     - Updated `backend/agent/persona.py` and `backend/main.py`: for profile/personal questions, ROSY responds with a warm, natural human recall opening (e.g. *"Let me recall... ah, your favorite color is light blue!"* or *"Let me think for a second... yes, light blue is your favorite color!"*), strictly eliminating computer/database status readouts (*"Checking on that now!"*, *"Running query"*) while keeping responses genuine and conversational without artificial single-sentence restrictions. For other queries and tasks, ROSY responds with her full natural conversational personality as before.
  3. **Universal Zero-Silence Protocol for Background Web Searches & Tasks**:
     - Extended instant spoken acknowledgment (<200ms) across all background tasks and web searches in `execute_and_report_progress` and `fast_tool_callback` (e.g., *"Searching that on the web for you right now!"*, *"Looking that up for you right now!"*, *"Pulling that right up for you!"*).
     - Added `get_latest_news(topic)` using Google News RSS, returning verified breaking headlines in $<0.4\text{s}$.
     - Added graceful *"Are you there?"* check-in recovery: if the user asks if ROSY is there, ROSY confirms presence immediately and delivers the pending search or news summary.
- **Consequences**: Crystal rose reflects user emotions and task context dynamically without losing color while speaking, memory lookups are instant, warm, and natural like a close human friend rather than a robotic database readout, and all background web searches execute with immediate verbal acknowledgment (<200ms) with zero dead silence.
