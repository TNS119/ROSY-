# AGENT ROSY — The Complete Life Story (Head-to-Tail Textbook)

> **Welcome to ROSY's Complete Textbook**
> This book tells the complete life story of **ROSY (*Reactive Operating System*)**—from the very first line of code that runs when you double-click `ROSY.exe`, all the way to the 3D Crystal Rose floating on your screen, her live two-way voice, her 3-layer memory, her browser and desktop hands, and her packaging into a Windows app.
>
> **Rules Used Throughout This Book:**
> 1. **Simple English:** Every idea is explained clearly with zero confusing jargon. Whenever an unfamiliar technical word appears, you will see its meaning right next to it like `mutex (*Single-key room lock)`.
> 2. **The 5-Question Framework for Every Section:**
>    - **What is it?**
>    - **Why is it?**
>    - **How is it?** (exact line-by-line & block-by-block walkthrough with `#Lxx-Lyy` anchors)
>    - **Analogy**
>    - **What if it is missing at that place, at that time?**
> 3. **Visual Diagrams & Comparison Tables:** Every part includes **Mermaid flowcharts/sequence diagrams** and **comparison tables** so you can compare design choices and trace how every call flows.

---

## Master System Map: How All Parts of ROSY Work Together

```mermaid
flowchart TD
    User(["You (Voice, Mouse, Camera, Screen)"]) -->|"Left-drag / Right-click / Mic / Screen"| Electron["Electron Shell (desktop_electron/main.js)"]
    User -->|"Double-click ROSY.exe / python run_desktop.py"| Launcher["Launcher (run_desktop.py)"]
    Launcher -->|"1. Lock Mutex & Find Free Port"| FastAPI["FastAPI Backend (backend/main.py)"]
    Launcher -->|"2. Wait for /api/health & /widget -> Launch"| Electron

    subgraph Frontend["Visible Windows (Electron + HTML/JS)"]
        Widget["3D Crystal Rose (frontend/widget.html)"]
        Menu["Right-Click Popout (frontend/menu.html)"]
        Hub["Glass Settings Hub (frontend/index.html)"]
        AudioIn["Mic Capture 16kHz (pcm-processor.js)"]
        AudioOut["Voice Player 24kHz (pcm-player.js)"]
    end

    Electron --> Widget
    Electron --> Menu
    Electron --> Hub

    AudioIn -->|"WebSocket (*Live 2-way pipe) Binary PCM"| FastAPI
    Widget -->|"WebSocket JSON (Screen/Camera/State)"| FastAPI
    FastAPI -->|"24kHz Voice + Emotion Color + Transcripts"| AudioOut
    FastAPI -->|"Live State Sync"| Widget

    subgraph Brain["AI Brain & Guardrails"]
        Gateway["upstream() & downstream() (backend/main.py)"]
        Agent["ADK Agent + fast_tool_callback (rosy_agent.py)"]
        Persona["Persona & Zero-Hallucination Rules (persona.py)"]
    end

    FastAPI <--> Gateway
    Gateway <-->|"Bidirectional Streaming"| Gemini["Gemini Live API (gemini-3.1-flash-live-preview)"]
    Gateway <--> Agent
    Agent --> Persona

    subgraph Memory["Tri-Tier Memory"]
        SQL["Tier 1: SQLite / Postgres (sql_store.py)"]
        Vec["Tier 2: ChromaDB Vectors (vector_store.py)"]
        Bank["Tier 3: Episodic Distillation (memory_bank.py)"]
    end

    Agent <--> Memory
    Gateway <--> Memory

    subgraph Hands["Actuation & External Tools"]
        DDAE["DDAE Router & Windows Apps (desktop_tools.py)"]
        Browser["Playwright Guest Browser & YouTube (browser_tools.py)"]
        OCR["Sub-Region Zoom OCR (subregion_ocr.py)"]
        Sec["Security Permission Gate (permission_guard.py)"]
        MCP["MCP Client Stdio/HTTP (mcp_manager.py)"]
        Prod["Local To-Do / Calendar / Offline Mail (productivity_tools.py)"]
    end

    Gateway --> DDAE
    Agent --> Browser
    Agent --> OCR
    Agent --> MCP
    Agent --> Prod
    Browser --> Sec
    DDAE --> Sec
```

### Master Comparison: Why ROSY Uses Each Technology

| Component | What ROSY Uses | What Else Could Have Been Used | Why ROSY Chose This |
| :--- | :--- | :--- | :--- |
| **Desktop Window Shell** | Electron (`transparent: true`) | PyWebView / Tkinter / WinForms | PyWebView/Tkinter flicker or show ugly solid boxes around a 60 FPS 3D WebGL2 crystal; Electron gives true DirectComposition (*Windows pixel-perfect see-through compositing*) alpha transparency. |
| **Backend Server** | FastAPI + Uvicorn (`asyncio`) | Flask / Django (synchronous) | Flask waits turn-by-turn; FastAPI supports full-duplex (*Two-way at the exact same time*) WebSockets needed for live voice barge-in. |
| **Voice Pipeline** | Gemini Live API (`16kHz` up / `24kHz` down) | STT -> Text LLM -> TTS stitching | Stitching 3 separate models adds `2–4s` delay and cannot handle natural interruptions; Gemini Live streams audio natively in `<300ms`. |
| **Memory** | 3 Tiers (SQLite + ChromaDB + Gemini Flash) | Dumping raw chat logs into prompt | Raw chat logs overflow the prompt limit and forget older days; 3 tiers keep exact facts fast, meanings searchable, and sessions distilled. |
| **External Tools** | Custom JSON-RPC 2.0 MCP Client | Installing heavy `mcp` SDKs | Zero extra packages means `ROSY.exe` compiles cleanly with PyInstaller and connects to both Stdio and HTTP MCP servers. |

---

# Part I: Birth & Desktop Shell (How ROSY Wakes Up on Windows)

---

## Chapter 1: The Launcher & Single-Instance Guard

