# 📋 ROSY: Production-Ready Quality Audit, Code Efficiency Analysis & Technical Roadmap

> **Author**: Strict Evaluator & Production Quality Testing Architecture  
> **Status**: Comprehensive Production Readiness Evaluation  
> **Date**: November 2026  
> **Target Version**: ROSY 1.0.0 Production Hardened  

---

## 📑 Table of Contents
1. [Executive Evaluator Summary & Verdict](#1-executive-evaluator-summary--verdict)
2. [End-to-End Architectural Reality: The "Why, What & How"](#2-end-to-end-architectural-reality-the-why-what--how)
3. [Code Volume Audit: Is 800–2,000 Lines per File Necessary?](#3-code-volume-audit-is-8002000-lines-per-file-necessary)
   - [Deep Dive: `backend/tools/browser_tools.py` (2,106 lines)](#deep-dive-backendtoolsbrowser_toolspy-2106-lines)
   - [Deep Dive: `backend/tools/desktop_tools.py` (1,405 lines)](#deep-dive-backendtoolsdesktop_toolspy-1405-lines)
   - [Deep Dive: `backend/main.py` (1,145 lines)](#deep-dive-backendmainpy-1145-lines)
   - [Deep Dive: `frontend/widget.html` (1,396 lines)](#deep-dive-frontendwidgethtml-1396-lines)
   - [Modular Deconstruction Blueprint (Target: < 250 Lines/File)](#modular-deconstruction-blueprint-target--250-linesfile)
4. [Unnecessary Things Made in the Project (Bloat, Scaffolding & Overfitting)](#4-unnecessary-things-made-in-the-project)
5. [Necessary Things Missed in the Project (Gaps, Risks & Vulnerabilities)](#5-necessary-things-missed-in-the-project)
6. [Desktop Widget Tech Stack: Critical Decisions & Deprecations](#6-desktop-widget-tech-stack-critical-decisions--deprecations)
   - [The Runtime Verdict: Electron DirectComposition vs. PyWebView Edge WebView2](#the-runtime-verdict-electron-directcomposition-vs-pywebview-edge-webview2)
   - [Visual Render Architecture: WebGL2 Raymarching vs. HTML5 Canvas](#visual-render-architecture-webgl2-raymarching-vs-html5-canvas)
   - [Multi-Window Strategy: Decoupled Popout Menu vs. Integrated Overlay](#multi-window-strategy-decoupled-popout-menu-vs-integrated-overlay)
7. [Step-by-Step Production Roadmap & Quality Gate Instructions](#7-step-by-step-production-roadmap--quality-gate-instructions)

---

## 1. Executive Evaluator Summary & Verdict

### Production Readiness Rating: `C+ (Prototype-Heavy Functional Core)`
ROSY features an impressive, technologically advanced core: it achieves full-duplex 16kHz/24kHz bidirectional live voice streaming via Google ADK and Gemini Live, non-blocking tool execution callbacks (<5ms barge-in latency), an autonomous Playwright computer-use engine with viewport injection, and a three-tier memory architecture (SQLite + ChromaDB + Gemini Episodic Distillation).

However, from a **strict production-readiness and software engineering standpoint**, the project currently exhibits significant symptoms of **rapid prototype accretion**:
- **Massive "God Files"**: Three backend files exceed 1,000–2,100 lines each, with a single 800-line closure function in `main.py`.
- **Architectural Schism**: Two parallel desktop runtimes (PyWebView WinForms hacks vs. Electron DirectComposition) coexist without a unified standard.
- **Overfitted NLP Regexes**: The backend circumvents LLM function calling with hardcoded regex text-sniffers (e.g., hardcoded "abdul kalam" essays and acoustic substitution hacks).
- **Severe Workspace Clutter**: 464 MB of compiled PyInstaller binaries, 35+ disposable test scripts, 14 root screenshot dumps, and 11+ log files are committed without a `.gitignore`.
- **Missing Baseline Hardening**: Critical dependencies omitted from `requirements.txt`, unsafe `eval()` execution, and absence of automated Playwright installation.

---

## 2. End-to-End Architectural Reality: The "Why, What & How"

### The Why & What
- **What It Is**: ROSY (Reactive Operating System) is an autonomous multimodal desktop assistant combining speech-to-speech AI, screen perception, and physical Windows desktop/browser automation.
- **Why It Exists**: Voice assistants (Siri, Alexa) are passive informational bots incapable of touching the user's OS; traditional coding agents (Claude Code, Cursor) operate in shells without live conversational presence. ROSY bridges the gap: a visible, living companion on the desktop that can converse naturally with sub-500ms latency while navigating web applications and desktop tools.

### Current Component Topology
```mermaid
flowchart TD
    subgraph Presentation["Desktop Presentation Layer"]
        A[Electron Host: main.js] -->|DirectComposition Alpha| B[Companion Widget: widget.html]
        A -->|Native Screen Placement| C[Side Menu: menu.html]
        D[PyWebView Legacy: app_window.py] -.->|Deprecated WinForms CLR| B
    end

    subgraph Gateway["API & Communication Gateway"]
        B <-->|WebSocket: 16kHz PCM & Screen Frames| E[FastAPI: backend/main.py]
        E -->|LiveRequestQueue| F[Google ADK Runner: run_live]
    end

    subgraph Intelligence["Multimodal Intelligence Core"]
        F <-->|Bidirectional WebRTC / gRPC| G[Gemini Live API: gemini-3.1-flash-live-preview]
        F -->|Non-Blocking fast_tool_callback| H[Tool Interceptor & Action Queue]
    end

    subgraph Execution["Physical Actuation Engines"]
        H -->|Async CDP Port 9333| I[Playwright Chromium: browser_tools.py]
        H -->|Win32 / SendInput / Clip| J[Windows Desktop: desktop_tools.py]
        E -.->|Redundant DDAE Regex Sniffer| I
        E -.->|Redundant DDAE Regex Sniffer| J
    end

    subgraph Memory["Tri-Tier Memory Store"]
        F <-->|SQLAlchemy Async / aiosqlite| K[(Tier 1: SQL Relational - rosy_memory.db)]
        F <-->|ChromaDB + ONNX MiniLM| L[(Tier 2: Semantic Vector Store)]
        F <-->|Gemini 2.5 Flash Post-Session| M[(Tier 3: Episodic Distillation Bank)]
    end
```

---

## 3. Code Volume Audit: Is 800–2,000 Lines per File Necessary?

### The Direct Answer: **NO, IT IS NEITHER NECESSARY NOR BENEFICIAL.**
Having 800 to 2,100 lines per file in this project is **not** a sign of rich capability; it is a direct consequence of **code sprawl, repeated fallback blocks, missing utility abstractions, and mixing disparate architectural layers inside single files**.

Below is the objective breakdown of why these files bloated and what code is genuinely useful versus what is redundant:

---

### Deep Dive: `backend/tools/browser_tools.py` (2,106 lines)
| Line Segment | Responsibility | Is it Necessary? | Production Audit Verdict |
| :--- | :--- | :--- | :--- |
| **#L56–#L235** (~180 lines) | `BrowserManager` Singleton (Playwright startup, Proactor loop, tab tracker) | **Yes (Essential)** | High quality. Isolating Playwright onto a dedicated Windows Proactor loop prevents Uvicorn loop collisions. |
| **#L240–#L575** (~335 lines) | Basic Navigation & Google/Wikipedia search | **Partial (50% Bloat)** | Re-implements search queries across 3 engines with identical DOM extraction loops that could be a single 40-line parameterized method. |
| **#L578–#L740** (~160 lines) | YouTube Playback, Video List & Ordinal Clickers | **Partial (60% Bloat)** | Overfitted to YouTube DOM specifics. YouTube search and playback could be a unified 35-line script. |
| **#L741–#L1115** (~375 lines) | Bag-of-Words Anchor Resolver & Coordinate Clicker | **Partial (40% Bloat)** | Contains 5 redundant fallback levels (selector click $\rightarrow$ parent `<a>` anchor search $\rightarrow$ hardware coordinate projection $\rightarrow$ direct `page.goto()`). While resilient, the scoring algorithm has duplicated string cleaners and sticky header offsets. |
| **#L1116–#L1359** (~240 lines) | Smooth Mouse Wheel Scrolling & Keyboard typing | **Yes (Essential)** | 3-microstep wheel scrolling and neon click visualizer are solid UX primitives. |
| **#L1360–#L1850** (~490 lines) | Page Readers, Gmail scrapers, E-commerce Swatch Selectors | **No (75% Bloat)** | Hardcodes DOM selectors for Gmail (`.y6`, `.bog`, `.zF`) and generic swatch carousels. These belong in an autonomous computer-use vision loop, not hardcoded inside base browser tools. |
| **#L1851–#L2106** (~255 lines) | Legacy Wrappers & Diagnostic Exports | **No (100% Dead Code)** | Duplicate wrappers created during transition between blocking and non-blocking tool calls. |

**Summary for `browser_tools.py`**:  
- **Actually Useful**: ~700 lines.
- **Bloat / Redundancy / Overfitting**: ~1,400 lines (66% unnecessary code).

---

### Deep Dive: `backend/tools/desktop_tools.py` (1,405 lines)
| Line Segment | Responsibility | Is it Necessary? | Production Audit Verdict |
| :--- | :--- | :--- | :--- |
| **#L18–#L180** (~160 lines) | `COMMON_APPS` registry and Windows Executable Resolver | **Yes (Essential)** | Excellent registry lookup querying `PATH`, App Paths registry, and Office directories. |
| **#L181–#L370** (~190 lines) | Low-level Win32 Foreground Popping & Window Focusing | **Yes (Essential)** | Necessary to bypass Windows 11 foreground lock (`LockSetForegroundWindow`, `SwitchToThisWindow`). |
| **#L371–#L530** (~160 lines) | `desktop_open_app` & `desktop_close_app` with deduplication | **Yes (Essential)** | Atomic debounce and per-app async locks prevent duplicate window spawning. |
| **#L532–#L730** (~200 lines) | Calculator formula normalization & clipboard typing | **Partial (50% Bloat)** | Calculator paste typing is great; however, equation normalizers duplicate logic already handled in `system_tools.py`. |
| **#L731–#L1060** (~330 lines) | Structured Essay Generator & Notepad/Word document writing | **No (80% Bloat)** | Hardcodes artificial side headings and essay templates for "Abdul Kalam". The LLM itself should generate the text; desktop tools should simply paste whatever text is passed. |
| **#L1061–#L1405** (~345 lines) | `detect_desktop_actuation` (DDAE Regex Parsing Engine) | **No (90% Bloat)** | An ad-hoc natural language parser competing directly with Gemini's native function calling. Contains acoustic hacks like replacing "car repair manual" with "calculator". |

**Summary for `desktop_tools.py`**:  
- **Actually Useful**: ~550 lines.
- **Bloat / Redundancy / Overfitting**: ~850 lines (60% unnecessary code).

---

### Deep Dive: `backend/main.py` (1,145 lines)
| Line Segment | Responsibility | Is it Necessary? | Production Audit Verdict |
| :--- | :--- | :--- | :--- |
| **#L1–#L195** (~195 lines) | Environment bootstrap, CORS, WebSocket handshake tuning, imports | **Yes (Essential)** | Crucial handshake timeout extension (35s) for WebSocket resilience. |
| **#L196–#L298** (~100 lines) | Dynamic Startup Greeting Generator | **Partial (40% Bloat)** | Nice feature, but 100 lines of random string arrays belong in a `greetings.py` configuration file. |
| **#L300–#L1080** (~780 lines!) | Monolithic `websocket_endpoint` closure | **No (70% Bad Architecture)** | **Single function spanning 780 lines!** It nests `upstream()`, `downstream()`, `send_startup_greeting()`, `execute_and_report_progress()`, `inactivity_watchdog()`, and `action_feed()`. Inside `downstream()`, it re-implements DDAE tool dispatching with 25 `elif` branches! |
| **#L1109–#L1145** (~35 lines) | Static page routing (`/widget`, `/menu`, static mounts) | **Yes (Essential)** | Clean static asset endpoints. |

**Summary for `main.py`**:  
- **Actually Useful**: ~400 lines (when decomposed).
- **Bloat / Architectural Sprawl**: ~745 lines (65% architectural misplacement).

---

### Deep Dive: `frontend/widget.html` (1,396 lines)
| Component | Code Volume | Production Audit Verdict |
| :--- | :--- | :--- |
| **HTML Shell & Dock** | ~100 lines | Clean, responsive structure. |
| **Embedded GLSL Shaders** | ~650 lines | High-end WebGL2 SDF raymarched rose shader. **Should never be inline HTML strings**; belongs in `shaders/rose.frag` and `shaders/rose.vert` for readability, syntax highlighting, and asset caching. |
| **Embedded Client JavaScript** | ~640 lines | AudioWorklet player, pointer-capture dragging, WebSocket handlers, and context-menu hooks bundled in `<script>` tags. Should be in modular `widget.js`. |

---

### Modular Deconstruction Blueprint (Target: < 250 Lines/File)

To reach production-grade quality, the codebase must be refactored into focused, decoupled modules:

```
backend/
├── main.py                     # [~120 lines] FastAPI app, lifespan, route declarations
├── api/
│   ├── routes.py               # [~80 lines] REST health, widget, menu routes
│   └── websocket_session.py    # [~180 lines] WebSocket connection handler & task lifecycle
├── core/
│   ├── greeting_service.py     # [~70 lines] Contextual time/reconnect greetings
│   ├── standby_manager.py      # [~90 lines] Standby state machine & audio gating
│   └── inactivity_watchdog.py  # [~60 lines] 22s/45s idle watcher
├── tools/
│   ├── browser/
│   │   ├── manager.py          # [~180 lines] Playwright worker loop & context lifecycle
│   │   ├── navigation.py       # [~140 lines] Search, navigate, tab management
│   │   ├── interaction.py      # [~160 lines] Coordinate click, wheel scroll, typing
│   │   └── resolvers.py        # [~150 lines] Bag-of-words anchor & DOM scoring
│   ├── desktop/
│   │   ├── win32_window.py     # [~180 lines] Windows ctypes, focus, DWM hooks
│   │   ├── app_launcher.py     # [~150 lines] Registry resolution, debounce, app locks
│   │   └── typing_engine.py    # [~120 lines] Clipboard insertion & virtual keys
│   └── system_tools.py         # [~50 lines] Time, battery, AST-safe math
```

---

## 4. Unnecessary Things Made in the Project

The following items are redundant, dead, or harmful to production operations and should be removed:

### 1. 35+ Throwaway Diagnostic Scripts in `scripts/`
- Scripts like `scripts/test_actual_url_pixel.py`, `scripts/test_dwm_glass.py`, `scripts/test_chromakey.py`, `scripts/find_true_transparency.py`, etc., were created during one-time debugging of Windows alpha transparency.
- **Action**: Retain only `build_desktop_exe.py` and `verify_imports.py`; delete or archive the remaining 35+ test files into an untracked scratch folder.

### 2. Workspace Root Clutter
- **11 Log & Text Output Files**: `rosy_desktop.log` (1.7 MB), `err.log` (212 KB), `err_new.log`, `out.log`, `out_new.log`, `debug.log`, `console_err.txt`, `console_err2.txt`, `console_out.txt`, `console_out2.txt`, `uvicorn_err.txt`, `test_uvicorn_ok.txt`.
- **14 Debug Image Dumps**: `widget_sponge_menu_open.png`, `widget_sponge_test.png`, `playwright_widget_test.png`, `widget_debug_fixed.png`, `widget_640_open.png`, etc.
- **Stray Scratch Scripts**: `scratch_trans_test.py`, `scratch_trans_test.html`, `capture_screen.ps1`.
- **Action**: Delete all root logs, debug screenshots, and scratch scripts.

### 3. ~464 MB of Committed PyInstaller Build Directories (`dist/` and `build/`)
- `dist/ROSY/` (341 MB) and `build/ROSY/` (123 MB) contain machine-specific compilation output.
- **Action**: Add to `.gitignore` immediately; remove from git tracking.

### 4. Cloned External Reference Repository (`Widget_Reference/`)
- `Widget_Reference/bunny_pywebview_widget/` is an external demo repository taking up space.
- **Action**: Delete `Widget_Reference/` entirely.

### 5. DDAE Regex Overfitting & Hardcoded Benchmark Hacks
- `desktop_tools.py#L1206`: Hardcoding `"abdul kalam"` when the user says `"500 words"`.
- `main.py#L861`: Automatic essay creation on `"abdul kalam"` when the model mentions writing in Notepad.
- `desktop_tools.py#L1079`: Acoustic regex replacing `"car repair manual"` with `"calculator"`.
- **Action**: Eradicate these artificial patches. Rely strictly on genuine prompt directives in [`backend/agent/persona.py`](file:///c:/Users/nikhi/Downloads/AGENT%20ROSY/backend/agent/persona.py) and native ADK tool calling.

### 6. Duplicative Dual Tool Execution Paths
- Running regex transcript pattern-matching (DDAE) in `main.py` in parallel with ADK `FunctionTool` definitions causes race conditions and synthetic prompt collisions.
- **Action**: Unify tool calling through the official Google ADK `fast_tool_callback` flow.

---

## 5. Necessary Things Missed in the Project

The following essential production requirements are currently missing:

### 1. Root `.gitignore` (Critical Security Flaw)
- **Problem**: There is no `.gitignore` file.
- **Risk**: Credentials in `.env` can be accidentally committed to version control; 464 MB of build artifacts pollute git history.
- **Fix**: Create a standard `.gitignore` covering `.env`, `dist/`, `build/`, `*.log`, `*.db-wal`, `__pycache__/`, `.pytest_cache/`, and test media.

### 2. Missing Core Dependencies in `requirements.txt`
- The following runtime packages are imported in code but omitted from `requirements.txt`:
  - `chromadb>=0.5.0` (required by `backend/memory/vector_store.py`)
  - `psutil>=5.9.0` (required by `backend/tools/system_tools.py` for battery reporting)
  - `pywin32>=306` (required by `backend/tools/desktop_tools.py` and `app_window.py`)
  - `pythonnet>=3.0.0` (required by `app_window.py` for WinForms DWM hooks)
  - `pytest-asyncio>=0.23.0` (required for running test suites)
- **Fix**: Update `requirements.txt` with verified pinned versions.

### 3. Automated Playwright Browser Installation
- A fresh checkout cannot run browser computer-use without manually executing `playwright install chromium`.
- **Fix**: Add a setup check in `BrowserManager` that automatically runs `playwright install chromium` if the binary is absent, or provide an automated `scripts/setup_environment.py`.

### 4. Cross-Platform Guardrails & Mock Fallbacks
- Code in `desktop_tools.py` and `app_window.py` directly executes `ctypes.windll.user32` and `import winreg` at top-level or without checking `sys.platform == "win32"`.
- **Fix**: Wrap Windows-specific imports inside platform conditionals so ROSY can run headless backend servers on Linux/macOS.

### 5. Insecure Dynamic Code Evaluation
- In `backend/tools/system_tools.py#L22`:
  ```python
  result = eval(expression, {"__builtins__": {}}, allowed_names)
  ```
  This is vulnerable to Python subclass sandbox escapes.
- **Fix**: Replace `eval()` with a recursive AST visitor evaluating only arithmetic nodes (`ast.Add`, `ast.Sub`, `ast.Mult`, `ast.Div`, `ast.Constant`).

### 6. Database Migration Framework
- SQLite tables are generated via `Base.metadata.create_all()` without migration support (Alembic). Any change to `UserProfile` or `UserFact` models causes silent schema mismatches.
- **Fix**: Add Alembic migration scaffolding or a schema version table with automated column migrations.

### 7. Frontend WebSocket Reconnection Backoff
- `frontend/main.js` and `frontend/widget.html` do not implement exponential backoff reconnection if the WebSocket connection drops during speech.
- **Fix**: Implement exponential retry backoff (1s, 2s, 4s, 8s, max 15s) with UI status indication.

### 8. Cleanup Lifecycles for Zombie Chrome Processes
- Abrupt Python shutdowns leave isolated Chromium browser instances running in the background.
- **Fix**: Register `atexit` and `signal` handlers in `BrowserManager` to guarantee `browser.close()` and process termination.

---

## 6. Desktop Widget Tech Stack: Critical Decisions & Deprecations

### The Runtime Verdict: Electron DirectComposition vs. PyWebView Edge WebView2

| Evaluation Dimension | PyWebView + Edge WebView2 (`app_window.py`) | Electron Native Companion (`desktop_electron/`) | Production Recommendation |
| :--- | :--- | :--- | :--- |
| **Alpha Transparency** | ❌ **Brittle**: Requires Win32 DWM Glass extension, `TransparencyKey` RGB hacks (`#010203`), and causes cyan fringe or black box artifacts in Windows Dark Mode. | ✅ **Native & Flawless**: Chromium DirectComposition (`transparent: true`, `hasShadow: false`) renders pure sub-pixel alpha gradients with 0 fringe. | **Electron Wins** |
| **Taskbar Footprint** | ⚠️ **Inconsistent**: `skipTaskbar` in PyWebView often leaks windows into Alt-Tab and Windows taskbars on multi-monitor setups. | ✅ **Bulletproof**: `skipTaskbar: true` and `alwaysOnTop: 'screen-saver'` maintain zero taskbar presence. | **Electron Wins** |
| **Window Dragging** | ⚠️ **Laggy / Dropped**: Pointer capture in Edge WebView2 drops mouse deltas during high-speed drag; requires Python STA thread marshaling (`form.BeginInvoke`). | ✅ **Fluid Native**: Pointer Capture API (`setPointerCapture`) or Electron native frameless drag regions (`-webkit-app-region: drag`) handle 120Hz smooth movement. | **Electron Wins** |
| **Multi-Window Sync** | ❌ **Fragile**: Manually polling `GetWindowRect` via C-types to position side menu without overlapping screen edges. | ✅ **Native Screen API**: Uses Electron `screen.getDisplayNearestPoint` to dynamically flip menu left or right. | **Electron Wins** |
| **Binary Packaging** | ⚠️ **Large / Fragile**: PyInstaller produces a 340 MB bundle that must include PythonNet, Webview2 DLLs, and WinForms assemblies. | ✅ **Standard**: Packaged cleanly with `electron-builder` or runs as a lightweight client connecting to FastAPI. | **Electron Wins** |

> **Architectural Decision**: **Officially Deprecate PyWebView**.  
> Electron (`desktop_electron/`) is established as the sole, canonical desktop companion runtime. Retain `run_desktop_electron.py` and decommission `backend/desktop/app_window.py`.

---

### Visual Render Architecture: WebGL2 Raymarching vs. HTML5 Canvas
- **Current State**: `frontend/widget.html` uses a WebGL2 raymarched SDF Crystal Rose (IOR 2.380, chromatic dispersion 0.032, water ripple caustics 0.74, adaptive sky-cyan tint `#38bdf8`).
- **Verdict**: **Retain the WebGL2 Raymarching Shader**. It provides a distinctive, premium, luxury-tech aesthetic that differentiates ROSY from flat cartoon companions.
- **Action Required**: Extract the 650-line inline shader into external GLSL asset files (`frontend/shaders/rose.frag` and `frontend/shaders/rose.vert`).

---

### Multi-Window Strategy: Decoupled Popout Menu vs. Integrated Overlay
- **Decision**: **Retain the Decoupled External Popout Window (`menu.html`)**.
- **Rationale**: An integrated overlay inside the companion window expands the transparent window's bounding box, creating invisible click-blocking dead zones on the user's desktop. Decoupling the 290x440px obsidian glass menu keeps the rose widget tight and non-intrusive.

---

## 7. Step-by-Step Production Roadmap & Quality Gate Instructions

To transform ROSY into a rock-solid, production-grade agent, execute the following 5-phase plan:

### Phase 1: Repository Hygiene & Security Lockdown
1. Create `.gitignore` in repository root:
   ```gitignore
   .env
   dist/
   build/
   *.spec
   *.log
   *.txt
   *.png
   *.mp4
   *.webm
   rosy_memory.db*
   test_chroma/
   Widget_Reference/
   __pycache__/
   .pytest_cache/
   ```
2. Remove all committed log files, root screenshot PNGs, scratch files (`scratch_trans_test.*`, `capture_screen.ps1`), and delete `Widget_Reference/`.
3. Clean out obsolete diagnostic scripts from `scripts/`, preserving only production utilities.

### Phase 2: Dependency & Cross-Platform Remediation
1. Update `requirements.txt`:
   ```txt
   google-adk>=2.14.0
   google-genai>=2.30.0
   fastapi>=0.130.0
   uvicorn>=0.34.0
   websockets>=15.0.0
   playwright>=1.49.0
   python-dotenv>=1.0.0
   pydantic>=2.10.0
   SQLAlchemy>=2.0.0
   aiosqlite>=0.21.0
   chromadb>=0.5.0
   psutil>=5.9.0
   requests>=2.32.0
   aiohttp>=3.10.0
   pystray>=0.19.0
   Pillow>=10.0.0
   pywin32>=306; sys_platform == 'win32'
   pythonnet>=3.0.0; sys_platform == 'win32'
   pytest>=8.0.0
   pytest-asyncio>=0.23.0
   ```
2. In `backend/tools/system_tools.py`, replace `eval()` with an AST mathematical evaluator.
3. Add a platform check utility (`is_windows()`) to guard all Win32 API calls in `desktop_tools.py`.

### Phase 3: Modular Deconstruction of God Files
1. **Deconstruct `backend/main.py`**:
   - Extract `_GLOBAL_SESSION_STATE` and greeting logic into `backend/core/greetings.py`.
   - Extract WebSocket session handling and upstream/downstream loops into `backend/api/session_handler.py`.
   - Reduce `main.py` to <150 lines.
2. **Deconstruct `backend/tools/browser_tools.py`**:
   - Separate into `browser/manager.py`, `browser/actions.py`, and `browser/resolvers.py`.
   - Remove redundant e-commerce swatch carousels and hardcoded Gmail selectors.
3. **Deconstruct `backend/tools/desktop_tools.py`**:
   - Separate Win32 window APIs into `desktop/win32_window.py`.
   - Separate application launching into `desktop/launcher.py`.
   - Remove hardcoded "abdul kalam" text generators.

### Phase 4: Voice Loop & Tool Dispatch Unification
1. Retire the redundant regex DDAE dispatcher from `main.py`.
2. Consolidate all tool actuation under Google ADK's `fast_tool_callback` in `backend/agent/rosy_agent.py`.
3. Ensure speech directives in `backend/agent/persona.py` naturally guide the model to call tools and report status without synthetic regex intervention.

### Phase 5: Desktop Packaging Standardization
1. Standardize desktop execution around Electron: `npm start` inside `desktop_electron/` or `python run_desktop_electron.py`.
2. Configure `electron-builder` in `desktop_electron/package.json` to generate clean, signed Windows installer binaries (`.exe`), replacing the 340 MB PyInstaller bundle.
3. Remove or deprecate `backend/desktop/app_window.py` and `run_desktop.py`.

---

## 🏁 Quality Checklist for Production Release

- [ ] Repository size reduced from >500 MB to <50 MB (excluding virtualenv).
- [ ] No file exceeds 350 lines of code.
- [ ] 0 hardcoded test phrases ("abdul kalam", acoustic overrides) in production paths.
- [ ] All imported packages pinned and verified in `requirements.txt`.
- [ ] Full test suite (`pytest tests/ -v`) passes 100% cleanly without warnings.
- [ ] Desktop companion runs via Electron DirectComposition with 0 cyan fringe or taskbar footprint.
- [ ] Safe AST mathematical evaluation active with 0 use of raw `eval()`.
- [ ] `CONTEXT.md` line numbers 100% synchronized with all modularized targets.
