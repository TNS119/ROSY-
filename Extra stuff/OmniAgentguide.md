# 🌐 OmniAgent Master Architecture & Implementation Guide
### *Deep-Dive Learnings from the Multimodal Live Agent Series & Reference Repositories*

This guide synthesizes the architectural paradigms, engineering patterns, and lessons learned from the **Omni Agent / Gemini Live** series and its official open-source reference implementations (`cuppibla/live-dj`, `cuppibla/fashionmind`, `cuppibla/browsermind`, `cuppibla/memory_agent`, and `cuppibla/adk_tutorial`).

It serves as both a **standalone educational masterclass** and an **operational blueprint** for developing **ROSY** (Reactive Operating system).

---

## 📑 Table of Contents
1. [Core Paradigm Shift: Turn-Based vs. Omni-Streaming Agents](#1-core-paradigm-shift-turn-based-vs-omni-streaming-agents)
2. [Video & Repository Breakdown](#2-video--repository-breakdown)
   - [Module 1: `live-dj` — The Nervous System (Full-Duplex Voice & Native Barge-In)](#module-1-live-dj--the-nervous-system-full-duplex-voice--native-barge-in)
   - [Module 2: `live-vision-agent` — The Eyes (Real-Time Vision & Multimodal Ingestion)](#module-2-live-vision-agent--the-eyes-real-time-vision--multimodal-ingestion)
   - [Module 3: `browsermind` — The Hands (Autonomous Browser Actuation & Computer Use)](#module-3-browsermind--the-hands-autonomous-browser-actuation--computer-use)
   - [Module 4: `memory_agent` — The Mind (Stateful Multi-Agent & Tri-Tier Memory)](#module-4-memory_agent--the-mind-stateful-multi-agent--tri-tier-memory)
   - [Module 5: `fashionmind` — The Master Synthesis (Production Multimodal Stylist)](#module-5-fashionmind--the-master-synthesis-production-multimodal-stylist)
3. [Master Architectural Schemas](#3-master-architectural-schemas)
4. [Direct Blueprint for ROSY (Phases 3, 4 & 5)](#4-direct-blueprint-for-rosy-phases-3-4--5)
5. [Pitfalls, Invariants & Best Practices Checklist](#5-pitfalls-invariants--best-practices-checklist)

---

## 1. Core Paradigm Shift: Turn-Based vs. Omni-Streaming Agents

### The Traditional Chatbot Model (Broken ❌)
```
User speaks ➔ Speech-to-Text (STT) ➔ LLM generates text ➔ Text-to-Speech (TTS) ➔ User hears
[Latency: 2.5s - 6.0s | Stilted turn-taking | Impossible to interrupt | Zero emotion/nuance]
```

### The Omni-Streaming Model (Gemini Live / ADK ✅)
```
User speaks / Camera streams 
           │ (16kHz PCM audio & JPEG frames over WebSocket)
           ▼
┌────────────────────────────────────────────────────────┐
│  Gemini Live API (Native Multimodal Audio & Vision)    │
│  • Direct acoustic-to-acoustic reasoning               │
│  • Sub-400ms latency (<human conversation threshold)   │
│  • Real-time bidirectional voice activity detection   │
│  • Instant hardware & acoustic barge-in (<5ms)         │
└────────────────────────────────────────────────────────┘
           │
           ▼ (24kHz raw PCM audio chunks + tool calls)
User hears voice / Browser window acts on desktop / Memory commits
```

---

## 2. Video & Repository Breakdown

---

### Module 1: `live-dj` — The Nervous System (Full-Duplex Voice & Native Barge-In)
*Reference Repository:* [`cuppibla/live-dj`](https://github.com/cuppibla/live-dj)  
*Core Persona:* "Mira" — A charismatic, late-night radio DJ.

#### 1. Architectural Purpose
To prove that voice interaction can feel like an authentic phone call or face-to-face chat where either party can interrupt at any word.

#### 2. Key Engineering Patterns & Components
* **AudioWorklet Ingestion (`pcm-processor.js`)**:
  - Web Audio API standard workers run on the UI thread and suffer from stutter when DOM elements animate.
  - `AudioWorkletNode` runs on a dedicated high-priority audio rendering thread. It takes microphone audio (typically 44.1kHz or 48kHz float32) and downsamples it into **16kHz 16-bit linear PCM**.
* **PCM Timeline Player (`pcm-player.js`)**:
  - Downstream audio chunks arrive as raw 24kHz PCM binary buffers.
  - Chunks are scheduled consecutively along `AudioContext.currentTime` with sub-millisecond precision.
* **Instant Barge-In (Interruption Handling)**:
  - When the user speaks while the agent is talking, the Gemini Live model signals an interrupt.
  - The client catches this and purges all scheduled buffers instantly ($<5\text{ms}$), silencing the speaker with zero residual echo.
* **`LiveRequestQueue` vs. Direct Sockets**:
  - In raw WebSockets, sending audio concurrently while waiting for a response creates race conditions.
  - `LiveRequestQueue` provides an asynchronous buffer queue with `send_realtime(Blob(mime_type="audio/pcm"))`, decoupling user audio ingestion from server event loops.

#### 3. What to Adopt for ROSY
* Keep the AudioWorklet downsampler and <5ms timeline buffer purge intact.
* Maintain the `LiveRequestQueue` for thread-safe audio dispatch.

---

### Module 2: `live-vision-agent` — The Eyes (Real-Time Vision & Multimodal Ingestion)
*Reference Repository:* [`cuppibla/live-vision-agent`](https://github.com/cuppibla)  
*Core Capability:* Live camera and screen perception inside the speech loop.

#### 1. Architectural Purpose
Enable the agent to visually perceive the physical world (webcam) or digital workspace (screen share) without interrupting active speech or stalling the audio buffer.

#### 2. Key Engineering Patterns & Components
* **Hardware-Accelerated Canvas Downsampling**:
  - Raw 1080p/4K webcam or screen video streams consume tens of megabytes per second.
  - An offscreen HTML5 `<canvas>` downsamples frames before transmission:
    - **Webcam Profile**: 640px max dimension, JPEG quality 0.65 (optimized for rapid physical motion and objects).
    - **Screen Share Profile**: 1920px max dimension, JPEG quality 0.90 (optimized for fine typography, code syntax, and small UI buttons).
* **Dual Perception Ingestion Modes**:
  - **Snapshot Mode**: Dispatched on demand (user click or speech trigger) to capture a single crisp frame.
  - **Adaptive Stream Mode**: Dispatched continuously at 1.0–2.5 FPS.
* **In-Tab Cursor Compositing**:
  - Web browsers strip the mouse cursor from `getDisplayMedia` capture.
  - An active `mousemove` listener paints a high-visibility SVG reticle/arrow onto the canvas before JPEG conversion, allowing the model to answer *"Where is my cursor right now?"*.
* **Prompt Grounding Invariants**:
  - **Absolute Recency Bias**: The model must ground answers strictly in the single most recent frame.
  - **Zero Hallucination Bounds**: If an object or price is not visibly rendered in the current frame, the model must explicitly state it cannot see it rather than guessing.

---

### Module 3: `browsermind` — The Hands (Autonomous Browser Actuation & Computer Use)
*Reference Repository:* [`cuppibla/browsermind`](https://github.com/cuppibla/browsermind)  
*Video Reference:* [`xDL5DFMo1-Y` — "How voice AI agents control your browser"](https://youtu.be/xDL5DFMo1-Y)  
*Core Capability:* "Talk to your browser" — Voice-guided web navigation, clicking, typing, and scraping.

#### 1. Architectural Purpose
Empowers the AI agent with physical "hands" to manipulate the web in real time on the user's desktop while maintaining fluent speech.

#### 2. Key Video & Repository Lessons from `xDL5DFMo1-Y`
* **The Real-Time Browser Control Loop**:
  - The live loop consists of four rapid phases: `Observe (Screenshot) ➔ Reason (Multimodal Decision) ➔ Act (CDP Command) ➔ Observe (Follow-up Viewport)`.
  - The model does not navigate with text alone: it emits structured Chrome DevTools Protocol (CDP) commands (`Page.navigate`, `Input.dispatchMouseEvent`, `Input.dispatchKeyEvent`).
* **Why Screenshots Are Essential for Grounding**:
  - Traditional web scraping (dumping raw HTML/DOM into prompts) floods context windows, strips visual layout, and fails on client-rendered React/Vue SPAs.
  - Feeding fresh viewport screenshots directly into the Gemini Live multimodal stream allows the model to see buttons, input bars, shopping cards, and layout states exactly as the human user sees them.
* **Tool Classification via `fast_tool_callback` (Async Actions vs Synchronous Reads)**:
  - *Rule 1: Slow Action Tools Run Asynchronously*: Navigating, typing, clicking, and scrolling are background operations. Blocking the audio stream for $>500\text{ms}$ halts downstream speech and causes audio stuttering. The callback dispatches the tool to an executor and returns an instant acknowledgment.
  - *Rule 2: Read Operations Require Cohesion*: When the model needs return data to decide what to say next (e.g. checking an account balance, reading battery status), the read must be instantaneous ($<150\text{ms}$) or delivered via streaming text update.
* **Server-Side Guardrails and Confirmation for Consequential Steps**:
  - Financial checkouts, order submissions, account deletions, and administrative commands must never run unsupervised.
  - A server-side checkpoint intercepts high-impact actions and demands verbal ("Yes, proceed") or UI card confirmation before execution.

---

### Module 3B: Tool Calling Masterclass from `Sdrpso7IKtU`
*Reference Repository:* [`cuppibla/live-dj`](https://github.com/cuppibla/live-dj)  
*Video Reference:* [`Sdrpso7IKtU` — "Give your voice AI agent real abilities (tool calling)"](https://youtu.be/Sdrpso7IKtU)  
*Core Capability:* Live tool calling without breaking the streaming conversation loop.

#### 1. Core Principles from `Sdrpso7IKtU`
* **The 4-Step Cycle**: `Declare ➔ Decide ➔ Execute ➔ Return`.
  - *Declare*: Provide tools as clean Python functions with explicit typing and comprehensive docstrings.
  - *Decide*: The live multimodal model decides when to act based on user speech and tool descriptions.
  - *Execute*: Your application acts mid-conversation without interrupting speech.
  - *Return*: Results feed back to the model or UI telemetry seamlessly.
* **The Docstring Rule: "Wrong tool called? Fix the description"**:
  - The model's sole understanding of when and why to use a tool comes from its name, argument types, and docstring.
  - Ambiguous or generic descriptions cause the model to either hallucinate answers with words or pick the wrong tool.
  - Every tool description must explicitly state:
    1. The exact scenario and keywords when to call it.
    2. Expected parameters with concrete examples.
    3. What side-effect occurs on the user's computer.
* **The Two Golden Rules of Live Agent Tooling**:
  1. *Keep Every Tool Instant*: Never sleep or block synchronously inside the live session.
  2. *Put Your Policy in One `before_tool_callback`*: Enforce security, rate limits, debouncing, and permission checks in a single centralized interceptor before any tool touches the operating system.

---

### Module 4: `memory_agent` — The Mind (Stateful Multi-Agent & Tri-Tier Memory)
*Reference Repository:* [`cuppibla/memory_agent`](https://github.com/cuppibla/memory_agent) & [`adk_tutorial`](https://github.com/cuppibla/adk_tutorial)  
*Core Capability:* Moving from amnesic chatbots to durable, stateful assistants that remember across sessions.

#### 1. The 6-Step Evolution of Agent Memory
The `memory_agent` repository models the progression of memory across 6 architectural steps:

```
┌────────────────────────────────────────────────────────────────────────┐
│ STEP 1: Session Agent     ──► In-memory transient state per connection│
│ STEP 2: Multi-Agent       ──► Delegating tasks across specialized agents│
│ STEP 3: Persistent Agent  ──► Relational SQL store for structured facts │
│ STEP 4: Stateful Agent    ──► Session resumption & checkpointing       │
│ STEP 5: Profile Agent     ──► Semantic vector retrieval for preferences │
│ STEP 6: Memory Bank       ──► Automatic episodic memory distillation   │
└────────────────────────────────────────────────────────────────────────┘
```

#### 2. Detailed Breakdown of Each Step

* **Step 1: Session Agent (`step_01_session_agent`)**:
  - Implements `InMemorySessionService`.
  - Every connection receives a `session_id`. Messages and tool outputs are tracked during the active session but wiped on restart.

* **Step 2: Multi-Agent (`step_02_multi_agent`)**:
  - Uses Google ADK's hierarchical agent structure.
  - A Root Agent orchestrates specialized subagents (e.g., Search Agent, Math Agent, Memory Agent) via declarative tool delegation.

* **Step 3: Persistent Agent (`step_03_persistent_agent`)**:
  - Integrates a relational database (SQLite via `aiosqlite` or PostgreSQL via `asyncpg`) managed with SQLAlchemy ORM.
  - **Why SQL?** Relational tables provide 100% deterministic, ACID-compliant recall for structured facts:
    - User account ID, email, name, location.
    - Explicit flags (e.g. `preferred_language = "te"`, `browser_headless = False`).
    - Numerical data (order IDs, reservation dates, inventory counts).
  - Eliminates LLM hallucination for factual, structured attributes.

* **Step 4: Stateful Agent (`step_04_stateful_agent`)**:
  - Checkpoints agent state across turns.
  - Enables session resumption: a user can disconnect their WebSocket, reconnect 10 minutes later, and resume the exact conversational context without re-uploading state.

* **Step 5: Profile Agent (`step_05_profile_agent`)**:
  - Employs **Dense Vector Retrieval** (ChromaDB or Vertex AI Vector Search).
  - Stores unstructured user traits, past interests, and conversational knowledge as vector embeddings.
  - When the user asks a question, semantic similarity search retrieves relevant memories and injects them into the prompt context.

* **Step 6: Memory Bank (`step_06_multimodal_agent`)**:
  - Implements Google ADK's `after_agent_callback` lifecycle hook.
  - When a conversational session ends, an asynchronous evaluator distills the conversation transcript into **enduring core memories**:
    - *"User lives in Hyderabad and prefers explanations in Telugu."*
    - *"User is researching quantum computing and superconductivity."*
  - Automatically commits these memories to persistent storage. Next time the user connects, their memory profile is loaded on turn 1.

---

### Module 5: `fashionmind` — The Master Synthesis (Production Multimodal Stylist)
*Reference Repository:* [`cuppibla/fashionmind`](https://github.com/cuppibla/fashionmind)  
*Core Persona:* A real-time voice fashion stylist who inspects outfits over video.

#### 1. Architectural Purpose
Demonstrates how Voice (Full Duplex) + Vision (Webcam) + Memory (SQL + Memory Bank) + Actuation unite in a real-world commercial application.

#### 2. Key Engineering Innovations
* **Zero-Latency In-Context Product Recommendations**:
  - Traditional systems invoke a database tool search every time a user asks for a recommendation (costing 2–4 seconds of voice silence).
  - `fashionmind` pre-injects the active product catalog directly into the agent's prompt context. The model recommends specific catalog items in **0ms tool overhead**.
* **Dual Ingestion over a Single WebSocket**:
  - Continuous mic PCM audio streamed via `send_realtime()`.
  - Discrete camera JPEG frames injected via `send_content()`.
* **Local vs. Remote Barge-In**:
  - Client-side RMS energy gate provides instant speech muting even before the server-side VAD packet traverses the network.

---

## 3. Master Architectural Schemas

### End-to-End Multimodal Omni-Agent Lifecycle

```mermaid
graph TD
    subgraph ClientLayer ["Client / Desktop Interface"]
        User([User]) <-->|Spoken Voice 16kHz PCM| AW[AudioWorklet: pcm-processor.js]
        User <-->|Video / Screen Capture| Canvas[HTML5 Canvas Downsampler]
        AW <-->|Binary PCM Chunks| WSClient[WebSocket Bridge: main.js]
        Canvas -->|JPEG Blobs| WSClient
        WSClient -->|24kHz Audio Stream| Player[PCM Player: <5ms Barge-in]
    end

    subgraph Gateway ["FastAPI Gateway & WebSocket Core"]
        WSClient <-->|Full-Duplex WS| Endpoint["/ws Endpoint"]
        Endpoint -->|Upstream Task| LRQ[LiveRequestQueue]
        Endpoint <--|Downstream Task| Runner[ADK Runner: run_live]
        Endpoint <--|Telemetry Feed| ActionQ[action_events Queue]
    end

    subgraph Brain ["Gemini Live Engine & Tools"]
        LRQ <-->|WebRTC / gRPC| LiveModel["Gemini 3.1 Flash Live (Aoede Voice)"]
        LiveModel -->|Tool Calls| Interceptor[fast_tool_callback]
        Interceptor -->|Background Dispatch| Hands[Playwright Chromium Window]
        Interceptor -->|Instant Status| ActionQ
    end

    subgraph MemoryTier ["Tri-Tier Hybrid Memory Architecture"]
        Runner <-->|ACID Facts| SQL[(SQLite / PostgreSQL: Deterministic Facts)]
        Runner <-->|Semantic Search| Vector[(ChromaDB: Preference Embeddings)]
        Runner <-->|Episodic Distillation| Bank[(ADK Memory Bank: Cross-Session Recall)]
    end
```

---

## 4. Direct Blueprint for ROSY (Phases 3, 4 & 5)

### Phase 3: Browser Hands & Actuation *(Completed & Verified ✅)*
* **Headed Execution**: Visible maximized Chromium window on desktop (`BROWSER_HEADLESS=false`).
* **Dual-Layer Search Architecture**:
  - Layer 1: Sub-300ms REST summary extraction (Wikipedia REST API + DuckDuckGo).
  - Layer 2: Live browser navigation to the actual article page.
* **Progressive Companion Updates**: Vocal status updates (*"Opening Wikipedia on your screen now..."*) and live UI telemetry badges (`opening_window` ➔ `navigating` ➔ `loading` ➔ `completed`).
* **Multilingual Fluency**: Speaks Telugu and English dynamically.

---

### Phase 4: Tri-Tier Hybrid Memory *(Next Step ⏳)*
Building on `cuppibla/memory_agent` and `cuppibla/fashionmind`:

```
┌────────────────────────────────────────────────────────────────────────┐
│ TIER A: Relational SQL Store (`backend/memory/sql_store.py`)          │
│ • Database: SQLite via SQLAlchemy async (`rosy_memory.db`)             │
│ • Tables:                                                              │
│   - `user_profiles` (user_id, display_name, language_code, voice_pref)│
│   - `user_settings` (browser_headed, dynamic_size, mute_state)         │
│   - `task_history` (task_id, tool_name, query, timestamp, status)      │
│ • Rationale: 100% deterministic, zero-hallucination fact recall.       │
├────────────────────────────────────────────────────────────────────────┤
│ TIER B: Semantic Vector Store (`backend/memory/vector_store.py`)       │
│ • Engine: ChromaDB / fast local sentence-transformers                  │
│ • Embeds open-ended user interests, technical notes, and past Q&A.    │
│ • Rationale: Instant similarity retrieval for relevant context.        │
├────────────────────────────────────────────────────────────────────────┤
│ TIER C: Episodic Memory Bank (`backend/memory/memory_bank.py`)         │
│ • Hook: `after_agent_callback` on session close                        │
│ • Summarizes session conversations into durable core traits:           │
│   "User is studying quantum computing and prefers answers in Telugu."  │
│ • Commits directly to disk so ROSY remembers across restarts.          │
└────────────────────────────────────────────────────────────────────────┘
```

---

### Phase 5: Native Desktop Transformation & Modular Companion Widget *(Planned ⏳)*
* **Architecture**: Microsoft Edge WebView2 + PyWebView.
* **Packaging**: Single unified Python runner (`run_desktop.py`) with ~75MB final binary size.
* **Widget Lifecycle**:
  - **Light Blue Translucent Widget**: Always-on-top, draggable 120px canvas hovering on the desktop.
  - **Modular Rendering Engine**: `<canvas id="companionCanvas">` supporting:
    1. *Mode 1 (Audio Bubble)*: Real-time frequency-reactive glowing aura (`#38BDF8`).
    2. *Mode 2 (2D Sprites)*: Preston Blair lip-sync visemes and animations.
    3. *Mode 3 (3D Mesh)*: Three.js / WebGL 2.0 glTF avatar with mouse cursor head tracking.
  - **Right-Click Context Menu (Zero Emojis)**:
    - Settings (Opens full Settings window).
    - Widget Size: Interactive slider (80px – 240px).
    - Camera: On / Off.
    - Screen Share: On / Off.
    - Standby Mode / Wake.
    - Exit ROSY.
  - **System Tray Resident (`pystray`)**: Background persistence with `Alt + Space` hotkey.

---

## 5. Pitfalls, Invariants & Best Practices Checklist

| Domain | ❌ What Breaks (Bad Pattern) | ✅ What Works (Omni Pattern) |
| :--- | :--- | :--- |
| **Audio** | Running audio downsampling on the main JavaScript UI thread (causes dropouts on animations). | Run downsampler in dedicated `AudioWorkletNode` (`pcm-processor.js`). |
| **Barge-in** | Waiting for the server network round-trip to pause audio when the user speaks. | Immediate client-side timeline buffer purge in $<5\text{ms}$ upon interrupt signal. |
| **Tools** | Executing blocking `page.goto()` inside the live runner loop (halts audio synthesis). | Decouple heavy tools via `fast_tool_callback` + background execution with instant status ack. |
| **Search** | Relying solely on slow DOM element clicking for search (fails on layout shifts). | Dual-Layer Search: sub-300ms REST extraction + concurrent browser navigation. |
| **Vision** | Guessing offscreen elements, buttons, or price tags from parametric LLM weights. | Grounded truth invariant: answer strictly from physical rendered pixels in the latest frame. |
| **Memory** | Dumping raw multi-turn chat transcripts into prompt context (causes token bloat & drift). | Tri-Tier separation: Relational SQL for facts + Vector for similarities + Memory Bank for traits. |
| **Errors** | Saying robotic phrases like *"Something went wrong with the search"*. | Progressive companion status: announce action, report network delay, and present result. |

---

*Document generated and synchronized with repository architecture. For implementation tracking, refer to [`docs/PLAN.md`](file:///c:/Users/nikhi/Downloads/AGENT%20ROSY/docs/PLAN.md) and [`docs/TASKS.md`](file:///c:/Users/nikhi/Downloads/AGENT%20ROSY/docs/TASKS.md).*
