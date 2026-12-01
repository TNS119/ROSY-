# 🛠️ ROSY Troubleshooting & Runtime Incident Guide

## Incident: `APIError: 1008 The Gemini API free tier is not available for this project`

### 1. 5 Whys Root-Cause Diagnosis
1. **Why 1 (Symptom)**: The WebSocket connection fails during the initial handshake with error `APIError: 1008 The Gemini API free tier is not available for this project. To use the Gemini API, please set up billing...`.
2. **Why 2 (Direct Mechanism)**: Google GenAI backend rejected API calls with `403 PERMISSION_DENIED`.
3. **Why 3 (Underlying Condition)**: The API key in `.env` is attached to a Google Cloud Project or account configuration where the unbilled Free Tier is not permitted by Google AI Studio.
4. **Why 4 (Systemic Gap)**: Organizational / Workspace accounts, certain geographic regions, or projects created under specific GCP hierarchies require active billing configuration.
5. **Why 5 (Root Origin)**: Google AI Studio restricts free-tier access unless:
   - The key is created in a fresh personal `@gmail.com` project with verified birthdate/region, OR
   - The project is linked to Google Cloud Billing at `https://aistudio.google.com/billing`.

---

### 2. Verified Solutions

#### Solution A: Create a Free Personal API Key (100% Free, No Credit Card)
1. Sign out of any corporate/school/workspace Google accounts.
2. Sign in to [Google AI Studio](https://aistudio.google.com/) using a standard personal Google (`@gmail.com`) account.
3. Click **Get API key** on the left navigation panel.
4. Click **Create API key in new project** (Do **NOT** select an existing enterprise or cloud project).
5. Copy the newly generated key (starts with `AIzaSy...`).
6. Update your `.env` file:
   ```env
   GEMINI_API_KEY=AIzaSy...
   LIVE_MODEL=gemini-2.5-flash
   LIVE_VOICE=Aoede
   ```

#### Solution B: Link Billing to Current Project (Pay-as-you-go)
If you wish to use your current Google Cloud project:
1. Open [Google AI Studio Billing](https://aistudio.google.com/billing).
2. Select your project and link a Google Cloud Billing account.
3. Once billing is linked, the 403 `PERMISSION_DENIED` is lifted immediately.

---

### 3. Model Name Validation
In `.env`, ensure `LIVE_MODEL` is set to a supported Gemini Live model:
- ✅ `gemini-2.5-flash` (Recommended for Gemini Live bidi streaming)
- ✅ `gemini-3.8-live` (Preview)
- ❌ `gemini-3.5-flash` (Invalid model identifier for Live API)


---

## Incident: `ACCESS_TOKEN_TYPE_UNSUPPORTED` (OAuth Token vs API Key Mismatch)

### Diagnosis:
- **Symptom**: Script hangs or API fails with `401 UNAUTHENTICATED: ACCESS_TOKEN_TYPE_UNSUPPORTED`.
- **Root Cause**: The user copied an internal Antigravity or Google OAuth session access token (which begins with `AQ.Ab8RN...`) rather than a genuine Gemini API Key (which always begins with `AIzaSy...`).
- **Remedy**:
---

## Incident: Screen Share Cursor Tracking Inability & Illegible Text Recognition

### 1. 5 Whys Root-Cause Diagnosis
1. **Why 1 (Symptom)**: When the user points to an on-screen element with their cursor or asks to read highlighted text, ROSY fails to track the cursor location or hallucinates wrong answers about the text.
2. **Why 2 (Direct Mechanism)**: In captured screen frames, the mouse cursor was suppressed or invisible, and highlighted text characters were compressed into blurry sub-pixel blocks.
3. **Why 3 (Underlying Condition)**:
   - WebRTC `getDisplayMedia({ video: true })` by default omitted `{ cursor: "always" }`.
   - The canvas downsampler forced screen captures into an aggressive 512px downsampling at 0.55 JPEG quality with standard smoothing, shrinking 16px cursor arrows to ~4px and 14px text fonts to ~2px blurred artifacts.
   - The system prompt only instructed webcam physical object detection and lacked screen spatial reasoning and highlighted text reading guidelines.
4. **Why 4 (Systemic Gap)**: Monolithic vision pipeline treated high-density desktop displays with the same low-resolution profile used for low-bandwidth physical webcam objects.
5. **Why 5 (Root Origin)**: Absence of an Adaptive Modality Capture Profile separating camera feeds (640px/0.65) from high-density screen shares (1280px/0.82 + bicubic smoothing) coupled with missing screen reading & cursor tracking directives in `backend/agent/persona.py`.

---

### 2. Permanent Anti-Recurrence Remedy
1. **Always-On Cursor Capture**: Added `{ video: { cursor: "always", displaySurface: "monitor", frameRate: { ideal: 30 } } }` to `navigator.mediaDevices.getDisplayMedia`.
2. **In-Browser Tab Cursor Overlay**: Chromium's tab capture explicitly omits the OS hardware cursor when sharing the current tab. Added active mouse tracking (`mousemove`) to dynamically draw a crisp white cursor arrow and cyan target ring onto the frame whenever interacting with the shared browser tab.
3. **Full Native Screen Resolution (1920px @ 0.88-0.92 Quality)**:
   - Upgraded screen share profile to 1920px max dimension, preserving 1:1 optical clarity for fonts, prices, digits, and cursor arrows.
   - Retained 640px / 0.65 for camera feeds to maximize token efficiency and low latency for physical objects.
4. **Strict Zero-Extrapolation & OCR Invariants in `backend/agent/persona.py`**:
   - Explicit anti-hallucination guard: If cursor is not visible, never guess generic buttons (e.g. "Start Free trial" or "send message"); truthfully tell the user.
   - Zero extrapolation on highlighted text: Read ONLY the exact words inside the highlighted region; stop immediately when highlight ends.
   - Optical character precision on price tags and products: Read exact numerical digits and currency symbols printed directly next to the item. Never guess prices.

---

## Incident: Multilingual STT Misclassification (`Sí, ¿ayudé?`) & Parametric Price Hallucination

### 1. 5 Whys Root-Cause Diagnosis
1. **Why 1 (Symptom)**:
   - Greeting phrase "Hi, are you there?" transcribed as Spanish "Sí, ¿ayudé?".
   - ROSY quoted inaccurate prices for sneakers on screen until corrected by the user.
2. **Why 2 (Direct Mechanism)**:
   - Speech-to-text acoustic decoder ran unconstrained multilingual detection without language hints.
   - The vision model answered prices using parametric pre-training memory instead of strictly parsing the visual OCR digits.
3. **Why 3 (Underlying Condition)**:
   - `AudioTranscriptionConfig()` was initialized without `language_codes`, allowing ambiguous phonetic sounds to map to Spanish phonemes.
   - The system prompt lacked parametric knowledge suppression, so the model preferred fast autocomplete over deliberate OCR parsing.
4. **Why 4 (Systemic Gap)**:
   - Audio transcription configuration did not enforce the project's English language domain.
   - Continuous visual stream interval was 2.5s, which caused viewport scrolls to lag behind spoken questions.
5. **Why 5 (Root Origin)**:
   - Missing BCP-47 language pinning (`language_codes=["en-US"]`) in `RunConfig` and lack of explicit parametric memory suppression directives in `persona.py`.

---

### 2. Permanent Anti-Recurrence Remedy
1. **BCP-47 Multilingual Language Pinning**: Configured both `input_audio_transcription` and `output_audio_transcription` to `language_codes=["en-US", "te-IN"]` in `backend/main.py`.
2. **Parametric Price Suppression**: Injected a strict rule in `backend/agent/persona.py` ordering ROSY to inhibit all pre-trained sneaker/product price memory and extract ONLY literal currency symbols and numbers printed on screen.
3. **High-Speed Screen Refresh**: Shortened continuous screen stream cadence to 1.5s with 0.92 JPEG quality for immediate optical fidelity.

---

## Incident: Browser Search Multi-Step Stall & Unintended Side-Speech Responses

### 1. 5 Whys Root-Cause Diagnosis
1. **Why 1 (Symptom)**:
   - ROSY navigated to Wikipedia but reported trouble completing the search.
   - ROSY responded to ambient conversations in the room when the user was speaking to others.
2. **Why 2 (Direct Mechanism)**:
   - ROSY opened `wikipedia.org` homepage but lacked a direct search tool, attempting blind DOM interactions and stalling.
   - Continuous audio streaming without wake-word gating caused the agent to interpret all ambient speech as prompts directed at ROSY.
3. **Why 3 (Underlying Condition)**:
   - The browser tools only offered low-level primitive actions (`browser_navigate`, `browser_click`) without a high-level direct search tool.
   - The system prompt lacked wake-word and direct-address gating boundaries.
4. **Why 4 (Systemic Gap)**:
   - Full-duplex bidi voice loops require direct single-turn tool completion (navigating straight to search results) rather than multi-turn blind DOM guessing.
5. **Why 5 (Root Origin)**:
   - Missing dedicated `browser_search(query, engine)` tool and absence of explicit "Rosie" wake-word gating directives.

---

### 2. Permanent Anti-Recurrence Remedy
1. **Dedicated Direct Browser Search Tool (`browser_search`)**:
   - Implemented `browser_search(query, engine="wikipedia")` in `backend/tools/browser_tools.py`. It constructs direct URL queries (e.g. `https://en.wikipedia.org/wiki/Special:Search?search=...`), navigates the visible desktop browser straight to the article, extracts the lead paragraphs, and returns the rich summary.
2. **Wake-Word & Direct-Address Gating ("Rosie" / "ROSY")**:
   - Injected Directive #1 into `backend/agent/persona.py` ordering ROSY to remain 100% completely silent unless explicitly addressed by name ("Rosie", "ROSY", "Hey Rosie", "Rosie, ...").
3. **Telemetry Lifecycle Badges**:
   - Implemented `after_tool_callback` and `on_tool_error_callback` in `backend/agent/rosy_agent.py` to dynamically transition UI telemetry badges from `executing` to `completed` in green.


---

## Incident: PyWebView Solid Charcoal Background Box (`#202020`) in Windows Dark Mode

### 1. 5 Whys Root-Cause Diagnosis
1. **Why 1 (Symptom)**: The floating desktop widget appeared surrounded by an opaque dark gray box (`#202020`) instead of being transparent on the user's desktop wallpaper.
2. **Why 2 (Direct Mechanism)**: The Windows Forms container hosting Edge WebView2 painted an opaque background fill.
3. **Why 3 (Underlying Condition)**: Windows 11 dark theme automatically styles WinForms `Form.BackColor = Color [Control]` (which resolves to dark gray `#202020`), and `CoreWebView2Controller` per-pixel alpha blending is overridden by the host form's paint message.
4. **Why 4 (Systemic Gap)**: Setting `transparent=True` in PyWebView configures the WebView2 controller's `DefaultBackgroundColor = Color.Transparent`, but does not configure the parent WinForms native window styles or extend the Desktop Window Manager (DWM) glass frame.
5. **Why 5 (Root Origin)**: WinForms requires explicitly calling `DwmExtendFrameIntoClientArea(hwnd, -1)` and marshaling `SetStyle(SupportsTransparentBackColor, True)` and `form.BackColor = form.TransparencyKey = Color.FromArgb(255, 1, 2, 3)` strictly on the UI STA thread.

### 2. Permanent Anti-Recurrence Remedy
1. **Environment Pre-Configuration (`run_desktop.py`)**:
   - Set `os.environ["WEBVIEW2_DEFAULT_BACKGROUND_COLOR"] = "0"` and `--autoplay-policy=no-user-gesture-required` before WebView2 controller initialization.
2. **Win32 DWM Glass Frame Extension (`backend/desktop/app_window.py`)**:
   - Implemented `DwmExtendFrameIntoClientArea(hwnd, MARGINS(-1, -1, -1, -1))` extending desktop window manager composition into the entire client rect.
3. **UI-Thread Safe WinForms Chroma Keying**:
   - Marshaled Form styling onto the WinForms STA thread via `form.BeginInvoke(Action(_do_apply))` setting `SupportsTransparentBackColor` and `form.BackColor = form.TransparencyKey = Color.FromArgb(255, 1, 2, 3)`.

---

## Incident: Unhandled Exception `#00000000 is not a valid hex triplet color` Crash on Startup

### 1. 5 Whys Root-Cause Diagnosis
1. **Why 1 (Symptom)**: Launching `ROSY.exe` crashed immediately with dialog: `Failed to execute script 'run_desktop' due to unhandled exception: #00000000 is not a valid hex triplet color`.
2. **Why 2 (Direct Mechanism)**: `webview.create_window()` raised `ValueError` inside `run_desktop.py`.
3. **Why 3 (Underlying Condition)**: An 8-character RGBA hex color (`#00000000`) was passed to `background_color` in an attempt to configure transparency.
4. **Why 4 (Systemic Gap)**: PyWebView internally validates `background_color` against a strict 6-character hex triplet regex (`^#[0-9a-fA-F]{6}$`) and explicitly rejects 8-character RGBA strings.
5. **Why 5 (Root Origin)**: Developer confusion regarding PyWebView's color contract, which requires 6-character hex for initialization while transparency is handled via `transparent=True` and Win32 DWM/Chroma keys.

### 2. Permanent Anti-Recurrence Remedy
1. **Strict 6-Character Hex Invariant**: Always pass valid 6-char hex `#010203` to `background_color` in `webview.create_window()`.
2. **Unit & Ast Test Invariant**: Enforced via `tests/test_desktop_transformation.py` verifying valid hex strings across all window instantiations.

---

## Incident: Window Un-Draggable & Mouse Capture Dropping in Edge Chromium

### 1. 5 Whys Root-Cause Diagnosis
1. **Why 1 (Symptom)**: The user could not move or drag the floating companion window across the screen, or dragging dropped immediately after moving the mouse rapidly.
2. **Why 2 (Direct Mechanism)**: Standard HTML `mousedown` / `mousemove` events lost target focus when the pointer moved outside the rose container, and Win32 `ReleaseCapture()` failed to engage.
3. **Why 3 (Underlying Condition)**: Edge Chromium encapsulates user events inside a child HWND (`Chrome_RenderWidgetHostHWND`), swallowing standard `WM_NCLBUTTONDOWN` non-client hit-test messages. Calling `user32.ReleaseCapture()` from Python failed because PyWebView's JS bridge runs on background thread pool threads.
4. **Why 4 (Systemic Gap)**: Mouse events without pointer capture terminate when the physical cursor moves faster than the DOM element's repaint cycle.
5. **Why 5 (Root Origin)**: Lack of native HTML5 Pointer Capture API (`setPointerCapture`) and lack of physical DPI coordinate scaling.

### 2. Permanent Anti-Recurrence Remedy
1. **Pointer Capture Delta Tracking (`frontend/widget.html`)**:
   - Bound `pointerdown`, `pointermove`, and `pointerup` to `#widgetDock`, `#roseContainer`, and `#companionCanvas`.
   - Invoked `e.target.setPointerCapture(e.pointerId)` on `pointerdown` to lock hardware cursor tracking to the element even if swept across the entire screen.
2. **Physical DPI Coordinate Scaling (`backend/desktop/app_window.py`)**:
   - Dispatched relative offsets `(dx, dy)` to `move_window_by(dx, dy)` and multiplied by the monitor's DPI scaling factor (`phys_dx = int(round(dx * scale))`).
   - Marshaled window translation onto the WinForms STA thread via `form.BeginInvoke(Action(_do_move))`.

---

## Incident: Side Controls Menu Cut Off / Clipped at Display Edge

### 1. 5 Whys Root-Cause Diagnosis
1. **Why 1 (Symptom)**: When clicking "Controls", the side menu expanded beyond the right border of the monitor, clipping settings options and rendering them un-clickable.
2. **Why 2 (Direct Mechanism)**: The companion and controls were hosted inside a single monolithic PyWebView window that expanded from 390px to 710px width.
3. **Why 3 (Underlying Condition)**: When the companion was parked near the right screen edge (e.g., $X = 1600$ on a 1920-width monitor), expanding to 710px pushed the right edge to $1600 + 710 = 2310 > 1920$.
4. **Why 4 (Systemic Gap)**: Single-window architecture cannot adaptively split or position its controls without resizing its primary companion canvas.
5. **Why 5 (Root Origin)**: Coupling the controls menu inside the primary companion DOM rather than decoupling into an independent popout window.

### 2. Permanent Anti-Recurrence Remedy
1. **Decoupled Two-Window Architecture (`backend/desktop/app_window.py`)**:
   - Created dedicated `menu_window` (290x440px) loading `frontend/menu.html` served at `/menu`.
2. **Adaptive Screen-Edge Collision Detection (`_position_menu_window`)**:
   - Dynamically inspects monitor work area: if `widget_x + widget_width + 10 + menu_width > screen_width`, places the menu to the left (`widget_x - menu_width - 10`); otherwise places it to the right (`widget_x + widget_width + 10`).
3. **High-Tech Obsidian Glass Theme (`frontend/menu.html`)**:
   - Styled with deep obsidian glass card (`rgba(11, 17, 32, 0.96)`), glowing cyan border (`#38bdf8`), size slider, surface frost toggle, palette swatches, and strictly zero emojis.

---

## Incident: Missing Module `chromadb.api.rust` / Rust Extension Fallback

### 1. 5 Whys Root-Cause Diagnosis
1. **Why 1 (Symptom)**: Application logged `ModuleNotFoundError: No module named 'chromadb.api.rust'` during memory initialization.
2. **Why 2 (Direct Mechanism)**: ChromaDB v0.6+ attempts to load optional compiled rust bindings (`chromadb_rust_bindings`) for accelerated indexing.
3. **Why 3 (Underlying Condition)**: Pre-compiled Rust extension binaries for Windows were missing or incompatible with the local Python environment.
4. **Why 4 (Systemic Gap)**: Lack of a defensive fallback in the vector store wrapper allowed the missing optional C/Rust extension to surface as an error.
5. **Why 5 (Root Origin)**: Native C++/Rust binary packaging variations across different Windows platforms.

### 2. Permanent Anti-Recurrence Remedy
1. **Defensive Rust Binding Fallback (`backend/memory/vector_store.py`)**:
   - Wrapped ChromaDB initialization in a try/except catching `ModuleNotFoundError` and `ImportError` on rust extensions, falling back automatically to pure-Python SQLite/ONNX execution.
2. **Zero Memory Disruption**: Both SQLite WAL facts and ONNX MiniLM vector embeddings persist and search without requiring compiled Rust wheels.

---

## Incident: Chrome `--no-sandbox` Security Warning Banner & Parallel Browser Focus Disruption

### 1. 5 Whys Root-Cause Diagnosis
1. **Why 1 (Symptom)**: Google Chrome displayed a security warning banner stating `"You are using an unsupported command-line flag: --no-sandbox. Stability and security will suffer."`, and opening automation disturbed the user's parallel personal browser window (Gmail).
2. **Why 2 (Direct Mechanism)**: Playwright's persistent Chromium context launched with `--no-sandbox`, and `bring_app_to_foreground("chrome")` matched any open Chrome window by name rather than the automation page title.
3. **Why 3 (Underlying Condition)**: Playwright defaults `chromium_sandbox=False` unless explicitly enabled, injecting `--no-sandbox` into Chrome's CLI flags. Window enumeration lacked an explicit application exclusion list for personal user tabs.
4. **Why 4 (Systemic Gap)**: Lack of dedicated flags in `launch_persistent_context` to suppress unneeded arguments and lack of title-targeted Win32 focus filtering.
5. **Why 5 (Root Origin)**: Relying on generic process name matching (`"chrome"`) rather than precise HWND title filtering (`specific_title`) and failing to pass `chromium_sandbox=True` with `ignore_default_args=["--no-sandbox"]`.

### 2. Permanent Anti-Recurrence Remedy
1. **Full Chromium Sandbox Enforcement (`backend/tools/browser_tools.py`)**:
   - Configured `chromium_sandbox=True` and `ignore_default_args=["--no-sandbox"]` in `launch_persistent_context`. The warning banner is permanently removed.
2. **Personal Tab Exclusion & Title Targeting (`backend/tools/browser_tools.py` & `backend/tools/desktop_tools.py`)**:
   - `bring_browser_to_foreground()` strictly targets the automation page's `specific_title`.
   - `bring_app_to_foreground` enforces an exclusion list skipping user windows containing `"gmail"`, `"mail.google"`, `"inbox"`, `"google workspace"`, and `"outlook"`.

---

## Incident: WinForms TransparencyKey Click-Through ("Refresh" Button) & Side Menu Routing

### 1. 5 Whys Root-Cause Diagnosis
1. **Why 1 (Symptom)**: Right-clicking the companion either showed the Windows Desktop wallpaper context menu (with "Refresh") or did nothing, and the side menu failed to open.
2. **Why 2 (Direct Mechanism)**: Transparent pixels in WinForms pass clicks through to the underlying desktop via `LWA_COLORKEY` (`HTTRANSPARENT`), while right-clicks on the rose dispatched `DesktopApi.toggle_controls_menu()` which called a non-existent JavaScript function `window.toggleSideMenu`.
3. **Why 3 (Underlying Condition)**: `DesktopApi.toggle_controls_menu()` executed `eval_js("if (window.toggleSideMenu) window.toggleSideMenu();")` instead of delegating to `DesktopAppManager.toggle_controls_menu()`.
4. **Why 4 (Systemic Gap)**: Disconnection between the multi-window popout architecture (`menu.html` in `menu_window`) and the internal API bridge.
5. **Why 5 (Root Origin)**: Incomplete delegation in `DesktopApi` where methods were left calling stubs rather than triggering the popout window manager.

### 2. Permanent Anti-Recurrence Remedy
1. **Clean API Bridge Delegation (`backend/desktop/app_window.py`)**:
   - `DesktopApi.toggle_controls_menu()`, `close_controls_menu()`, and `show_context_menu()` directly invoke `self._manager.toggle_controls_menu()` and `self._manager.close_controls_menu()`.
2. **Dedicated Popout Side Menu (`frontend/menu.html`)**:
   - Loads the standalone 290x440px glass menu card with zero emojis, high-contrast cyan typography, smooth/hard frost toggles, and size slider.
3. **Event Propagation & Context Menu Hook (`frontend/widget.html`)**:
   - Bound `contextmenu` on `window`, `#roseContainer`, `#companionCanvas`, and `#widgetDock` to call `window.pywebview.api.toggle_controls_menu()` directly.
4. **Boundary Clamp Deactivation (`backend/desktop/app_window.py`)**:
   - Eradicated recursive `form.LocationChanged += on_location_changed` which was trapping window movement. Added native Win32 `start_drag()` and 1:1 screen pixel tracking in `move_window_by()`.

---

## Incident: YouTube Ad Skip Redirecting to Google Sign-In Page

### 1. 5 Whys Root-Cause Diagnosis
1. **Why 1 (Symptom)**: Asking ROSY to skip a YouTube video ad redirected the browser to `accounts.google.com/v3/signin`.
2. **Why 2 (Direct Mechanism)**: A generic click matched a promotional card overlay or YouTube's top-right "Sign in" button instead of the video ad skip button.
3. **Why 3 (Underlying Condition)**: Sponsored ad cards on YouTube display prominent links and buttons that catch text-based coordinate click searches.
4. **Why 4 (Systemic Gap)**: Lack of a dedicated player-aware `browser_skip_ad()` tool that queries YouTube's internal player controls directly.
5. **Why 5 (Root Origin)**: Relying on generic OCR/coordinate clicking across web content rather than executing dedicated DOM queries against YouTube player elements (`.ytp-skip-ad-button`, `.ytp-ad-skip-button-modern`) or setting `video.currentTime = video.duration`.

### 2. Permanent Anti-Recurrence Remedy
1. **Dedicated YouTube Ad Skip Engine (`backend/tools/browser_tools.py`)**:
   - Implemented `browser_skip_ad()` which directly locates and clicks YouTube's skip button selectors (`.ytp-skip-ad-button`, `.ytp-ad-skip-button-modern`, `button.ytp-ad-skip-button-modern`, `[id^="skip-button"] button`).
   - If an unskippable ad is running, it fast-forwards `video.currentTime = video.duration || 9999;` to finish the ad instantly without clicking any links.
2. **DDAE Voice Routing (`backend/tools/desktop_tools.py` & `backend/main.py`)**:
   - Mapped "skip ad", "skip the ad", "skip this ad", "skip ads" directly to `browser_skip_ad()`.

---

## Incident: Chrome Security Warning Banner (`--disable-blink-features=AutomationControlled`)

### 1. 5 Whys Root-Cause Diagnosis
1. **Why 1 (Symptom)**: Chrome displayed: `"You are using an unsupported command-line flag: --disable-blink-features=AutomationControlled. Stability and security will suffer."`.
2. **Why 2 (Direct Mechanism)**: The CLI argument `--disable-blink-features=AutomationControlled` was passed in `launch_args`.
3. **Why 3 (Underlying Condition)**: Modern versions of Chromium explicitly detect this flag and display an amber security banner to alert users.
4. **Why 4 (Systemic Gap)**: Outdated stealth practice of passing CLI flags rather than injecting JavaScript prototype overrides.
5. **Why 5 (Root Origin)**: Including deprecated flags in Playwright launch configurations.

### 2. Permanent Anti-Recurrence Remedy
1. **Flag Removal & In-Page Masking (`backend/tools/browser_tools.py`)**:
   - Removed `--disable-blink-features=AutomationControlled` from CLI args.
   - Masked `navigator.webdriver` via `context.add_init_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined})")`.

---

## Incident: Desktop Companion Showing on Taskbar & Closing on Taskbar Dismissal

### 1. 5 Whys Root-Cause Diagnosis
1. **Why 1 (Symptom)**: ROSY appeared as a standard application window button on the Windows Taskbar with a window preview thumbnail, and closing it killed the companion.
2. **Why 2 (Direct Mechanism)**: WinForms Forms register on the taskbar by default unless `ShowInTaskbar = False` is set.
3. **Why 3 (Underlying Condition)**: The companion window was treated as a top-level application window rather than a background desktop companion.
4. **Why 4 (Systemic Gap)**: Lack of explicit taskbar gating distinguishing companion widgets from dashboard windows.
5. **Why 5 (Root Origin)**: Relying on default window creation properties without enforcing `skipTaskbar: true` (Electron) or `form.ShowInTaskbar = False` (WinForms).

### 2. Permanent Anti-Recurrence Remedy
1. **Zero-Taskbar Companion Invariant (`desktop_electron/main.js` & `backend/desktop/app_window.py`)**:
   - In Electron: `companionWindow` and `menuWindow` have `skipTaskbar: true`. They never appear on the taskbar and operate 100% in the background.
   - In WinForms: Taskbar suppression is applied via Win32 `WS_EX_TOOLWINDOW` without triggering `RecreateHandle()`.
   - In Settings: `settingsWindow` has `skipTaskbar: false`, appearing on the taskbar only when the user explicitly opens settings. Closing settings hides the window (`hide()`) while the companion remains alive.

---

## Incident: Double-Clicking ROSY.exe Has No Response (WinForms ShowInTaskbar RecreateHandle & Orphaned Mutex)

### 1. 5 Whys Root-Cause Diagnosis
1. **Why 1 (Symptom)**: Double-clicking `ROSY.exe` in Windows Explorer results in zero response, no window opens, and the process exits silently.
2. **Why 2 (Direct Mechanism)**: An existing orphaned background `ROSY.exe` process was holding `ROSY_DESKTOP_SINGLE_INSTANCE_MUTEX`, causing the new process to hit `ERROR_ALREADY_EXISTS` and exit.
3. **Why 3 (Underlying Condition)**: The previous instance had failed to display its WebView2 window and was left running headless in the background because WebView2 threw `0x80004004 (E_ABORT): Operation aborted`.
4. **Why 4 (Systemic Gap)**: In WinForms, assigning `form.ShowInTaskbar = False` after handle creation forces .NET to execute `RecreateHandle()`, destroying and recreating the Form's HWND while `InitCoreWebView2Async` is in-flight, aborting the COM controller.
5. **Why 5 (Root Origin)**: Using .NET managed property mutation (`Form.ShowInTaskbar`) that triggers HWND recreation instead of mutating extended window styles via Win32 `SetWindowLongPtr(hwnd, GWL_EXSTYLE, WS_EX_TOOLWINDOW)`.

### 2. Permanent Anti-Recurrence Remedy
1. **Win32 Extended Style Taskbar Suppression (`backend/desktop/app_window.py`)**:
   - Replaced `form.ShowInTaskbar = False` with `user32.SetWindowLongW(hwnd, -20, style | WS_EX_TOOLWINDOW)`. The HWND is never destroyed, allowing WebView2 to initialize with zero `E_ABORT` exceptions.
2. **Resilient Single-Instance Mutex Fallback (`run_desktop.py`)**:
   - If `ERROR_ALREADY_EXISTS` occurs and `FindWindowW` returns no window, the launcher checks backend health and continues initialization instead of silently terminating.
3. **Process Tree Termination (`scripts/test_exe_health.py`)**:
   - Tests now invoke `taskkill /F /T /PID` to cleanly eradicate PyInstaller parent and child processes simultaneously.

---

## Incident: Cursor Drag-Lock Selection, "Not-Allowed" Drop Cursor, and Trackpad Two-Finger Rapid Menu Flashing

### 1. 5 Whys Root-Cause Diagnosis
1. **Why 1 (Symptom)**: Single tap behaved like double tap, hovering over text automatically selected it, the cursor displayed a "not allowed" 🚫 symbol when trying to refresh pages, and tapping the trackpad with two fingers opened the side menu and immediately closed it.
2. **Why 2 (Direct Mechanism)**: 
   - Two-finger tap (right click) triggered `mouseup` (`button === 2`), DOM `contextmenu`, and Electron `webContents.on('context-menu')` simultaneously; each independently called `toggle_controls_menu()`, resulting in a triple-toggle (open -> close -> open/close).
   - Moving over text triggered selection and showed `cursor: not-allowed` because `isDraggingWindow` and `pointerCapture` remained stuck in an active drag state after clicks without fail-safe release on blur or lostpointercapture, and native HTML5 `dragstart` was unprevented.
3. **Why 3 (Underlying Condition)**:
   - The companion widget attached conflicting dragging mechanisms (`-webkit-app-region: drag`, `pointerdown`, `mousedown`, `mousemove` on window, and `setPointerCapture`) simultaneously on the same DOM elements.
   - Lack of debouncing on the IPC toggle handler and multiple redundant event listeners across child elements (`#roseContainer`, `#companionCanvas`, `#widgetDock`).
4. **Why 4 (Systemic Gap)**: Event coordination was un-debounced between the Electron C++ process and DOM listeners, and pointer events did not implement a universal fail-safe release handler.
5. **Why 5 (Root Origin)**: Redundant event listener stacking (`mouseup`, `contextmenu`, `pointerdown`, `mousedown`) during the desktop migration without single-source debounce gating.

### 2. Permanent Anti-Recurrence Remedy
1. **350ms Debounce & Single-Source Menu Toggle (`desktop_electron/main.js` & `frontend/widget.html`)**:
   - Added `toggleControlsMenuSafely()` in `desktop_electron/main.js` with a 350ms timestamp debounce window so rapid multi-events cannot double-toggle the menu window.
   - Bound only a single debounced `window.addEventListener("contextmenu")` in `frontend/widget.html`, completely removing the buggy `mouseup (button === 2)` listener and redundant element listeners.
2. **Universal Fail-Safe Pointer Capture Release (`frontend/widget.html`)**:
   - Replaced conflicting `mousedown` and `pointerdown` listeners with unified pointer events.
   - Added `releaseDraggingState()` attached to `pointerup`, `pointercancel`, `lostpointercapture`, `mouseup`, and `blur` to guarantee the cursor never stays stuck in a drag-selection state.
3. **HTML5 Drag-and-Drop Suppression (`frontend/widget.html`)**:
   - Added `window.addEventListener("dragstart", (e) => e.preventDefault())` to permanently eliminate the accidental "not allowed" 🚫 drop cursor on page elements and forms.