**File:** [`run_desktop.py`](file:///c:/Users/nikhi/Downloads/AGENT%20ROSY/run_desktop.py#L1-L260)

When you double-click `ROSY.exe` (or run `python run_desktop.py`), `run_desktop.py` is the **very first file** that executes. Nothing else—not the Crystal Rose, not the AI voice, not the Settings window—can start without it.

```mermaid
sequenceDiagram
    participant U as User (Double-click)
    participant L as run_desktop.py
    participant W as Windows OS (Mutex)
    participant F as FastAPI Thread
    participant E as Electron (electron.exe)

    U->>L: Launch ROSY
    L->>W: CreateMutexW("Local\\ROSY_DESKTOP_SINGLE_INSTANCE_MUTEX")
    alt Already Running (Error 183)
        W-->>L: Exists!
        L->>W: ShowWindow(SW_RESTORE) + SetForegroundWindow
        L-->>U: Exit duplicate launch cleanly
    else First Instance
        W-->>L: Lock Acquired
        L->>L: cleanup_stale_electron_processes()
        L->>L: find_available_port(8000..8019)
        L->>F: Start daemon thread -> uvicorn.Server.serve()
        loop Every 0.2s up to 15s
            L->>F: GET /api/health & GET /widget
        end
        F-->>L: 200 OK on both!
        L->>E: subprocess.run([electron.exe, desktop_electron], env={ROSY_BACKEND_URL})
        E-->>L: User clicks Exit ROSY -> Electron exits
        L->>L: cleanup_stale_electron_processes() + os._exit(0)
    end
```

### 1.1 Telemetry Suppression, Search Paths & Instant Logging (`#L17-L53`)

- **What is it?** The top setup block that prepares environment variables, Python import paths, file logging, and `.env` (*Secret settings file*) loading before `from backend.main import app` runs.
- **Why is it?**
  - Line `#L18` (`os.environ["ANONYMIZED_TELEMETRY"] = "False"`) stops ChromaDB from spawning background analytics threads that slow down exit or trigger firewall popups.
  - Lines `#L21-L24` add both `ROOT_DIR` and `Path(sys.executable).parent` to `sys.path` (*List of folders Python searches for imports*) because a frozen `.exe` (*Bundled program*) runs from a different folder than source code.
  - Lines `#L29-L44` define `FlushFileHandler`, which overrides Python's `FileHandler.emit()` to call `self.flush()` after every single log line into `rosy_desktop.log`.
  - Lines `#L47-L50` load `.env` with `override=False` (*Only fill missing keys, never overwrite keys already set in Windows*).
- **How is it?**
  - `#L26`: Checks `getattr(sys, "frozen", False)`—a special flag PyInstaller sets to `True` inside `ROSY.exe`—to decide whether `rosy_desktop.log` goes next to `ROSY.exe` or in the repo root.
  - `#L52-L53`: Only *after* `.env` and `sys.path` are ready does it run `import uvicorn` and `from backend.main import app`.
- **Analogy:** Turning on the car's dashboard recorder (`FlushFileHandler`), putting the map book on the passenger seat (`sys.path`), and checking the fuel key (`.env`) *before* turning the ignition key (`import backend.main`).
- **What if it is missing?**
  - Missing `#L21-L24`: `ROSY.exe` crashes immediately at `#L53` with `ModuleNotFoundError: No module named 'backend'`.
  - Missing `#L29-L32` (`self.flush()`): If ROSY crashes 1 second after launch, `rosy_desktop.log` would be empty (`0 KB`) because Windows holds unwritten log text in RAM.
  - Missing `#L47-L50`: `GEMINI_API_KEY` from `.env` would never load before `backend.agent.rosy_agent` initializes.

### 1.2 Single-Instance Mutex & Orphan Cleanup (`#L118-L172`)

- **What is it?** `acquire_single_instance_lock()` and `cleanup_stale_electron_processes()`.
- **Why is it?** If you double-click `ROSY.exe` while ROSY is already running, opening a second copy would create two Crystal Roses, fight over the microphone, and lock the SQLite database. Also, if a previous run crashed hard, a headless `electron.exe` could still be sitting in memory.
- **How is it?**
  - `#L119`: `_SINGLE_INSTANCE_MUTEX = None` is stored at **module global scope** (*Kept alive for the whole program*) so Python's garbage collector (*Automatic memory cleaner*) does not delete the handle and accidentally unlock it!
  - `#L135-L138`: Calls Windows `kernel32.CreateMutexW(None, False, "Local\\ROSY_DESKTOP_SINGLE_INSTANCE_MUTEX")` and checks `kernel32.GetLastError() == 183` (`ERROR_ALREADY_EXISTS`).
  - `#L140-L146`: If already running, finds the existing window by title (`"ROSY"` or `"ROSY: Multimodal AI Agent"`), un-minimizes it (`ShowWindow(hwnd, 9)`), brings it to front (`SetForegroundWindow(hwnd)`), and returns `False` so `#L178-L180` exits cleanly.
  - `#L153-L171`: Loops over all OS processes via `psutil.process_iter(["pid", "name", "cmdline"])`, skips its own `pid`, and kills any `electron` process whose command line contains `desktop_electron` or `rosy`.
- **Analogy:** A single-key locker room. The first person puts the key in their pocket (`_SINGLE_INSTANCE_MUTEX`). The second person sees the door is locked, knocks to bring the first person to the window, and leaves.
- **What if it is missing?** Rapidly clicking `ROSY.exe` twice launches two competing backends and two floating roses, causing port/DB conflicts and echo in the mic.

### 1.3 Dynamic Port Finder, Daemon Server & Dual Health Check (`#L56-L115`, `#L185-L202`)

- **What is it?** `find_available_port()`, `start_fastapi_server()`, and `wait_for_server_healthy()`.
- **Why is it?** Another program on your laptop (like a web dev server) might already be using port `8000`. And Electron must NOT open `widget.html` until FastAPI is actually ready to serve both `/api/health` and `/widget`.
- **How is it?**
  - `#L56-L67`: Loops `p` from `8000` to `8019`, opens a TCP socket (`socket.AF_INET, socket.SOCK_STREAM`), sets `SO_REUSEADDR`, and tries `s.bind((host, p))`. The first port that doesn't throw `OSError` is returned.
  - `#L70-L91`: Inside a `daemon=True` thread (`#L190-L196`), creates a fresh `asyncio.new_event_loop()`, sets `uvicorn.Config(app=app, host=host, port=port, log_level="warning", access_log=False)`, and calls `loop.run_until_complete(server.serve())`.
  - `#L94-L115`: Polls `http://127.0.0.1:<port>/api/health` AND `/widget` every `0.2s` up to `15s`, returning `True` only when both return HTTP `200`.
- **Comparison Table — Thread & Exit Choices in `run_desktop.py`:**

| Choice | What It Does | Why ROSY Uses It | What If We Used the Alternative? |
| :--- | :--- | :--- | :--- |
| `daemon=True` thread (`#L194`) | Background thread dies automatically when main program exits | Keeps FastAPI alive while Electron runs, without blocking shutdown | A non-daemon thread (`daemon=False`) would hang Python forever after Electron closes |
| `os._exit(0)` (`#L256`) | Immediate OS-level process termination | Kills stubborn C++/ChromaDB/Playwright background threads cleanly | `sys.exit(0)` waits for all non-daemon C-extension threads and leaves zombie `ROSY.exe` processes |
| `find_available_port(8000..8019)` | Picks the first free port | Prevents crash if port 8000 is busy | Hardcoding `8000` crashes with `Address already in use` |

- **What if it is missing?** Without `wait_for_server_healthy()`, Electron would load `http://127.0.0.1:8000/widget` milliseconds before Uvicorn finishes binding, showing an empty white error page.

### 1.4 Launching Electron & Zero-Zombie Shutdown (`#L204-L257`)

- **What is it?** Searches for `desktop_electron/` and `electron.exe`, injects `ROSY_BACKEND_URL` into `env`, runs `subprocess.run(cmd)`, and cleans up in `finally:`.
- **How is it?**
  - `#L205-L212`: Checks `ROOT_DIR / "desktop_electron"`, `Path(sys.executable).parent / "desktop_electron"`, and `ROOT_DIR.parent / "desktop_electron"`.
  - `#L218-L236`: Looks for bundled `desktop_electron/node_modules/electron/dist/electron.exe` first, falling back to `shutil.which("electron")` or `npx`.
  - `#L239-L247`: Copies `os.environ`, sets `env["ROSY_BACKEND_URL"] = f"http://{host}:{port}"`, and blocks on `subprocess.run(cmd, env=env, cwd=str(ROOT_DIR))` until the user exits Electron.
  - `#L253-L256`: Runs `cleanup_stale_electron_processes()` and `os._exit(0)`.

---

## Chapter 2: The Electron Native Shell & IPC Nervous System

**Files:** [`desktop_electron/main.js`](file:///c:/Users/nikhi/Downloads/AGENT%20ROSY/desktop_electron/main.js#L1-L790), [`desktop_electron/preload.js`](file:///c:/Users/nikhi/Downloads/AGENT%20ROSY/desktop_electron/preload.js#L1-L27), [`backend/desktop/hotkeys.py`](file:///c:/Users/nikhi/Downloads/AGENT%20ROSY/backend/desktop/hotkeys.py#L1-L82), [`backend/desktop/system_tray.py`](file:///c:/Users/nikhi/Downloads/AGENT%20ROSY/backend/desktop/system_tray.py#L1-L128)

### 2.1 Why Electron & Three-Window Architecture (`desktop_electron/main.js#L12-L44`, `#L120-L360`)

- **What is it?** Electron boots Chromium in desktop mode and manages 3 specialized windows:
  1. **`companionWindow`** (`width: 200`, `height: 270`, `transparent: true`, `frame: false`, `alwaysOnTop: true`, `skipTaskbar: true`, `backgroundThrottling: false`): Hosts `/widget` (the floating 3D Crystal Rose).
  2. **`menuWindow`** (`transparent: true`, `frame: false`, `skipTaskbar: true`, `show: false`): Hosts `/menu` (right-click obsidian glass menu, auto-hides on `blur`).
  3. **`settingsWindow`** (`1280x850`, `frame: true`, `transparent: false`, `skipTaskbar: false`): Hosts `/` (`frontend/index.html`). Lazy-loaded only when opened, and destroyed (`settingsWindow = null`) on close to free ~80 MB RAM!
- **Why is it?**
  - `#L13`: `app.commandLine.appendSwitch('autoplay-policy', 'no-user-gesture-required')` allows ROSY's voice (`PCMPlayer`) to play the startup greeting automatically without requiring you to click first.
  - `backgroundThrottling: false` on `companionWindow` ensures the 3D shader and microphone WebSocket never pause when you click into another app like Chrome or Word.
- **Analogy:** A theater stage: the star actor (`companionWindow`) stays visible on stage at all times; the quick tool belt (`menuWindow`) pops out beside her on right-click; and the backstage control room (`settingsWindow`) is only powered on when you ask to see it.
- **What if it is missing?** If `backgroundThrottling` were `true`, ROSY's voice and Crystal Rose would freeze whenever you focused another window. If `skipTaskbar` were `false` on `companionWindow`, an extra blank icon would clutter your Windows taskbar.

### 2.2 The Secure IPC Bridge (`desktop_electron/preload.js#L1-L27` & `main.js#L477-L610`)

- **What is it?** `preload.js` uses `contextBridge.exposeInMainWorld('electronAPI', api)` to expose safe helper functions to the web pages (`widget.html`, `menu.html`, `index.html`).
- **Why is it?** With `contextIsolation: true` and `nodeIntegration: false`, browser JavaScript cannot touch OS files or move native windows directly—preventing malicious scripts from hijacking your PC.
- **How is it?**
  - `toggle_controls_menu()`, `open_settings()`, `set_widget_size(val)`, `eval_widget_js(code)`, `move_window_by(dx, dy)`, `exit_app()`, `notify_state_update(state)`, and `on_state_sync(callback)`.
  - In `main.js#L497-L506`, `notify-state-update` saves `currentTint`, `isAdaptiveColor`, `isMicrophoneMuted`, `isStandbyActive`, `isCameraActive`, and `isScreenActive`, then calls `syncStateToAllWindows()` (`#L30-L44`) to push `companion-state-sync` to both `menuWindow` and `settingsWindow`.
  - In `main.js#L509-L538`, `set-widget-size` clamps size between `150px` and `400px`, keeps the bottom-right corner anchored (`curX + (oldW - val)`), clamps within `display.workArea` (*Screen minus taskbar*), and updates `companionWindow` bounds + `rosyVisualEngine.setScale(val)`.
- **What if it is missing?** Dragging the rose wouldn't move the window, changing color in Settings wouldn't update the floating rose, and resizing could push ROSY off the edge of your monitor.

### 2.3 Unblockable Exit, Global Hotkeys & System Tray (`main.js#L46-L92`, `hotkeys.py`, `system_tray.py`)

- **What is it?**
  - `exitAppCompletely()` (`main.js#L46-L92`) destroys the tray, unregisters shortcuts, strips `close` handlers (`win.removeAllListeners('close')`), destroys every window, calls `app.quit()`, and forces `process.exit(0)` after `100 ms`.
  - `backend/desktop/hotkeys.py` (`#L26-L82`): Registers system-wide `Alt + Space` using Windows `user32.RegisterHotKey` on a dedicated Win32 message-loop thread (`GetMessageW`) and cleanly unregisters on `stop()`.
  - `backend/desktop/system_tray.py` (`#L14-L128`): Loads `assets/rosy_icon.png` (or draws a cyan circle fallback) and runs a `pystray` tray menu with strictly plain-text labels (`"Show Widget"`, `"Open Settings"`, `"Mute Microphone"`, `"Standby Mode"`, `"Exit ROSY"` — zero emojis per User Rule 4).
- **What if it is missing?** Without `removeAllListeners('close')` in `exitAppCompletely()`, hidden windows would cancel shutdown and keep ROSY running invisibly after you clicked Exit.

---

# Part II: The Living Visuals & Voice Pipeline (Frontend)

---

## Chapter 3: The 3D Crystal Rose & Living Water Shader

**Files:** [`frontend/widget.html`](file:///c:/Users/nikhi/Downloads/AGENT%20ROSY/frontend/widget.html#L1-L1768), [`frontend/menu.html`](file:///c:/Users/nikhi/Downloads/AGENT%20ROSY/frontend/menu.html#L1-L308), [`frontend/companion.js`](file:///c:/Users/nikhi/Downloads/AGENT%20ROSY/frontend/companion.js#L1-L343)

```mermaid
flowchart TD
    Frame["Every Animation Frame (60 FPS)"] --> CheckVoice{"Is ROSY Speaking? (pcmPlayer.getRMS)"}
    CheckVoice -->|"Yes (rms > 0.03)"| Shimmer["Modulate Brightness + Water Ripple (uRipple)"]
    CheckVoice -->|"No"| Idle["Calm Grounded Anchor (idleBreathe = 0.0)"]

    Shimmer --> ColorPriority
    Idle --> ColorPriority

    subgraph ColorPriority["3-Priority Color Decision (widget.html#L845-L885)"]
        P1{"1. User Emotion? (userEmotionRgb)"} -->|"Yes"| C1["Crimson / Blush / Indigo / Emerald"]
        P1 -->|"No"| P2{"2. Active Task? (taskContextRgb)"}
        P2 -->|"Yes"| C2["Heavy = Ruby Red / Search = Cobalt Blue"]
        P2 -->|"No"| P3{"3. Adaptive Time-of-Day? (adaptiveColor)"}
        P3 -->|"True"| C3["Morning Sky / Afternoon Azure / Night Sapphire"]
        P3 -->|"False (Locked)"| C4["Manual Swatch (state.tint)"]
    end

    ColorPriority --> Shader["WebGL2 Raymarching Fragment Shader"]
    Shader -->|"Outside Rose + uTransparentBg > 0.5"| Alpha0["vec4(0,0,0,0) -> See-Through Desktop"]
    Shader -->|"Inside Rose"| Glass["Refract Light + Inner ROSY Core + dynLight"]
```

### 3.1 WebGL2 Raymarching Shader (`frontend/widget.html#L180-L537`)

- **What is it?** A GPU (*Graphics card*) program written in GLSL (*OpenGL Shading Language*) that draws ROSY's 5-petal 3D Crystal Rose without loading any external `.obj` or `.fbx` 3D model file.
- **Why is it?** Pre-made 2D PNGs look flat and cannot bend background light, frost over, or smoothly shift color. Raymarching (*Sending an invisible light ray from every screen pixel to measure distance to a math shape*) creates real glass refraction, specular highlights, and living water ripples inside a tiny HTML file.
- **How is it?**
  - `traceOutside(uCamPos, rd)` (`#L350+`): Steps along each pixel's ray `rd` using `sdOuterVolume(p)` until it hits the outer crystal surface (`d < HIT_EPS`), or returns `-1` if the ray misses the rose.
  - `#L509-L513`: If `t < 0.0` (ray missed) and `uTransparentBg > 0.5`, it immediately outputs `fragColor = vec4(0.0, 0.0, 0.0, 0.0)` so Windows DirectComposition shows your desktop right through the empty area.
  - `#L520-L527`: If `t >= 0.0` (ray hit crystal), it splits Red, Green, and Blue rays with slightly different `uIOR` (*Index of Refraction — how strongly glass bends light*) values (`uIOR - uDispersion`, `uIOR`, `uIOR + uDispersion`) to create realistic rainbow prism dispersion!
  - `sampleEnv(rd)` (`#L326-L348`): Computes studio sky/horizon/ground reflections mixed `85%` with `uTint` over neutral darks (`vec3(0.02)`, `vec3(0.06)`), plus `dynLight` (`0.55 + 0.45 * state.currentRgb` at `#L971-L976`).
  - `acesFilmic(col)` (`#L492-L499`) + `pow(col, vec3(1.0 / 2.2))` (`#L534-L535`): Applies cinematic filmic tone-mapping (*Prevents bright highlights from clipping to harsh white*) and gamma correction.
- **Comparison Table — 3D Visual Rendering Approaches:**

| Approach | File Used | Pros | Cons / Why Not Primary |
| :--- | :--- | :--- | :--- |
| **WebGL2 Raymarching Shader** | `frontend/widget.html` | Real glass refraction, prism dispersion, frost caustics, zero external 3D assets | Uses GPU fragment math (capped to `1.25 DPR` at `#L893` to protect laptop battery) |
| **HTML5 2D Canvas Orb** | `frontend/companion.js` | Ultra-lightweight 2D fog particles & shockwave rings | Flat 2D look, no 3D crystal petals or glass refraction |
| **Static PNG / GIF Sprite** | *(Not used)* | Zero GPU cost | Blurry when resized (`150px–400px`), cannot blend colors smoothly |

- **What if it is missing?** If `uTransparentBg` check at `#L510` is missing, you get a solid dark square behind the rose. If `uTint` were mixed with hardcoded cyan instead of neutral studio darks, selecting **Midnight** (`#18181b`) would still look cyan.

### 3.2 Priority Color Engine & Manual Lock (`frontend/widget.html#L845-L890`, `#L1011-L1020`, `#L1736-L1755`)

- **What is it?** The real-time color state machine inside `widget.html`.
- **Why is it?** ROSY should automatically reflect your mood or task difficulty, *unless* you explicitly choose a color in Settings or the right-click menu—in which case your manual choice must win immediately.
- **How is it?**
  - `#L849-L871`: Evaluates `userEmotionRgb` -> `taskContextRgb` -> `window.taskContextTint` -> `isThinkingOrExecuting` -> `adaptiveColor` (time-of-day) -> manual `state.tint`.
  - `#L873-L875`: When `isStandbyMode` is `true`, shifts smoothly to Obsidian Navy (`[0.08, 0.32, 0.50]`).
  - `#L1011-L1019` (`setTint(hex)`): Clears `state.userEmotionRgb = null`, `state.taskContextRgb = null`, `window.taskContextTint = null`, `window.isThinkingOrExecuting = false`, sets `state.adaptiveColor = false`, and snaps `state.currentRgb = hexToRgb(hex)`.
  - `#L1746-L1755` (`window.setColorTheme(hex)`): Calls `setTint(hex)`, notifies Electron (`notify_state_update({ tint: hex, adaptiveColor: false })`), and pops a glassy toast `"Palette Updated"`.
- **What if it is missing?** Without clearing `userEmotionRgb` and `taskContextRgb` inside `setTint(hex)`, manual color picks in Settings would be silently overwritten on the very next animation frame.

### 3.3 Pointer Capture Dragging & Right-Click Menu (`widget.html`, `menu.html`)

- **What is it?** Left-click dragging uses `setPointerCapture(e.pointerId)` + `electronAPI.move_window_by(dx, dy)`. Right-click (`e.button === 2` / `contextmenu`) opens `frontend/menu.html` (`toggle_controls_menu()`), which contains the size slider (`150px–400px`), 8 color swatches, `Adaptive: On/Off`, Camera/Screen/Mic/Standby toggles, `Open Settings`, and `Exit ROSY`—all with zero emojis.
- **Analogy:** Grabbing a sticker by any petal to slide it across your monitor, or right-clicking it to open a floating mini-remote.
- **What if it is missing?** On transparent frameless Electron windows, standard CSS drag regions swallow double-clicks and right-clicks, leaving you unable to open Settings or the quick menu.

---

## Chapter 4: Full-Duplex AudioWorklet & Real-Time Barge-In

**Files:** [`frontend/public/pcm-processor.js`](file:///c:/Users/nikhi/Downloads/AGENT%20ROSY/frontend/public/pcm-processor.js#L1-L49), [`frontend/public/pcm-player.js`](file:///c:/Users/nikhi/Downloads/AGENT%20ROSY/frontend/public/pcm-player.js#L1-L142), [`frontend/main.js`](file:///c:/Users/nikhi/Downloads/AGENT%20ROSY/frontend/main.js#L1-L1007)

```mermaid
sequenceDiagram
    participant Mic as Laptop Mic (48kHz Float32)
    participant AW as pcm-processor.js (AudioWorklet Thread)
    participant WS as WebSocket (/ws)
    participant Gem as Gemini Live API
    participant Pl as pcm-player.js (24kHz Player)

    Mic->>AW: Continuous raw audio frames
    AW->>AW: Downsample 48kHz -> 16kHz Int16 (1024 samples = 64ms)
    AW->>WS: Send Binary ArrayBuffer
    WS->>Gem: Forward 16kHz PCM via LiveRequestQueue
    Gem-->>WS: Stream 24kHz PCM Voice Audio
    WS-->>Pl: pcmPlayer.feed(ArrayBuffer)
    Pl->>Pl: 40ms anti-jitter lead-in + AnalyserNode (drives Rose shimmer)
    Note over Mic,Pl: User interrupts mid-sentence (Barge-In)!
    Gem-->>WS: { type: "interrupted" }
    WS-->>Pl: pcmPlayer.interrupt() (<5ms purge of all active audio nodes!)
```

### 4.1 Off-Main-Thread Mic Capture (`pcm-processor.js#L9-L49`)

- **What is it?** `PCMProcessor` extends `AudioWorkletProcessor`, running on Chromium's dedicated high-priority audio thread.
- **Why is it?** Laptops record at `44,100 Hz` or `48,000 Hz` floating-point audio, while Gemini Live requires **`16,000 Hz` 16-bit signed linear PCM** (*Whole numbers from `-32768` to `+32767`*). If you convert that on the main JavaScript thread, every UI redraw causes audio pops.
- **How is it?**
  - `#L14`: Sets `chunkSize = 1024` samples (`1024 / 16000 = 64 ms` per packet) for fast responsiveness.
  - `#L25-L35`: Computes `sampleRateRatio = sampleRate / 16000`, picks downsampled points, clamps each sample to `[-1, 1]`, and scales to 16-bit signed integers (`clamped * 0x8000` or `0x7fff`).
  - `#L38-L42`: Once `1024` samples accumulate, posts `int16Array.buffer` using zero-copy transferable ownership (`[int16Array.buffer]`).
- **What if it is missing?** Gemini Live would reject raw `48kHz` Float32 audio or hear chipmunk/slow-motion speech, and your voice would stutter whenever the Crystal Rose animates.

### 4.2 24 kHz Playback, 40 ms Jitter Buffer & `<5 ms` Barge-In (`pcm-player.js#L8-L142`)

- **What is it?** `PCMPlayer(24000)` decodes incoming 16-bit PCM bytes back to `Float32`, schedules gapless `AudioBufferSourceNode`s on `audioCtx.currentTime`, computes `getRMS()` / `getFrequencyData()` for the rose shader, and exposes `interrupt()`.
- **How is it?**
  - `init()` (`#L20-L37`) creates `AudioContext({ sampleRate: 24000 })` and connects `analyser` (`fftSize = 256`) -> `destination`. Called immediately in `widget.html` on `ws.onopen` (`#L1507`) so startup greetings play right away.
  - `feed()`: Schedules chunks with a `40 ms` (`0.04s`) lead-in buffer if `nextPlayTime < audioCtx.currentTime`, preventing crackles on minor network delays.
  - `interrupt()`: Immediately calls `.stop()` and `.disconnect()` on every item in `this.activeSources`, resets `nextPlayTime = 0`, and sets `isPlaying = false` in `<5 ms`.
- **What if it is missing?** Without `interrupt()`, talking over ROSY wouldn't stop her audio—both voices would collide. Without the `40 ms` lead-in, her voice would sound choppy on Wi-Fi.

### 4.3 Camera & Screen Vision Ingestion (`frontend/main.js`, `frontend/widget.html`)

- **What is it?** Captures webcam (`getUserMedia`) or desktop screen (`getDisplayMedia`), draws each frame onto an offscreen `<canvas>` scaled to max `1024x1024` JPEG (`quality = 0.7`), and sends `{ type: "image", data: base64 }` over WebSocket.
- **Why is it?** Sending compressed `1024x1024` JPEGs gives Gemini Live crisp visual understanding of buttons, prices, and errors without saturating your network upload.
- **What if it is missing?** ROSY could only guess what's on your screen instead of actually seeing it.

---

## Chapter 5: The Companion Hub & Glass Settings UI

**File:** [`frontend/index.html`](file:///c:/Users/nikhi/Downloads/AGENT%20ROSY/frontend/index.html#L1-L1300)

### 5.1 Two-Tier Frosted-Glass Header & 6 Hub Tabs (`#L16-L135`, `#L634-L780`)

- **What is it?** The full-window Settings Hub using VisionOS-inspired frosted glass (`linear-gradient(135deg, rgba(255,255,255,0.095), rgba(255,255,255,0.03))`, `backdrop-filter: blur(36px) saturate(165%)`), a non-wrapping top status bar (`Voice`, `Widget`, `Connection`), and a centered single-line `.glass-nav-dock` with 6 tabs:
  - `Companion & Widget` (`paneVisuals`): 3D preview, 8 mood swatches, Frost mode, sizing slider (`150px–400px`), Standby/Mute/Terminate.
  - `Memory & Knowledge` (`paneMemory`): Live CRUD table over `/api/memory/facts` and vector search tester over `/api/memory/search`.
  - `Vision & Perception` (`paneVision`): Camera & Screen preview controls.
  - `Computer Use` (`paneComputer`): Browser/desktop action stream.
  - `MCP Integrations` (`paneMcp`, `#L508-L598`): User-friendly **1-Click App Cards** (`Local Files & Folders`, `Web Page Reader`, `GitHub` token input) + collapsed `<details>` `"Advanced: Custom App or URL Connection"` + live status cards (`Active`, `Off`, `Needs Setup`).
  - `Speech & Telemetry` (`paneTelemetry`): Live conversation transcript, tool feed, and `/api/system/stats` CPU/RAM monitor.
- **Analogy:** A glass-walled mission control center—normally powered off to save memory, and cleanly organized into 6 non-wrapping tabs when opened.
- **What if it is missing?** Users would have no visual way to inspect saved memories, connect MCP tools, or customize ROSY's color and size.

---

# PART III — The Brain & Live Nervous System (FastAPI, Gemini Live & Non-Blocking Tools)

If Part I was the ignition key and Part II was the glowing crystal face and ears, Part III is the **brain and nervous system** inside `backend/`. This is where ROSY receives your voice and screen frames, connects to Google's Gemini Live API (*real-time two-way AI audio/video service*), remembers who you are, and runs tools without freezing her voice.

```mermaid
flowchart LR
    UI["Frontend / Electron Widget<br/>(Mic 16kHz PCM + JPEG Frames)"] -->|"WebSocket /ws/live"| UP["upstream() Coroutine<br/>(backend/main.py)"]
    UP -->|"LiveRequestQueue"| GEM["Gemini Live API<br/>(gemini-3.1-flash-live-preview)"]
    GEM -->|"Audio 24kHz + Transcripts + Tool Calls"| DOWN["downstream() Coroutine<br/>(backend/main.py)"]
    DOWN -->|"Fast-Ack + Background Task"| TOOLS["Non-Blocking Tools<br/>(Browser, Desktop, OCR, MCP)"]
    DOWN -->|"24kHz PCM + Emotion + Subtitle"| UI
    TOOLS -->|"action_events Queue"| DOWN
```

---

## Chapter 6 — The Live Gateway (`backend/main.py`)

`backend/main.py` is the central traffic controller of ROSY. It opens the doors (`FastAPI` web server), connects to Gemini Live, handles your live voice and camera/screen stream, listens for special voice triggers like `"standby"` or `"are you there"`, and serves the web files.

### 6.1 Environment Loading, WebSocket Timeouts & Frontend Path Resolution (`backend/main.py#L35-L75`, `#L225-L265`)

#### Block Walkthrough
- **`_load_env_hierarchically()` (`#L35-L75`)**: Loads `.env` (*a plain text secret-settings file*) in priority order so your API keys (`GEMINI_API_KEY`, `DATABASE_URL`) are found whether you run ROSY from source or from the compiled `.exe`.
- **`websockets` timeout overrides (`#L35-L75`)**: Sets `open_timeout=35.0`, `close_timeout=30.0`, and `ping_timeout=30.0` seconds.
- **`_resolve_frontend_dir()` (`#L225-L265`)**: Checks `sys._MEIPASS` (*the temporary unpacking folder used by PyInstaller executables*), then `_internal/frontend`, and finally the normal repository `frontend/` folder, storing the winner in `FRONTEND_DIR`.

#### 5-Question Breakdown
- **What is it?** The boot-time setup inside `backend/main.py` that loads secret keys, stretches network heartbeat timers, enables CORS (*Cross-Origin Resource Sharing — browser permission for one local port to talk to another*), and locates the frontend HTML/JS files.
- **Why is it?** In a packaged `.exe`, files live inside `_internal/` instead of your source folder, and slow home Wi-Fi can take more than the default 10 seconds to finish a WebSocket (*always-open two-way network pipe*) handshake with Gemini.
- **How is it?**
  1. `_load_env_hierarchically()` searches candidate `.env` locations so keys are loaded before any Google SDK (*Software Development Kit — prebuilt code library*) initializes.
  2. Monkey-patching (*updating a library setting at startup*) `websockets` defaults to `35.0s` open / `30.0s` ping & close stops random disconnects on slower networks.
  3. `_resolve_frontend_dir()` checks frozen bundle paths first and falls back to the repo's `frontend/` folder so `/widget`, `/menu`, and static assets always load.
- **Respective Analogy**: Before a restaurant opens, the manager unlocks the spice cabinet (`.env`), tells the phone operator not to hang up if a customer pauses for 30 seconds (`ping_timeout=30.0`), and checks which pantry door holds the plates (`_resolve_frontend_dir()`).
- **What if it is missing at that place, at that time?**
  - Without `_load_env_hierarchically()`, the packaged `.exe` cannot find `GEMINI_API_KEY` and refuses to start live voice.
  - Without the `30.0s–35.0s` timeout overrides, a momentary Wi-Fi hiccup drops the Gemini Live call mid-sentence.
  - Without `_resolve_frontend_dir()`, Electron's `/widget` and `/menu` windows open to a blank `404 Not Found` error inside `ROSY.exe`.

---

### 6.2 Full-Duplex `upstream()` & `downstream()` + Startup Greeting (`backend/main.py#L635-L690`)

```mermaid
sequenceDiagram
    participant User as User / Electron
    participant Down as downstream()
    participant Mem as MemoryManager
    participant Gem as Gemini Live API

    User->>Down: WebSocket connects
    Down->>Down: Wait 0.9s for AudioContext ready
    Down->>Mem: build_turn1_context()
    Mem-->>Down: Profile + Facts + Last Session Summary
    Down->>Gem: send_startup_greeting() via live_request_queue
    Gem-->>Down: Warm spoken greeting (24kHz PCM)
    Down-->>User: Plays greeting immediately without waiting for user!
```

#### Block Walkthrough
- **`send_startup_greeting()` inside `downstream()` (`#L635-L690`)**:
  1. Waits **`0.9s`** so the frontend WebAudio speaker pipeline is warmed up and won't clip the first syllable.
  2. Calls `memory_mgr.build_turn1_context()` to fetch your name, preferences, and past session summary.
  3. Calls `generate_dynamic_greeting()` and pushes it directly into `live_request_queue.send_content()`.

#### 5-Question Breakdown
- **What is it?** Two parallel async coroutines (*cooperative background tasks running side-by-side in one Python event loop*)—`upstream()` sends your voice/screen up to Gemini, while `downstream()` receives Gemini's voice/text/tool calls and sends them to your speakers—plus an automatic startup greeting.
- **Why is it?** Earlier, ROSY stayed silent at launch until the user spoke first. Sending a greeting through `live_request_queue.send_content()` after `0.9s` makes ROSY say hello automatically as soon as she wakes up.
- **How is it?** `upstream()` listens to the browser WebSocket and forwards raw 16kHz PCM (*Pulse-Code Modulation — uncompressed raw audio wave*) audio and JPEG frames into `LiveRequestQueue`. Simultaneously, `downstream()` reads events from Gemini's `run_live()` stream, fires `send_startup_greeting()` once at `0.9s`, and streams 24kHz PCM audio chunks back to the frontend.
- **Respective Analogy**: A walkie-talkie with two separate wires—one wire carries your mouth to the radio (`upstream()`), and the other carries the radio to your ear (`downstream()`). At the start of the shift, the radio operator taps the mic after 0.9 seconds to say "Good morning, I'm ready!"
- **What if it is missing at that place, at that time?**
  - Without the `0.9s` delay, the first word of ROSY's greeting gets cut off before the browser unlocks audio playback.
  - Without `send_startup_greeting()`, ROSY sits silently until you speak first.
  - Without `upstream()` and `downstream()` running concurrently, ROSY would be half-duplex (*one person talks at a time*) and could never hear you interrupt her mid-sentence.

| Stream Direction | Function | Payload | Rate / Timing | Purpose |
| :--- | :--- | :--- | :--- | :--- |
| **Client → Gemini** | `upstream()` | 16kHz PCM audio + JPEG screen frames | Continuous stream | Lets ROSY hear your voice and see your screen in real time |
| **Gemini → Client** | `downstream()` | 24kHz PCM audio + subtitles + emotion colors | `0.9s` startup wait, then real time | Delivers ROSY's natural voice, subtitles, and crystal color shifts |

---

### 6.3 Heartbeats, Contextual Check-In, Standby/Sleep & DDAE Dispatch (`backend/main.py#L720-L780`, `#L865-L995`, `#L1025-L1298`)

#### Block Walkthrough
- **`execute_and_report_progress()` (`#L720-L780`)**: Sends an `instant_ack_prompt` immediately, starts `_progress_heartbeat()` (pings status every **`4.0s`** during slow tasks), cancels the heartbeat in a `finally:` block so it can never leak, and feeds `snapshot_prompt` back to Gemini when done.
- **Emotion & `"are you there"` Contextual Check-In (`#L865-L995`)**:
  - Dispatches emotion colors to the WebGL crystal rose.
  - When you say `"are you there"`, checks if recent news is fresh (`last_news_age < 30.0` seconds) or pulls `session_transcript[-4:]` (*the last 4 turns of this conversation*) so she replies **inside the current topic** instead of resetting like a brand-new call.
  - Enforces Telugu/English language guardrails and lets `perm_guard.resolve_by_voice()` approve or deny security prompts by voice.
- **Unified Standby / Sleep Mode (`#L865-L995`)**:
  - `STANDBY_TRIGGERS` (`standby`, `sleep`, `silence`, `keep quiet`, `keep quite`, `be quiet`) all map to the exact same sleep state—ROSY stops chattering and waits quietly until a phrase in `WAKE_TRIGGERS` wakes her back up.
- **DDAE (*Deterministic Desktop Actuation Engine*) Dispatch (`#L1025-L1105`)**:
  - Grabs `live_situation = get_live_situation_context()` (what app/tab/video is on screen right now).
  - Calls `detect_desktop_actuation(user_lower, situation=live_situation)` to match direct commands (`search_youtube`, `click_yt_index`, `click_page_index`, `go_back`, `reload`, `play_contextual_media`, `play_youtube`, `acknowledge_screen_video`, `skip_ad`, `site_search`, `navigate`, `search`, `type`, `click`, `click_coord`, `scroll`, `read_gmail`, `press_key`, `battery`, `switch_tab`, `close_browser`).
- **Memory, News, Calendar, OCR, Media & Apps (`#L1120-L1298`)**:
  - `save_memory` and `recall_memory` (uses a `Direct Knowledge Recall` zero-preamble prompt so ROSY answers directly without "Let me check...").
  - `news` uses `_news_heartbeat()` (every `4.0s`) + `get_latest_news()`.
  - Routes `calendar_list`, `subregion_ocr`, `media_control`, `app`, and `close_app`.
- **MCP & Web Routes (`#L1675-L1836`)**: Exposes `/api/system/stats`, `@app.on_event("startup")` MCP auto-connect, `/api/mcp/servers` CRUD/toggle/test endpoints, `/widget`, `/menu`, and the static frontend mount.

#### 5-Question Breakdown
- **What is it?** The real-time command router inside `downstream()` that keeps slow tasks alive with 4-second heartbeats, preserves conversation context on `"are you there"`, handles sleep/wake triggers, and routes instant DDAE actions.
- **Why is it?** Without this layer, saying `"are you there"` would make Gemini think a new chat started, long browser tasks would cause awkward dead silence, and simple commands like `"pause"` or `"sleep"` would waste 1–2 seconds waiting for an LLM (*Large Language Model*) round-trip.
- **How is it?** Every spoken transcript passes through fast pattern & situation checks (`STANDBY_TRIGGERS`, `WAKE_TRIGGERS`, `detect_desktop_actuation`) before or alongside Gemini's response, while `execute_and_report_progress()` wraps slow tools with a `4.0s` heartbeat cancelled safely in `finally:`.
- **Respective Analogy**: An experienced executive assistant standing beside a CEO: if you whisper "quiet" (`STANDBY_TRIGGERS`), she steps back silently; if you ask "are you there?" mid-meeting, she glances at the last 4 notes (`session_transcript[-4:]`) so she stays on topic; if you say "open Notepad", she does it instantly without asking headquarters.
- **What if it is missing at that place, at that time?**
  - Without `session_transcript[-4:]` on `"are you there"`, ROSY forgets what you were just talking about and greets you like a stranger.
  - Without `finally:` cancelling `_progress_heartbeat()`, status heartbeats would keep firing forever even after a tool finished.
  - Without `STANDBY_TRIGGERS` unifying `"sleep"`, `"silence"`, and `"keep quiet"`, saying `"sleep"` would leave ROSY talking over your work.

---

## Chapter 7 — The Agent Core, Non-Blocking Tools & Persona (`backend/agent/`)

While `main.py` manages the WebSocket wires, `backend/agent/rosy_agent.py` defines **who ROSY is** (`root_agent`), **which voice she uses** (`Aoede`), and **how tools run without freezing her voice**. `backend/agent/persona.py` holds her behavioral constitution.

### 7.1 `rosy_agent.py` — Non-Blocking Wrapping & Background Dispatch (`backend/agent/rosy_agent.py#L1-L335`)

```mermaid
flowchart TD
    CALL["Gemini Requests Tool Call"] --> CB["fast_tool_callback()"]
    CB -->|"Blank / filler / screen-video ref?"| BLOCK["Blocked! Return safe error/guidance"]
    CB -->|"In _BACKGROUND_TOOLS?"| BG["asyncio.create_task(_run_tool_in_background)"]
    BG --> ACK["Return instant warm ack<br/>(Audio stream NEVER pauses!)"]
    BG --> Q["Push completion to action_events queue"]
    CB -->|"Fast local SQLite / Memory (<5ms)?"| SYNC["Execute inline immediately"]
    SYNC --> AFTER["after_tool_callback() / on_tool_error_callback()"]
```

#### Block Walkthrough
- **Model & Voice (`#L1-L180`)**: Configures `LIVE_MODEL = "gemini-3.1-flash-live-preview"` and `LIVE_VOICE = "Aoede"`. Creates the shared `action_events` queue so background tasks can notify `downstream()`.
- **Tool Wrapping (`#L1-L180`)**: Wraps `BASIC_TOOLS`, `BROWSER_TOOLS`, `DESKTOP_TOOLS`, `MEMORY_TOOLS` (`recall_user_memory`, `save_user_memory`), `PRODUCTIVITY_TOOLS`, `SUBREGION_OCR_TOOLS`, and `MCP_AGENT_TOOLS` with `NON_BLOCKING` + `WHEN_IDLE` scheduling.
- **`_BACKGROUND_TOOLS` vs Fast Inline Tools (`#L180-L335`)**:
  - Slow I/O tools (browser navigation, clicks, OCR, MCP) belong to `_BACKGROUND_TOOLS`.
  - Memory (`recall_user_memory`, `save_user_memory`) and local SQLite productivity tools are **excluded** from `_BACKGROUND_TOOLS` because they finish in **`<5ms`**, so waiting 5ms avoids extra async overhead.
- **Callbacks (`#L180-L335`)**:
  - `fast_tool_callback()`: Blocks blank, filler, or screen-reference search hallucinations; dispatches `_BACKGROUND_TOOLS` via `_run_tool_in_background()`; returns an immediate warm acknowledgment so audio keeps flowing.
  - `after_tool_callback()` & `on_tool_error_callback()`: Record clean completion or explicit error states without crashing `run_live()`.
  - `root_agent = Agent(...)`: Registers persona instructions, model, and all wrapped toolsets into Google ADK (*Agent Development Kit*).

#### 5-Question Breakdown
- **What is it?** The ADK agent definition and tool-execution scheduler that decides which tools run in the background and which run immediately inline.
- **Why is it?** In real-time voice AI, if a tool waits 3 seconds for a web page to load inside `run_live()`, the audio stream starves and stutters.
- **How is it?** Tools are marked `NON_BLOCKING` with `WHEN_IDLE`. When Gemini invokes a slow tool, `fast_tool_callback()` hands it to `_run_tool_in_background()` via `asyncio.create_task()` and immediately hands back a status acknowledgment so ROSY keeps speaking smoothly.
- **Respective Analogy**: A chef taking your order at the drive-thru window: instead of making you wait silently on the speaker for 5 minutes while fries cook, the cashier says "Coming right up!" (`fast_tool_callback()`), passes the ticket to the kitchen (`_run_tool_in_background()`), and keeps taking the next item.
- **What if it is missing at that place, at that time?**
  - Without `_BACKGROUND_TOOLS` + `NON_BLOCKING`, every Google search or YouTube click freezes ROSY's voice and can trigger a Gemini Live WebSocket timeout.
  - Without excluding `<5ms` SQLite/Memory tools from `_BACKGROUND_TOOLS`, simple memory lookups would wait unnecessarily for background queue round-trips.
  - Without `fast_tool_callback()` blocking blank/screen-reference searches, Gemini could hallucinate a Google search when you point at a video already on your screen.

| Tool Category | Execution Mode | Typical Latency | Reason |
| :--- | :--- | :--- | :--- |
| `MEMORY_TOOLS` & Local SQLite `PRODUCTIVITY_TOOLS` | Inline (Excluded from `_BACKGROUND_TOOLS`) | `< 5 ms` | Faster than spawning a background task; zero audio stutter |
| `BROWSER_TOOLS`, `DESKTOP_TOOLS`, `SUBREGION_OCR_TOOLS`, `MCP_AGENT_TOOLS` | Background (`_run_tool_in_background`) | `200 ms – 8 s` | Network/UI actions must never block `run_live()` audio |

---

### 7.2 `persona.py` — Behavior Rules & Strict Source-of-Truth Mandate (`backend/agent/persona.py#L190-L243`)

#### Block Walkthrough
- **Screen Share & Cursor Tracking (`#L190-L243`)**: Teaches ROSY how to interpret live screen frames and mouse position.
- **Memory Awareness & Natural Recall Protocol (`#L190-L243`)**: Instructs ROSY to answer recalled facts directly with **zero preamble** (no "Hold on, let me check my database") and **zero trailing filler questions**.
- **Conscious Browser Action Discipline (`#L190-L243`)**:
  - Click vs Search rule: Never trigger `browser_search` on YouTube unless the user actually said `"search"`; prefer `browser_play_contextual_media` and organic-first YouTube playback.
  - Universal Situation Awareness & MCP tool rules.
- **Section 12 — Strict Source-of-Truth & Zero-Hallucination Mandate (`#L190-L243`)**: Forbids guessing, inventing API results, or pretending a tool succeeded when it returned an error or missing data.

#### 5-Question Breakdown
- **What is it?** ROSY's system instruction manual (`persona.py`) that governs how she speaks, uses tools, recalls memory, and refuses to make up facts.
- **Why is it?** Without explicit behavioral guardrails, LLMs naturally invent plausible-sounding answers ("Yes, I sent that email!" when Gmail isn't even connected) or say robotic filler before answering memory questions.
- **How is it?** `persona.py` is injected as the system instruction of `root_agent`. Section 12 explicitly binds ROSY to report only verified tool outputs and exact error reasons, while the browser discipline rules prevent unwanted page reloads when you ask to click or play something on screen.
- **Respective Analogy**: An airline pilot's flight-operations handbook: it doesn't fly the plane itself, but it sets strict rules ("Never guess fuel levels—read the gauge; never start engines without clearance") that prevent dangerous mistakes.
- **What if it is missing at that place, at that time?**
  - Without Section 12, ROSY could hallucinate fake calendar events, fake Gmail replies, or claim a video is playing when an error occurred.
  - Without the Conscious Browser Action Discipline, saying "play the second video" could wipe out your current YouTube page with a brand-new search.

---

# PART IV — The Hybrid Three-Tier Memory System (`backend/memory/`)

Chat logs disappear when a call ends. To make ROSY genuinely remember you across days and restarts—without stuffing thousands of raw chat lines into every prompt—ROSY uses a **Three-Tier Hybrid Memory Architecture**.

```mermaid
flowchart TB
    TURN["Live Conversation Ends"] -->|"Distill via gemini-2.5-flash<br/>(if >= 2 turns)"| BANK["Tier 3: EpisodicMemoryBank<br/>(memory_bank.py)"]
    BANK -->|"Structured Facts"| SQL["Tier 1: RelationalSQLStore<br/>(sql_store.py - SQLite / Postgres)"]
    BANK -->|"Semantic Embeddings"| VEC["Tier 2: SemanticVectorStore<br/>(vector_store.py - ChromaDB ONNX)"]
    STARTUP["Next Startup (Turn 1)"] --> MGR["MemoryManager Facade<br/>(memory_manager.py)"]
    MGR --> SQL
    MGR --> VEC
    MGR -->|"build_turn1_context()"| GREET["Personalized Startup Greeting"]
```

---

## Chapter 8 — Contracts, SQL, Vector & Episodic Memory (`backend/memory/`)

### 8.1 Data Contracts & Tier 1 Relational SQL (`backend/memory/base.py#L1-L150`, `sql_store.py#L1-L155`)

#### Block Walkthrough
- **Pydantic Contracts & ABCs (`base.py#L1-L150`)**: Defines `UserProfileModel`, `UserFactModel`, and `SessionLogModel` using Pydantic v2 (*strict data-shape validator*), plus Abstract Base Classes (`BaseSQLStore`, `BaseVectorStore`, `BaseMemoryBank`) that guarantee every storage backend follows the exact same method names.
- **SQLAlchemy ORM & Store (`sql_store.py#L1-L155`)**:
  - Tables: `UserProfile`, `UserFact`, `SessionLog`.
  - `RelationalSQLStore`: Connects to `sqlite+aiosqlite:///backend/data/rosy_memory.db` by default, or switches automatically to PostgreSQL (`postgresql+asyncpg://`) if `DATABASE_URL` is set in `.env`.

#### 5-Question Breakdown
- **What is it?** Tier 1 deterministic memory—strictly structured tables for exact facts (user name, profile, dated session logs).
- **Why is it?** Vector search is great for vague meaning ("What food does the user like?"), but terrible for exact lookups ("What is the user's exact name or last session timestamp?"). SQL handles exact facts with 100% precision.
- **How is it?** `base.py` defines the Blueprint (`UserProfileModel`, `UserFactModel`, `SessionLogModel`). `sql_store.py` maps those models to async SQLite (`aiosqlite`) locally or PostgreSQL (`asyncpg`) in the cloud via SQLAlchemy (*Python database translator*).
- **Respective Analogy**: A filing cabinet with labeled folders (`UserProfile`, `UserFact`, `SessionLog`) where every card must follow a printed form (`base.py`) so nothing gets misfiled.
- **What if it is missing at that place, at that time?**
  - Without `base.py`, changing a field name in SQL could silently break `MemoryManager` or `vector_store.py`.
  - Without `sql_store.py`, ROSY has no local database file (`rosy_memory.db`) and forgets your name and profile every time you close the app.

---

### 8.2 Tier 2 Semantic Vector Store (`backend/memory/vector_store.py#L1-L95`)

#### Block Walkthrough
- **`SemanticVectorStore` (`#L1-L95`)**:
  - Persists vector embeddings (*number lists that capture sentence meaning*) inside `backend/data/chroma_db`.
  - Uses `ONNXMiniLM_L6_V2` (*a lightweight local AI embedding model running without PyTorch*) with **cosine** similarity space.
  - **Zero-Fake-Fallback**: If ChromaDB fails to initialize, it raises `RuntimeError` immediately—never falling back to a fake in-memory dictionary.

#### 5-Question Breakdown
- **What is it?** Tier 2 semantic search memory powered by ChromaDB and `ONNXMiniLM_L6_V2`.
- **Why is it?** If you say "Remind me what I told you about my pet", you might have originally said "I have a golden retriever named Max." Exact SQL keyword matching for `"pet"` would miss `"golden retriever"`, whereas vector cosine similarity matches the *meaning*.
- **How is it?** Every stored memory sentence is converted locally into numbers by `ONNXMiniLM_L6_V2` and saved on disk in `backend/data/chroma_db`. When you ask a question, `SemanticVectorStore` converts your question into numbers and finds the closest cosine-angle matches.
- **Respective Analogy**: A smart librarian who groups books by *topic and meaning* rather than exact title spelling—so asking about "dogs" still brings you the shelf on "golden retrievers".
- **What if it is missing at that place, at that time?**
  - Without `SemanticVectorStore`, ROSY only remembers exact keyword matches and misses natural conversational memories.
  - Without raising `RuntimeError` on failure (if a fake in-memory fallback existed), users would think memories were saved, only to lose everything on restart.

---

### 8.3 Tier 3 Episodic Memory Bank & Manager Facade (`backend/memory/memory_bank.py#L1-L145`, `memory_manager.py#L1-L130`)

#### Block Walkthrough
- **`EpisodicMemoryBank` (`memory_bank.py#L1-L145`)**:
  - Uses **`gemini-2.5-flash`** via **`GEMINI_API_KEY`** (requires **no Vertex AI URL**).
  - Skips sessions with **`< 2` turns** so trivial "hi / bye" checks don't pollute memory.
  - Distills raw conversation transcripts into concise facts and episode summaries, then writes them into Tier 1 (SQL) and Tier 2 (Vector).
  - **Zero-Fake-Fallback**: Returns explicit `DISTILLATION_API_UNAVAILABLE` if `GEMINI_API_KEY` or the API is unavailable—never fabricates heuristic fake summaries.
- **`MemoryManager` (`memory_manager.py#L1-L130`)**:
  - Unified facade exposing `initialize()`, `build_turn1_context()` (used at startup), and `recall_user_memory()` (used mid-call).

#### 5-Question Breakdown
- **What is it?** The end-of-session distillation engine (`EpisodicMemoryBank`) and the single-door coordinator (`MemoryManager`) that ties all three memory tiers together.
- **Why is it?** Dumping raw 500-line chat transcripts into every new prompt wastes tokens, costs money, and confuses the AI. Distilling sessions into crisp facts keeps ROSY sharp and fast.
- **How is it?** When a session with `>= 2` turns ends, `EpisodicMemoryBank` sends the transcript to `gemini-2.5-flash` (using your `GEMINI_API_KEY`), extracts structured facts + episodic summary, and stores them in SQL + ChromaDB. Next time ROSY starts, `MemoryManager.build_turn1_context()` pulls from SQL + ChromaDB in milliseconds.
- **Respective Analogy**: Writing a 3-bullet diary entry at night (`EpisodicMemoryBank`) instead of recording every word you spoke all day—so the next morning (`MemoryManager.build_turn1_context()`), you remember everything important in 5 seconds.
- **What if it is missing at that place, at that time?**
  - Without the `< 2` turn guard, accidental 1-second mic opens would clutter memory with empty entries.
  - Without `DISTILLATION_API_UNAVAILABLE` explicit reporting, failed memory saves would go unnoticed.
  - Without `MemoryManager`, `main.py` would have to manually juggle SQL queries, ChromaDB embeddings, and Gemini distillation in multiple places.

| Memory Tier | File | Storage Engine | What It Stores | Query Type |
| :--- | :--- | :--- | :--- | :--- |
| **Tier 1: Structured** | `sql_store.py` | SQLite (`rosy_memory.db`) / PostgreSQL | `UserProfile`, `UserFact`, `SessionLog` | Exact lookup by ID / key |
| **Tier 2: Semantic** | `vector_store.py` | ChromaDB (`chroma_db`) + `ONNXMiniLM_L6_V2` | Vector embeddings of facts & episodes | Cosine meaning similarity |
| **Tier 3: Episodic** | `memory_bank.py` | `gemini-2.5-flash` via `GEMINI_API_KEY` | Distilled session summaries & new facts | Post-session distillation (`>= 2` turns) |

---

# PART V — The Hands, Eyes & Shield (Actuation, Browser, Security & MCP)

A brain without hands can only talk. Part V covers how ROSY **acts** on your Windows desktop (`desktop_tools.py`), **controls browsers and YouTube** (`browser_tools.py`, `subregion_ocr.py`, `sandbox_browser.py`), **protects you from accidental dangerous clicks** (`permission_guard.py`), and **plugs into external tools** (`mcp_manager.py`).

```mermaid
flowchart LR
    CMD["User Voice Command"] --> DDAE["detect_desktop_actuation()<br/>(desktop_tools.py)"]
    DDAE -->|"Media / Click / Open App / Standby"| GUARD["PermissionGuard<br/>(permission_guard.py)"]
    GUARD -->|"Safe or User Approved (35s Future)"| ACT{"Target Surface"}
    ACT -->|"Windows Desktop"| WIN["WinSta0\\Default + DWM<br/>(desktop_tools.py)"]
    ACT -->|"Browser / YouTube"| PW["Playwright Dedicated Thread<br/>(browser_tools.py)"]
    ACT -->|"Small Price/Text Region"| OCR["Subregion Zoom OCR<br/>(subregion_ocr.py)"]
    ACT -->|"External Tools"| MCP["McpManager Stdio/HTTP<br/>(mcp_manager.py)"]
```

---

## Chapter 9 — Desktop & System Actuation (`backend/tools/desktop_tools.py`, `system_tools.py`)

### 9.1 App Resolution, Virtual Desktop Safety & DDAE (`desktop_tools.py#L1-L320`, `#L480-L580`, `#L840-L980`, `#L1070-L1600`)

#### Block Walkthrough
- **`COMMON_APPS`, `resolve_app_executable()`, `COMMON_WEBSITES` (`#L1-L320`)**: Maps friendly spoken names (like `"notepad"`, `"chrome"`, `"word"`) to exact Windows `.exe` paths or URLs.
- **`launch_on_default_desktop()` & `bring_app_to_foreground()` (`#L480-L580`)**:
  - Launches apps explicitly on `WinSta0\Default` (*the active interactive Windows desktop*) so apps never spawn invisibly in a background session.
  - Checks DWM (*Desktop Window Manager*) virtual desktop visibility and skips protected windows so ROSY doesn't hijack unrelated system frames.
- **`desktop_open_app()`, `desktop_close_app()`, & Essay Automation (`#L840-L980`)**: Opens/closes apps safely and handles multi-line Notepad/Word essay creation.
- **Situation-Aware DDAE (`get_live_situation_context()` & `detect_desktop_actuation()`, `#L1070-L1600`)**:
  - Reads what is currently open (`situation`) before interpreting your words.
  - Handles standby/sleep/silence/keep quiet, media controls (`play`, `pause`, `fullscreen`, `mute`), screen-video reference guards (so saying "pause this video" controls the active video instead of searching Google), and context-aware search/ordinal clicks ("click the second video").

#### 5-Question Breakdown
- **What is it?** ROSY's deterministic (*rule-based, instant, predictable*) Windows desktop controller and voice-command fast-matcher.
- **Why is it?** Waiting for an LLM to decide "should I call `press_key('f')`?" when you say `"full screen"` adds 1–2 seconds of lag. DDAE recognizes clear commands in under 1 millisecond while checking `get_live_situation_context()` so it never triggers the wrong action.
- **How is it?** `detect_desktop_actuation(user_lower, situation=live_situation)` inspects your spoken text alongside `situation` (e.g., whether a YouTube watch page is active). For app launches, `resolve_app_executable()` finds the binary and `launch_on_default_desktop()` spawns it on `WinSta0\Default`.
- **Respective Analogy**: Muscle memory—when a ball flies at your face, your hand catches it automatically (`DDAE`) without waiting for your brain to write a 3-page essay about physics (`LLM`).
- **What if it is missing at that place, at that time?**
  - Without `WinSta0\Default` in `launch_on_default_desktop()`, apps launched from a background service could run invisibly off-screen.
  - Without `get_live_situation_context()`, saying `"play"` when a YouTube video is paused could accidentally launch a new search instead of resuming the current video.

| Path | Speed | Best For | Example |
| :--- | :--- | :--- | :--- |
| **DDAE (`detect_desktop_actuation`)** | `< 1 ms` | Clear, repeatable commands | `"pause"`, `"full screen"`, `"sleep"`, `"open notepad"` |
| **LLM Tool Call (`rosy_agent.py`)** | `500 ms – 2 s` | Open-ended, multi-step reasoning | `"Find a good Italian recipe and read the ingredients"` |

---

### 9.2 System Utilities (`backend/tools/system_tools.py#L1-L124`)

#### Block Walkthrough
- **`get_current_time()`**: Returns exact local system date and time.
- **`calculate()`**: Uses Python's `ast.parse` (*Abstract Syntax Tree — safe math-only expression parser*) instead of dangerous `eval()`.
- **`get_battery_status()`**: Reads real battery percentage and charging state.
- **`get_latest_news()`**: Fetches live headlines from Google News RSS (*Really Simple Syndication — live XML news feed*).

#### 5-Question Breakdown
- **What is it?** Four lightweight built-in utility tools (`get_current_time`, `calculate`, `get_battery_status`, `get_latest_news`).
- **Why is it?** LLMs are notoriously bad at real-time clocks, battery levels, and exact arithmetic—and using `eval()` on voice input would be a severe security hole.
- **How is it?** `calculate()` parses math expressions through an AST (*safe syntax tree*) whitelist allowing only numbers and arithmetic operators, while `get_latest_news()` pulls live RSS headlines so `main.py` can read real news (and track `last_news_age < 30.0` for follow-up `"are you there"` context).
- **Respective Analogy**: Keeping a pocket watch, a solar calculator, a fuel gauge, and a newspaper on your desk instead of guessing the time or math in your head.
- **What if it is missing at that place, at that time?**
  - Without AST-safe `calculate()`, math could either be guessed wrongly by the AI or open a code-injection risk if `eval()` were used.
  - Without `get_latest_news()`, ROSY could only give stale training-cutoff news or hallucinate headlines.

---

## Chapter 10 — Browser Automation, YouTube Healing & Subregion OCR (`backend/tools/`)

### 10.1 `browser_tools.py` — Dedicated Loop, YouTube Ad Watcher & Trusted Controls (`#L55-L125`, `#L627-L680`, `#L785-L1060`, `#L1170-L1455`, `#L2678-L2835`)

```mermaid
flowchart TD
    MGR["BrowserManager<br/>(Dedicated ProactorEventLoop Thread)"] --> NAV["browser_search() / browser_play_youtube()"]
    NAV --> WATCH["_youtube_ad_watcher_loop()"]
    WATCH -->|".ytp-error detected?"| RELOAD["Auto-reload & Recover Playback"]
    WATCH -->|"Skip button visible?"| CLICK["_try_trusted_skip_click()<br/>(Playwright Trusted Input)"]
    USER["Play / Pause / Fullscreen / Mute"] --> CTRL["browser_control_media()<br/>(Trusted Click + Keys f / k / m)"]
```

#### Block Walkthrough
- **`BrowserManager` (`#L55-L125`)**: Runs Playwright (*headless/headed browser automation engine*) on its own dedicated `ProactorEventLoop` thread (*a Windows-compatible async I/O loop*) and maintains `get_cached_situation()` so DDAE always knows the current tab URL and page type without blocking.
- **YouTube Playback & Safe Ad Watcher (`#L627-L680`, `#L785-L1060`)**:
  - `_AD_SKIP_JS`, `_try_trusted_skip_click()`, `_youtube_ad_watcher_loop()`, and `_auto_skip_and_ensure_playing()` watch for skippable ads and `.ytp-error` playback stalls ("Something went wrong. Refresh or try again later.").
  - **Zero Playback Tampering**: Never hacks `playbackRate` or jumps `currentTime` (which triggers YouTube anti-bot stalls); instead uses trusted clicks and auto-reloads on `.ytp-error`.
- **Contextual Media & Controls (`#L1170-L1455`, `#L2678-L2835`)**:
  - `browser_play_contextual_media()`, `browser_play_youtube()`, `browser_click_youtube_video()`, `browser_click_page_index()`, `browser_skip_ad()`, `browser_go_home()`.
  - `browser_control_media()` uses **trusted Playwright clicks** plus real keyboard shortcuts (`f` for fullscreen, `k` for play/pause, `m` for mute) so YouTube honors user-gesture security rules.
  - Exports `BROWSER_TOOLS`.

#### 5-Question Breakdown
- **What is it?** ROSY's Playwright browser engine with a dedicated Windows event loop, automatic YouTube ad-skipper/error-healer, and trusted media controls.
- **Why is it?** Running Playwright on FastAPI's main loop on Windows causes thread/loop crashes, and injecting fake JavaScript `.click()` or `playbackRate` hacks causes YouTube to block fullscreen or freeze videos at `0:41` with `"Something went wrong"`.
- **How is it?** `BrowserManager` isolates Playwright in a dedicated `ProactorEventLoop` thread. `_youtube_ad_watcher_loop()` monitors playback health, clicks real skip buttons via `_try_trusted_skip_click()`, and refreshes `.ytp-error` states automatically. `browser_control_media()` dispatches trusted Playwright mouse/keyboard events (`f`, `k`, `m`) that browsers treat identically to a real human finger.
- **Respective Analogy**: A real co-pilot sitting at your keyboard pressing `f` for fullscreen and clicking "Refresh" when a video player freezes—never someone trying to hotwire the TV circuit board from inside.
- **What if it is missing at that place, at that time?**
  - Without the dedicated `ProactorEventLoop` thread, Playwright on Windows either crashes or freezes FastAPI's audio loop.
  - Without trusted Playwright input (`f`/`k`/`m`), browser security (`isTrusted === false`) silently ignores fullscreen and play/pause commands.
  - Without `.ytp-error` recovery in `_youtube_ad_watcher_loop()`, a stalled YouTube stream stays frozen on `"Something went wrong"` until the user manually refreshes.

| Method | Browser Trust (`isTrusted`) | YouTube Fullscreen (`f`) & Play/Pause (`k`) | Risk of Video Freeze |
| :--- | :--- | :--- | :--- |
| **Untrusted JS `playbackRate` / `.click()`** | `false` (Blocked by browser security) | Often ignored | High (`Something went wrong` errors) |
| **Trusted Playwright Click + Keys (`f`, `k`, `m`)** | `true` (Real OS/CDP input) | Works reliably | Low; auto-recovers on `.ytp-error` |

---

### 10.2 Subregion Zoom OCR (`backend/tools/subregion_ocr.py#L1-L240`) & Cloud Sandbox (`backend/actuation/sandbox_browser.py#L95-L147`, `docker/Dockerfile.sandbox#L1-L40`)

#### Block Walkthrough
- **Subregion Zoom OCR (`subregion_ocr.py#L1-L240`)**:
  - `crop_and_enhance_subregion()`: Crops a small region of the screen and upscales it **2x–4x** using Lanczos resampling (*high-detail image scaling*), with guarded `ImageEnhance` / `ImageOps` contrast boosts.
  - `parse_price_grid_heuristic()`: Extracts structured price numbers cleanly.
  - `browser_subregion_zoom_ocr()`: Sends the zoomed crop to Gemini Vision and enforces strict error codes—`NO_IMAGE_SOURCE`, `MISSING_API_KEY`, `OCR_API_UNAVAILABLE`, `NO_TEXT_DETECTED`—with **zero synthetic fallback**.
- **Cloud Sandbox Browser (`sandbox_browser.py#L95-L147` + `Dockerfile.sandbox#L1-L40`)**:
  - `Dockerfile.sandbox` builds a `debian:bookworm-slim` container (*isolated virtual Linux box*) running `xvfb` (*virtual screen*), `fluxbox` (*lightweight window manager*), `x11vnc`, `novnc` on port `6080` (*viewable in a web browser*), and `chromium` with CDP (*Chrome DevTools Protocol*) on port `9222`.
  - `CloudBrowserSandboxManager.connect_playwright_sandbox()` connects over CDP and **raises `ConnectionError`** if unreachable—never silently falling back to your personal local browser.

#### 5-Question Breakdown
- **What is it?** A magnifying-glass text reader (`subregion_ocr.py`) for tiny screen text, plus an optional Dockerized isolated cloud browser (`Dockerfile.sandbox` + `sandbox_browser.py`).
- **Why is it?** Full-screen 1024x1024 frames blur tiny 10px prices or stock tickers, and untrusted web tasks belong inside an isolated Docker sandbox rather than your personal browser profile.
- **How is it?** `crop_and_enhance_subregion()` zooms `2x–4x` before OCR, returning explicit error codes (`NO_IMAGE_SOURCE`, `MISSING_API_KEY`, `OCR_API_UNAVAILABLE`, `NO_TEXT_DETECTED`) if anything fails. `Dockerfile.sandbox` exposes noVNC (`6080`) and CDP (`9222`) so `connect_playwright_sandbox()` drives Chromium remotely or fails loudly with `ConnectionError`.
- **Respective Analogy**: Using a jeweler's loupe (`crop_and_enhance_subregion`) to read tiny diamond serial numbers, and testing unknown packages inside a sealed glass glovebox (`Dockerfile.sandbox`) instead of on your kitchen table.
- **What if it is missing at that place, at that time?**
  - Without `2x–4x` Lanczos zoom, ROSY misreads tiny decimal prices or small UI labels.
  - Without strict error codes and `ConnectionError` (if silent fallbacks existed), ROSY could guess fake text or silently leak sandbox automation onto your personal browser.

---

## Chapter 11 — Security Guard & Universal MCP (`backend/security/`, `backend/tools/mcp_manager.py`)

### 11.1 `permission_guard.py` — Human-in-the-Loop Gate (`backend/security/permission_guard.py#L1-L160`)

#### Block Walkthrough
- **Sensitivity Lists (`#L1-L160`)**: Defines `CRITICAL_BUTTON_KEYWORDS` (e.g., purchase, delete, submit, send) and `SENSITIVE_DESKTOP_APPS`.
- **`PermissionRequest` & `PermissionGuard` (`#L1-L160`)**:
  - `request_permission()` creates a **`35s` `asyncio.Future`** (*a pauseable async promise waiting for your answer*), pops up a confirmation modal in the UI, and also listens for voice approval (`perm_guard.resolve_by_voice()` in `main.py`).

#### 5-Question Breakdown
- **What is it?** ROSY's safety brake that pauses dangerous clicks or sensitive app launches until you explicitly approve them.
- **Why is it?** Voice recognition can mishear background TV audio, or an autonomous click could hit "Delete" or "Buy Now". A 35-second human gate stops irreversible mistakes.
- **How is it?** Before executing a risky action, the tool awaits `PermissionGuard.request_permission()`, which suspends on an `asyncio.Future` for up to `35s` until you click "Approve" on screen or say "yes / approve" out loud.
- **Respective Analogy**: A dual-key launch switch on a submarine—the AI turns key #1, but nothing fires unless the human captain turns key #2 within 35 seconds.
- **What if it is missing at that place, at that time?**
  - Without `PermissionGuard`, a misheard voice command could click a destructive button or open sensitive apps without confirmation.

---

### 11.2 `mcp_manager.py` — User-Friendly Plug-and-Play Tools (`backend/tools/mcp_manager.py#L1-L396`)

```mermaid
sequenceDiagram
    participant UI as Settings UI / REST API
    participant Mgr as McpManager
    participant Srv as External MCP Server (Stdio or HTTP)
    participant Agent as ROSY Agent

    UI->>Mgr: Add / Toggle Server (1-click preset or URL)
    Mgr->>Srv: JSON-RPC 2.0 initialize + notifications/initialized
    Mgr->>Srv: tools/list
    Srv-->>Mgr: Available external tools
    Agent->>Mgr: mcp_execute_tool(name, args)
    Mgr->>Srv: tools/call
    Srv-->>Agent: Verified tool output
```

#### Block Walkthrough
- **`_StdioMcpConnection` (`#L1-L396`)**: Launches local command-line MCP (*Model Context Protocol — universal USB-C standard for AI tools*) servers and talks JSON-RPC 2.0 (*structured request/response messages*) over stdin/stdout pipes.
- **`_http_jsonrpc_sync` (`#L1-L396`)**: Connects to remote HTTP MCP servers cleanly.
- **`McpManager`, `mcp_list_available_tools()`, `mcp_execute_tool()` (`#L1-L396`)**: Manages server configs, health tests, auto-connect at startup (`main.py`), and exposes external tools directly to `rosy_agent.py`.

#### 5-Question Breakdown
- **What is it?** ROSY's universal adapter (`McpManager`) that lets you plug in external tools (GitHub, filesystem, Notion, custom APIs) via simple Settings UI toggles instead of hand-editing JSON files.
- **Why is it?** Previously, setting up MCP required developer-only terminal flags and config edits. `McpManager` + `/api/mcp/servers` in `main.py` make it point-and-click.
- **How is it?** At startup (`@app.on_event("startup")`) or when toggled in Settings, `McpManager` performs the JSON-RPC 2.0 `initialize` handshake over either `_StdioMcpConnection` (local process) or `_http_jsonrpc_sync` (remote URL), caches the tool list, and lets ROSY invoke them through `mcp_execute_tool()`.
- **Respective Analogy**: A USB-C hub on a laptop—whether you plug in a printer (`Stdio`) or a cloud drive (`HTTP`), one standard plug lets ROSY use it immediately.
- **What if it is missing at that place, at that time?**
  - Without `McpManager`, ROSY would be locked to her built-in tools and could never connect to new user plugins without rewriting Python code.

| Transport | Class / Helper | Best For | Communication Channel |
| :--- | :--- | :--- | :--- |
| **Local Process (`Stdio`)** | `_StdioMcpConnection` | Local filesystem, git, SQLite MCP servers | Standard Input / Output pipes (`JSON-RPC 2.0`) |
| **Remote Web (`HTTP`)** | `_http_jsonrpc_sync` | Cloud services & hosted MCP endpoints | HTTP POST (`JSON-RPC 2.0`) |

---

# PART VI — Packaging, Shipping & Quality Assurance (`scripts/`, `tests/`)

Writing code that only works inside VS Code isn't enough for a real desktop companion. Part VI explains how ROSY is compiled into a standalone Windows application (`ROSY.exe`) with a Start Menu icon and verified automatically before shipping.

```mermaid
flowchart LR
    SRC["Source Repo<br/>(run_desktop.py, backend/, frontend/, desktop_electron/)"] --> CHK["scripts/verify_imports.py<br/>(importlib + ast.parse checks)"]
    CHK -->|"All imports valid"| PYI["scripts/build_desktop_exe.py<br/>(PyInstaller Build)"]
    PYI -->|"--collect-all PIL & chromadb<br/>Exclude torch/transformers"| DIST["dist/ROSY/ROSY.exe<br/>+ _internal/ bundles"]
    DIST --> SC["create_start_menu_shortcut()<br/>(Start Menu Icon)"]
    DIST --> TST["pytest tests/<br/>(Desktop, Status & Live Handshake)"]
```

---

## Chapter 12 — Standalone Compilation & Verification (`scripts/`)

### 12.1 `build_desktop_exe.py` — PyInstaller Pipeline & Start Menu Shortcut (`scripts/build_desktop_exe.py#L1-L231`)

#### Block Walkthrough
- **PyInstaller Packaging (`#L1-L231`)**:
  - Compiles `run_desktop.py` into `dist/ROSY/ROSY.exe`.
  - Passes `--collect-all=PIL` and `--collect-all=chromadb` so image processing and local vector memory assets are bundled completely.
  - Explicitly **excludes** heavy unused ML libraries (`torch`, `transformers`, etc.) to keep the installer slim and fast.
  - Copies `frontend/`, `backend/`, `desktop_electron/`, `assets/`, and `.env` into the bundle so `_resolve_frontend_dir()` and `_load_env_hierarchically()` work out of the box.
- **`create_start_menu_shortcut()` (`#L1-L231`)**: Registers ROSY's Start Menu shortcut with her official crystal-rose icon so users can launch her from the Windows Start Menu like any native app.

#### 5-Question Breakdown
- **What is it?** The automated build script that turns ROSY's Python, React, and Electron code into a clickable `ROSY.exe` plus a Windows Start Menu icon.
- **Why is it?** End users shouldn't have to install Python, run `pip install`, or open PowerShell just to talk to ROSY.
- **How is it?** `build_desktop_exe.py` invokes PyInstaller with explicit includes (`PIL`, `chromadb`) and excludes (`torch`, `transformers`), mirrors `frontend/`, `backend/`, `desktop_electron/`, `assets/`, and `.env` alongside the executable, and calls `create_start_menu_shortcut()`.
- **Respective Analogy**: Putting a custom-built car on a showroom floor—hiding all the loose wires under the hood, leaving out heavy spare tractor parts (`torch`/`transformers`), and handing the driver a single Start button (`ROSY.exe` + Start Menu icon).
- **What if it is missing at that place, at that time?**
  - Without `--collect-all=chromadb` and `--collect-all=PIL`, `ROSY.exe` would crash on launch with `ModuleNotFoundError` when initializing Tier 2 memory or screen OCR.
  - Without excluding `torch` and `transformers`, the `.exe` folder would bloat by gigabytes for no reason (since ChromaDB uses lightweight `ONNXMiniLM_L6_V2`).
  - Without `create_start_menu_shortcut()`, ROSY would not appear when searching "ROSY" in the Windows Start Menu.

---

### 12.2 `verify_imports.py` & `tests/` — Pre-Flight & Automated Verification (`scripts/verify_imports.py#L1-L90`, `tests/`)

#### Block Walkthrough
- **`scripts/verify_imports.py` (`#L1-L90`)**:
  - Uses dynamic `importlib.import_module` (*actually importing every module in Python*) combined with static `ast.parse` symbol verification across `backend/`, `tests/`, and root `.py` files.
- **Pytest Suites (`tests/`)**:
  - `tests/test_desktop_transformation.py` & `tests/test_desktop_and_status.py`: Verify desktop window behavior, Electron companion state, and status routes.
  - `tests/test_live_session.py`: Verifies WebSocket handshake and live session behavior.

#### 5-Question Breakdown
- **What is it?** ROSY's automated pre-flight safety inspector (`verify_imports.py` and `pytest` suites).
- **Why is it?** A single typo in an import path or a missing symbol can compile into a broken `.exe` that crashes on a user's machine.
- **How is it?** `verify_imports.py` scans every Python file with `ast.parse` and test-imports every module via `importlib.import_module`, while `pytest` exercises desktop, status, and live-session contracts end-to-end.
- **Respective Analogy**: The airline pre-flight checklist before takeoff—checking every gauge, flap, and radio frequency (`verify_imports.py` + `pytest`) before passengers ever board (`ROSY.exe`).
- **What if it is missing at that place, at that time?**
  - Without `verify_imports.py` and `pytest`, broken imports or regressions in standby triggers, DDAE, or memory initialization could slip silently into a packaged build.

| Verification Tool | How It Checks | What It Catches |
| :--- | :--- | :--- |
| **`scripts/verify_imports.py`** | `importlib.import_module` + `ast.parse` | Broken imports, missing symbols, syntax errors across all Python files |
| **`pytest tests/test_desktop_transformation.py tests/test_desktop_and_status.py`** | Automated unit & integration tests | Desktop companion, Electron state, and API status regressions |
| **`pytest tests/test_live_session.py`** | Live WebSocket handshake tests | Breakages in `/ws/live` connection and session startup |

---

# Epilogue — Reading ROSY from Head to Tail

Every file in ROSY now connects into one clear, unbroken chain:
1. **`run_desktop.py`** protects single-instance launch (`Local\ROSY_DESKTOP_SINGLE_INSTANCE_MUTEX`) and starts FastAPI + Electron.
2. **`desktop_electron/` & `frontend/`** render the floating 150px–400px DirectComposition Crystal Rose (`idleBreathe = 0.0`, `camDist = 4.15`) and capture 16kHz PCM audio + JPEG screen frames off the main thread.
3. **`backend/main.py`** streams full-duplex audio (`upstream()` / `downstream()`), delivers the `0.9s` personalized startup greeting, preserves context on `"are you there"`, unifies standby/sleep triggers, and dispatches instant DDAE actions.
4. **`backend/agent/rosy_agent.py` & `persona.py`** keep voice smooth via `NON_BLOCKING` background tool execution and enforce strict zero-hallucination source-of-truth rules.
5. **`backend/memory/`** remembers you permanently across SQL (`rosy_memory.db`), ChromaDB (`ONNXMiniLM_L6_V2`), and `gemini-2.5-flash` episodic distillation (`>= 2` turns).
6. **`backend/tools/` & `backend/security/`** act safely on Windows (`WinSta0\Default`), heal YouTube playback with trusted input (`f`, `k`, `m`), zoom tiny text (`subregion_ocr.py`), gate risky actions (`35s` `PermissionGuard`), and plug in MCP tools (`McpManager`).
7. **`scripts/build_desktop_exe.py` & `verify_imports.py`** package and verify everything into a clean, Start-Menu-ready `ROSY.exe`.
