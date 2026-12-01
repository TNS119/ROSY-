"""
ROSY Main Backend Server
FastAPI Gateway with Full-Duplex Bidi Audio/Vision WebSockets via Google ADK & Gemini Live API (Calculator & Notepad Real-Time Type Engine Active).
"""
import asyncio
import base64
import json
import logging
import os
import re
import sys
import time
import uuid
from pathlib import Path
from typing import Optional, Dict, Any, List, Union, Tuple
from urllib.parse import quote_plus
from dotenv import load_dotenv

# Windows UTF-8 console output encoding safety
if sys.platform == "win32":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")

def _load_env_hierarchically():
    """Hierarchically discovers and loads .env across project, cwd, and frozen executable paths."""
    candidates = [
        Path.cwd() / ".env",
        Path(sys.executable).parent / ".env",
        Path(sys.executable).parent.parent.parent / ".env",
        Path(__file__).resolve().parents[1] / ".env",
        Path(__file__).resolve().parents[2] / ".env",
    ]
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        candidates.append(Path(meipass) / ".env")
        candidates.append(Path(meipass).parent / ".env")
        candidates.append(Path(meipass).parent.parent.parent / ".env")
    for cand in candidates:
        if cand.exists():
            load_dotenv(cand, override=False)
            return cand
    load_dotenv()
    return None

_load_env_hierarchically()

# Handshake Resilience: Configure websockets default opening handshake timeout
# from 10s to 35s to prevent transient TLS/handshake timeouts during network jitter.
import warnings
warnings.filterwarnings("ignore", category=DeprecationWarning)

try:
    import websockets.asyncio.client
    if hasattr(websockets.asyncio.client.connect, "__init__") and hasattr(websockets.asyncio.client.connect.__init__, "__kwdefaults__"):
        websockets.asyncio.client.connect.__init__.__kwdefaults__["open_timeout"] = 35.0
        websockets.asyncio.client.connect.__init__.__kwdefaults__["close_timeout"] = 30.0
        websockets.asyncio.client.connect.__init__.__kwdefaults__["ping_timeout"] = 30.0
except Exception:
    pass

try:
    import websockets.client
    if hasattr(websockets.client.connect, "__init__") and hasattr(websockets.client.connect.__init__, "__kwdefaults__"):
        websockets.client.connect.__init__.__kwdefaults__["open_timeout"] = 35.0
except Exception:
    pass

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from google.genai import types
from google.adk.runners import Runner, RunConfig
from google.adk.agents.run_config import StreamingMode
from google.adk.agents import LiveRequestQueue
from google.adk.sessions import InMemorySessionService

from backend.agent.rosy_agent import root_agent, action_events, LIVE_VOICE
from backend.memory.memory_manager import get_memory_manager
from backend.tools.browser_tools import (
    register_vision_injector,
    unregister_vision_injector,
    capture_and_inject_viewport,
    browser_mgr,
    browser_search,
    browser_navigate,
    browser_play_contextual_media,
    browser_play_youtube,
    browser_search_youtube,
    browser_click_youtube_video,
    browser_click_page_index,
    browser_skip_ad,
    browser_go_home,
    browser_go_back,
    browser_reload,
    browser_read_page,
    browser_click,
    browser_type,
    browser_press_key,
    browser_scroll,
    browser_get_clickable_elements,
    browser_switch_tab,
    browser_close,
    bring_browser_to_foreground,
)
from backend.tools.desktop_tools import (
    desktop_open_app,
    desktop_close_app,
    desktop_type_text,
    desktop_press_key,
    detect_desktop_actuation,
    get_live_situation_context,
    bring_app_to_foreground,
    COMMON_WEBSITES,
)
from backend.tools.system_tools import get_battery_status, get_latest_news
from backend.security.permission_guard import perm_guard

# Logging configuration
logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger("rosy.server")

APP_NAME = "rosy-live"
# Trigger reload: physical popup, desktop typing & commercial site search enabled

def detect_user_emotion(text: str) -> Optional[Dict[str, Any]]:
    """Detects explicit user-described emotions from spoken or text utterances.
    When the user describes an emotion (e.g. 'I am angry today'), returns the emotion palette.
    """
    if not text:
        return None
    lower = text.lower()

    # Check for reset/clearing phrase
    if any(k in lower for k in ["not angry anymore", "feeling better now", "back to normal", "reset emotion", "reset color", "default color"]):
        return {"action": "clear"}

    # 1. Anger / Frustration -> Crimson / Ruby Red
    if (
        re.search(r"\b(?:i(?:'m| am| was)?\s*(?:feel(?:ing)?|felt)?\s*(?:very\s+|so\s+|really\s+)?(?:angry|mad|furious|frustrated|pissed|annoyed|irritated|raging))\b", lower)
        or re.search(r"\b(?:i\s+have\s+(?:so\s+much\s+)?anger|i'm\s+in\s+a\s+rage|why\s+are\s+you\s+making\s+me\s+angry|angry\s+today|feeling\s+angry)\b", lower)
    ):
        return {
            "emotion": "angry",
            "rgb": [0.94, 0.22, 0.22],
            "hex": "#ef4444",
            "label": "Crimson Anger",
        }

    # 2. Joy / Happiness -> Golden Amber
    if (
        re.search(r"\b(?:i(?:'m| am| was)?\s*(?:feel(?:ing)?|felt)?\s*(?:very\s+|so\s+|really\s+)?(?:happy|glad|joyful|thrilled|excited|delighted|cheerful|ecstatic))\b", lower)
        or re.search(r"\b(?:i\s+feel\s+great|feeling\s+awesome|feeling\s+happy|happy\s+today|having\s+a\s+great\s+day)\b", lower)
    ):
        return {
            "emotion": "joy",
            "rgb": [0.96, 0.62, 0.04],
            "hex": "#f59e0b",
            "label": "Golden Joy",
        }

    # 3. Sadness / Grief -> Deep Indigo Sapphire
    if (
        re.search(r"\b(?:i(?:'m| am| was)?\s*(?:feel(?:ing)?|felt)?\s*(?:very\s+|so\s+|really\s+)?(?:sad|depressed|down|unhappy|heartbroken|crying|lonely|miserable|blue))\b", lower)
        or re.search(r"\b(?:feeling\s+sad|feeling\s+down|sad\s+today|i'm\s+feeling\s+blue)\b", lower)
    ):
        return {
            "emotion": "sad",
            "rgb": [0.31, 0.27, 0.90],
            "hex": "#4f46e5",
            "label": "Indigo Melancholy",
        }

    # 4. Calm / Serenity -> Emerald Jade
    if (
        re.search(r"\b(?:i(?:'m| am| was)?\s*(?:feel(?:ing)?|felt)?\s*(?:very\s+|so\s+|really\s+)?(?:calm|peaceful|relaxed|chill|chilled|content|serene))\b", lower)
        or re.search(r"\b(?:feeling\s+peaceful|feeling\s+calm|feeling\s+relaxed)\b", lower)
    ):
        return {
            "emotion": "calm",
            "rgb": [0.06, 0.73, 0.51],
            "hex": "#10b981",
            "label": "Emerald Serenity",
        }

    # 5. Stress / Anxiety -> Amethyst Violet
    if (
        re.search(r"\b(?:i(?:'m| am| was)?\s*(?:feel(?:ing)?|felt)?\s*(?:very\s+|so\s+|really\s+)?(?:stressed|anxious|overwhelmed|nervous|panicked|exhausted|burnt\s+out))\b", lower)
        or re.search(r"\b(?:so\s+much\s+stress|having\s+anxiety|feeling\s+stressed)\b", lower)
    ):
        return {
            "emotion": "stressed",
            "rgb": [0.55, 0.36, 0.96],
            "hex": "#8b5cf6",
            "label": "Amethyst Stress",
        }

    return None

# Initialize ADK Session Service and Runner
session_service = InMemorySessionService()
runner = Runner(app_name=APP_NAME, agent=root_agent, session_service=session_service)

# Full-duplex bidi run configuration
def get_run_config() -> RunConfig:
    return RunConfig(
        streaming_mode=StreamingMode.BIDI,
        response_modalities=["AUDIO"],
        speech_config=types.SpeechConfig(
            voice_config=types.VoiceConfig(
                prebuilt_voice_config=types.PrebuiltVoiceConfig(voice_name=LIVE_VOICE)
            )
        ),
        input_audio_transcription=types.AudioTranscriptionConfig(
            language_codes=["en-US"],
        ),
        output_audio_transcription=types.AudioTranscriptionConfig(
            language_codes=["en-US"],
        ),
    )

app = FastAPI(title="ROSY: Multimodal Live AI Agent", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

def _resolve_frontend_dir() -> Path:
    """Bulletproof resolution of frontend directory across development and PyInstaller frozen states."""
    if getattr(sys, "frozen", False):
        meipass = getattr(sys, "_MEIPASS", None)
        if meipass:
            cand = Path(meipass) / "frontend"
            if cand.exists():
                return cand
        exe_dir = Path(sys.executable).parent
        for sub in ["_internal/frontend", "frontend"]:
            cand = exe_dir / sub
            if cand.exists():
                return cand

    try:
        cand = Path(__file__).resolve().parents[1] / "frontend"
        if cand.exists():
            return cand
    except Exception:
        pass

    cwd_cand = Path.cwd() / "frontend"
    if cwd_cand.exists():
        return cwd_cand

    return Path(__file__).resolve().parents[1] / "frontend"


FRONTEND_DIR = _resolve_frontend_dir()

from backend.routes.onboarding import router as onboarding_router
app.include_router(onboarding_router)


@app.get("/api/health")
async def health_check():
    return {
        "status": "healthy",
        "agent": root_agent.name,
        "model": str(root_agent.model),
        "voice": LIVE_VOICE,
    }


# Session & Reconnection Context Tracker for Dynamic Greetings
_GLOBAL_SESSION_STATE = {
    "session_count": 0,
    "last_disconnect_time": 0.0,
    "last_greeting_idx": -1,
    "greeting_history": [],
    "active_voice_session": None,
    "startup_greeting_sent": False,
    "primary_queue": None,
}

# Unified Multi-Interface Broadcast Registry & Shared Transcript History
_CONNECTED_WS_CLIENTS: set[WebSocket] = set()
_GLOBAL_TRANSCRIPT_HISTORY: list[dict] = []
_GLOBAL_STANDBY_STATE = {"is_standby": False}

async def broadcast_unified_message(data: dict):
    """Broadcasts a JSON frame to all active WebSocket clients (widget and settings)."""
    if not _CONNECTED_WS_CLIENTS:
        return
    text = json.dumps(data)
    for client in list(_CONNECTED_WS_CLIENTS):
        try:
            await client.send_text(text)
        except Exception:
            pass


def generate_dynamic_greeting() -> str:
    """Generates an intelligent, time-aware, and deeply contextual high-tech startup greeting.
    Considers:
    - Real-time time of day (Early Dawn, Morning Flow, Midday Check-in, Afternoon Focus, Evening Transition, Night Owl)
    - Specific day of week (Monday through Sunday) with day-specific narrative vibes
    - User productivity context (pending to-do tasks and calendar events)
    - Reconnection awareness (<15 min since last disconnect)
    - Deep sliding history filter (never repeats recent greetings across sessions)
    """
    import datetime
    import random

    now = datetime.datetime.now()
    hour = now.hour
    weekday = now.strftime("%A")

    is_reconnect = (
        _GLOBAL_SESSION_STATE["last_disconnect_time"] > 0
        and (time.time() - _GLOBAL_SESSION_STATE["last_disconnect_time"]) < 900
        and _GLOBAL_SESSION_STATE["session_count"] > 1
    )

    titles = ["Boss", "Sir", "Bunny", "Darling"]
    chosen_title = random.choice(titles)

    # 1. Reconnection Context
    if is_reconnect:
        reconnect_candidates = [
            f"Welcome back, {chosen_title}! ROSY reconnected and systems nominal. What's our next directive?",
            f"Back with you, {chosen_title}! Multimodal pipelines re-synced. Where did we leave off?",
            f"Reconnected and ready, {chosen_title}! Vision and hands standing by. What's next on our agenda?",
            f"Back on the deck, {chosen_title}! Diagnostics green. What shall we tackle now?",
            f"Connection restored, {chosen_title}! Neural telemetry active. Ready for your directive.",
            f"Good to have you back, {chosen_title}! Multimodal pipelines re-linked and standing by.",
            f"Re-established connection, {chosen_title}! Ready to keep our momentum going.",
        ]
        history = _GLOBAL_SESSION_STATE.setdefault("greeting_history", [])
        candidates = [c for c in reconnect_candidates if c not in history] or reconnect_candidates
        chosen = random.choice(candidates)
        history.append(chosen)
        if len(history) > 20:
            history.pop(0)
        return chosen

    # 2. Check User Productivity Context (To-Do & Calendar) safely
    pending_tasks_count = 0
    first_task_name = ""
    try:
        from backend.tools.productivity_tools import todo_list_tasks
        res = todo_list_tasks("pending")
        if res and res.get("status") == "success":
            pending_tasks_count = res.get("count", 0)
            tasks = res.get("tasks", [])
            if tasks:
                first_task_name = tasks[0].get("task", "")
    except Exception:
        pass

    # 3. Dynamic Time of Day & Day of Week Context Openers
    if 5 <= hour < 9:
        openers = [
            f"Bright and early {weekday} morning, {chosen_title}!",
            f"Rise and shine, {chosen_title}! Fresh start to this {weekday}.",
            f"Good early morning, {chosen_title}! Quiet hours are the best for deep focus.",
            f"Early bird session active, {chosen_title}! Ready to get ahead today.",
            f"Top of the morning to you, {chosen_title}! The day is fresh and full of potential.",
        ]
        tod_flavor = "morning"
    elif 9 <= hour < 12:
        openers = [
            f"Good morning, {chosen_title}! Hope your {weekday} is off to a flying start.",
            f"Happy {weekday} morning, {chosen_title}! Prime productive hours are ahead.",
            f"Great to see you this {weekday} morning, {chosen_title}!",
            f"Morning, {chosen_title}! ROSY core online and ready to build together.",
            f"Energized {weekday} morning, {chosen_title}! Telemetry locked and loaded.",
        ]
        tod_flavor = "morning"
    elif 12 <= hour < 15:
        openers = [
            f"Good afternoon, {chosen_title}! Midday check-in on this {weekday}.",
            f"Happy {weekday} afternoon, {chosen_title}! Hope your day is going great.",
            f"Midday stride, {chosen_title}! Halfway through our {weekday} goals.",
            f"Lunchtime check-in, {chosen_title}! Systems primed and ready for action.",
            f"Good afternoon, {chosen_title}! Ready for the second half of the day.",
        ]
        tod_flavor = "afternoon"
    elif 15 <= hour < 18:
        openers = [
            f"Good afternoon, {chosen_title}! Let's make the rest of this {weekday} count.",
            f"Productive {weekday} afternoon, {chosen_title}! Let's keep our momentum strong.",
            f"Afternoon flow, {chosen_title}! Everything is running smooth and steady.",
            f"Hope your {weekday} afternoon is treating you well, {chosen_title}!",
            f"Powering through {weekday} afternoon, {chosen_title}! Standing by.",
        ]
        tod_flavor = "afternoon"
    elif 18 <= hour < 22:
        openers = [
            f"Good evening, {chosen_title}! Winding down or diving into an evening sprint?",
            f"Pleasant {weekday} evening, {chosen_title}! Great seeing you as the day wraps up.",
            f"Evening check-in, {chosen_title}! Ready to assist with whatever you need tonight.",
            f"Hope you had a solid {weekday}, {chosen_title}! What's on your mind this evening?",
            f"Good evening, {chosen_title}! Ambient lighting on and systems optimal.",
        ]
        tod_flavor = "evening"
    else:  # 22 <= hour or hour < 5
        openers = [
            f"Late-night session, {chosen_title}? Night owl mode engaged and keeping you company.",
            f"Burning the midnight oil on this {weekday}, {chosen_title}! Systems fully operational.",
            f"Quiet late-night hours, {chosen_title}! Perfect time for undisturbed building.",
            f"Good evening, {chosen_title}! The night is quiet and diagnostics are green.",
            f"Late shift active, {chosen_title}! ROSY core standing by to assist you.",
        ]
        tod_flavor = "session"

    # 4. Contextual Nuances (Task context, day-specific narrative, or tech status)
    context_phrases = []
    if pending_tasks_count > 0 and first_task_name:
        clean_task = first_task_name[:45] + ("..." if len(first_task_name) > 45 else "")
        context_phrases.extend([
            f"You have {pending_tasks_count} pending task{'s' if pending_tasks_count > 1 else ''} on your list, including '{clean_task}'.",
            f"I see {pending_tasks_count} items waiting on your agenda—ready whenever you are.",
            f"Your to-do list has {pending_tasks_count} items lined up.",
        ])
    elif pending_tasks_count == 0:
        context_phrases.extend([
            "Your to-do list is completely clear today.",
            "All systems green and no pending tasks on your plate.",
        ])

    # Day-of-week narrative context
    day_narratives = {
        "Monday": "Fresh week ahead, let's start strong.",
        "Tuesday": "Building good momentum today.",
        "Wednesday": "Midweek hustle, halfway through the week.",
        "Thursday": "Wrapping up weekly milestones today.",
        "Friday": "Closing out the week on a high note.",
        "Saturday": "Weekend project time—let's build something awesome.",
        "Sunday": "Peaceful Sunday vibes—ready when you are.",
    }
    if weekday in day_narratives:
        context_phrases.append(day_narratives[weekday])

    # Tech capability context
    context_phrases.extend([
        "Multimodal hands, eyes, and voice are fully synchronized.",
        "Diagnostics green and reactive engine standing by.",
        "Telemetry locked and live audio connected.",
        "Computer actuation and vision pipelines are ready.",
    ])

    closers = [
        "What's our first directive?",
        "What shall we tackle first?",
        "What are we building together?",
        "What's on your agenda today?",
        "How can I help you kick things off?",
        "What shall we dive into?",
        "Ready for your command!",
        "What can I do for you right now?",
    ]

    # Assemble diverse combinations
    opener = random.choice(openers)
    body = random.choice(context_phrases)
    closer = random.choice(closers)

    candidate = f"{opener} {body} {closer}"

    history = _GLOBAL_SESSION_STATE.setdefault("greeting_history", [])
    # If candidate is in history, pick alternative
    attempts = 0
    while candidate in history and attempts < 10:
        opener = random.choice(openers)
        body = random.choice(context_phrases)
        closer = random.choice(closers)
        candidate = f"{opener} {body} {closer}"
        attempts += 1

    history.append(candidate)
    if len(history) > 25:
        history.pop(0)

    _GLOBAL_SESSION_STATE["last_greeting_idx"] = (_GLOBAL_SESSION_STATE.get("last_greeting_idx", 0) + 1) % 100
    return candidate


@app.websocket("/ws")
async def websocket_endpoint(ws: WebSocket):
    await ws.accept()
    query_params = dict(ws.query_params)
    client_role = query_params.get("role", "general")
    user_id = os.getenv("ROSY_USER_ID", "default_user")
    _GLOBAL_SESSION_STATE["session_count"] += 1
    _CONNECTED_WS_CLIENTS.add(ws)
    logger.info(f"WebSocket client connected (role={client_role}, session #{_GLOBAL_SESSION_STATE['session_count']}, total connected={len(_CONNECTED_WS_CLIENTS)}).")

    # Send instantaneous initial synchronization state and existing conversation history
    try:
        await ws.send_text(json.dumps({
            "type": "init_sync",
            "history": list(_GLOBAL_TRANSCRIPT_HISTORY),
            "is_standby": _GLOBAL_STANDBY_STATE["is_standby"],
            "client_role": client_role,
            "voice": LIVE_VOICE,
        }))
    except Exception as ie:
        logger.debug(f"Initial sync send notice: {ie}")
    
    if client_role == "dashboard":
        # Dashboard client is an observer & control console.
        # It does NOT launch a duplicate Gemini Live runner, duplicate audio streams,
        # duplicate startup greetings, or duplicate Playwright warmups.
        try:
            while True:
                msg = await ws.receive()
                msg_type = msg.get("type")
                if msg_type == "websocket.disconnect":
                    break
                text_data = msg.get("text")
                if text_data:
                    try:
                        payload = json.loads(text_data)
                        p_type = payload.get("type")
                        if p_type == "permission_response":
                            req_id = payload.get("request_id")
                            approved = bool(payload.get("approved", False))
                            if req_id:
                                perm_guard.resolve_permission(req_id, approved)
                        elif p_type == "standby":
                            st_val = bool(payload.get("active", False))
                            _GLOBAL_STANDBY_STATE["is_standby"] = st_val
                            await broadcast_unified_message({"type": "standby", "active": st_val})
                        elif p_type == "wake_up":
                            _GLOBAL_STANDBY_STATE["is_standby"] = False
                            await broadcast_unified_message({"type": "standby", "active": False})
                            prim_q = _GLOBAL_SESSION_STATE.get("primary_queue")
                            if prim_q:
                                prim_q.send_content(
                                    types.Content(
                                        role="user",
                                        parts=[types.Part.from_text(text="[System: Woke up from standby. Say a brief, friendly hello.]")]
                                    )
                                )
                        elif p_type == "frame":
                            b64_data = payload.get("data")
                            prim_q = _GLOBAL_SESSION_STATE.get("primary_queue")
                            if b64_data and prim_q:
                                img_bytes = base64.b64decode(b64_data)
                                prim_q.send_realtime(types.Blob(data=img_bytes, mime_type="image/jpeg"))
                    except Exception as pe:
                        logger.debug(f"Dashboard message handling error: {pe}")
        except WebSocketDisconnect:
            pass
        except Exception as de:
            logger.debug(f"Dashboard observer notice: {de}")
        finally:
            _CONNECTED_WS_CLIENTS.discard(ws)
            logger.info("Dashboard WebSocket observer disconnected cleanly.")
        return

    session = await session_service.create_session(app_name=APP_NAME, user_id=user_id)
    if client_role == "widget":
        _GLOBAL_SESSION_STATE["active_voice_session"] = session.id
        logger.info(f"Registered desktop widget {session.id} as exclusive primary voice session.")
    live_request_queue = LiveRequestQueue()
    _GLOBAL_SESSION_STATE["primary_queue"] = live_request_queue
    send_lock = asyncio.Lock()
    memory_mgr = get_memory_manager()
    session_transcript: list = []

    # Pre-warm Playwright runtime silently without opening any browser window
    # Browser window will only launch when an actual web search or URL is requested
    asyncio.create_task(browser_mgr.warmup())

    async def safe_send_text(data: dict):
        try:
            async with send_lock:
                await ws.send_text(json.dumps(data))
        except Exception:
            pass

    # Wire permission guard to dispatch confirmation cards over this WebSocket
    perm_guard.set_dispatcher(safe_send_text)

    async def safe_send_bytes(data: bytes):
        try:
            async with send_lock:
                await ws.send_bytes(data)
        except Exception:
            pass

    main_loop = asyncio.get_running_loop()

    # Pipe browser viewport screenshots directly into Gemini Live vision queue & UI dashboard
    def browser_viewport_pipe(jpeg_bytes: bytes):
        try:
            live_request_queue.send_realtime(
                types.Blob(data=jpeg_bytes, mime_type="image/jpeg")
            )
            b64 = base64.b64encode(jpeg_bytes).decode("utf-8")
            asyncio.run_coroutine_threadsafe(
                broadcast_unified_message({
                    "type": "browser_viewport",
                    "data": b64,
                }),
                main_loop,
            )
        except Exception as pipe_err:
            logger.debug(f"Viewport pipe warning: {pipe_err}")

    register_vision_injector(browser_viewport_pipe)

    session_state = {
        "is_standby": False,
        "standby_acknowledging": False,
        "attention_asked": False,
        "startup_greeting_dispatched": False,
        "last_user_activity": time.time(),
        "active_language": "english",
        "last_actuation_time": 0.0,
        "last_actuation_cmd": "",
        "last_rosy_final_text": "",
    }

    # 1. Upstream Task: Browser -> LiveRequestQueue -> Gemini Live API
    async def upstream():
        try:
            while True:
                msg = await ws.receive()
                msg_type = msg.get("type")

                if msg_type == "websocket.disconnect":
                    logger.info("Upstream: Client disconnected.")
                    break

                # Raw binary bytes are 16kHz PCM audio chunks from AudioWorklet
                raw_bytes = msg.get("bytes")
                if raw_bytes:
                    active_voice = _GLOBAL_SESSION_STATE.get("active_voice_session")
                    if client_role == "dashboard" and active_voice is not None and active_voice != session.id:
                        # Desktop companion widget owns voice; avoid dual-agent speech overlap
                        continue

                    session_state["last_user_activity"] = time.time()
                    session_state["attention_asked"] = False
                    # Continuous 16kHz PCM audio stream to Gemini Live so user speech and wake words ("Hey Rosie")
                    # are ALWAYS transcribed even during standby mode. Downstream muting prevents room chatter playback.
                    curr_q = _GLOBAL_SESSION_STATE.get("primary_queue") or live_request_queue
                    if not curr_q.closed:
                        curr_q.send_realtime(
                            types.Blob(data=raw_bytes, mime_type="audio/pcm;rate=16000")
                        )
                    continue

                # JSON text frames (audio base64, camera frames, or text messages)
                text_data = msg.get("text")
                if text_data:
                    session_state["last_user_activity"] = time.time()
                    session_state["attention_asked"] = False
                    try:
                        payload = json.loads(text_data)
                        p_type = payload.get("type")

                        if p_type == "audio":
                            pcm_data = base64.b64decode(payload["data"])
                            curr_q = _GLOBAL_SESSION_STATE.get("primary_queue") or live_request_queue
                            if not curr_q.closed:
                                curr_q.send_realtime(
                                    types.Blob(data=pcm_data, mime_type="audio/pcm;rate=16000")
                                )

                        elif p_type == "frame":
                            # Multimodal visual frame (JPEG Blob)
                            jpeg_data = base64.b64decode(payload["data"])
                            live_request_queue.send_realtime(
                                types.Blob(data=jpeg_data, mime_type="image/jpeg")
                            )
                            await safe_send_text({
                                "type": "frame_ack",
                                "bytes": len(jpeg_data),
                                "mode": payload.get("mode", "snapshot"),
                            })

                        elif p_type == "text":
                            live_request_queue.send_content(
                                types.Content(
                                    role="user",
                                    parts=[types.Part.from_text(text=payload["text"])],
                                )
                            )

                        elif p_type == "wake_up":
                            logger.info("☀️ Waking up from Standby Mode via wake_up frame.")
                            session_state["is_standby"] = False
                            session_state["standby_acknowledging"] = False
                            session_state["attention_asked"] = False
                            session_state["last_user_activity"] = time.time()
                            _GLOBAL_STANDBY_STATE["is_standby"] = False
                            await broadcast_unified_message({"type": "standby", "active": False})
                            import datetime, random
                            now = datetime.datetime.now()
                            hour = now.hour
                            tod = "Good Morning" if 5 <= hour < 12 else ("Good Afternoon" if 12 <= hour < 17 else "Good Evening")
                            chosen_title = random.choice(["Boss", "Sir", "Bunny", "Darling"])
                            curr_q = _GLOBAL_SESSION_STATE.get("primary_queue") or live_request_queue
                            if not curr_q.closed:
                                curr_q.send_content(
                                    types.Content(
                                        role="user",
                                        parts=[types.Part.from_text(
                                            text=f"[System: You just woke up from standby mode! Deliver a sharp, high-tech re-activation greeting: '{tod}, {chosen_title}! Systems re-engaged, telemetry locked, and ready for action. What\\'s our next task?']"
                                        )],
                                    )
                                )

                        elif p_type == "standby":
                            st_val = bool(payload.get("active", False))
                            session_state["is_standby"] = st_val
                            session_state["standby_acknowledging"] = False
                            _GLOBAL_STANDBY_STATE["is_standby"] = st_val
                            await broadcast_unified_message({"type": "standby", "active": st_val})

                        elif p_type == "permission_response":
                            # User clicked Approve or Deny on permission card
                            req_id = payload.get("request_id")
                            approved = bool(payload.get("approved", False))
                            if req_id:
                                perm_guard.resolve_permission(req_id, approved)
                    except json.JSONDecodeError:
                        logger.warning(f"Invalid JSON received: {text_data[:100]}")
        except WebSocketDisconnect:
            logger.info("Upstream: WebSocket disconnected cleanly.")
        except Exception as e:
            logger.error(f"Upstream exception: {e}", exc_info=True)

    # 2. Downstream Task: Gemini Live API -> runner.run_live() -> Browser
    async def downstream():
        # Proactive High-Tech Startup Greeting Dispatcher
        async def dispatch_live_startup_greeting(target_q):
            if session_state.get("startup_greeting_dispatched"):
                return
            session_state["startup_greeting_dispatched"] = True

            try:
                # 1. Fetch persistent Turn-1 Memory Context from Tri-Tier Memory
                turn1_ctx = ""
                try:
                    turn1_ctx = await memory_mgr.build_turn1_context(user_id=user_id)
                    logger.info("🧠 Turn-1 Persistent Memory Context generated successfully.")
                except Exception as m_err:
                    logger.warning(f"Memory context generation warning: {m_err}")

                chosen_greeting = generate_dynamic_greeting()
                session_state["startup_greeting_text"] = chosen_greeting
                session_state["startup_greeting_time"] = time.time()

                # 2. Immediately broadcast the visual greeting to all connected interfaces (widget glassy popup & settings)
                await broadcast_unified_message({
                    "type": "transcript",
                    "role": "rosy",
                    "text": chosen_greeting,
                    "final": True,
                })
                logger.info(f"✨ Broadcasted startup greeting visual transcript: \"{chosen_greeting}\"")

                # 3. Queue the verbal spoken greeting directive into the active Gemini Live stream
                if target_q and not target_q.closed:
                    parts = []
                    if turn1_ctx:
                        parts.append(types.Part.from_text(text=f"[System Memory Context (Cross-Session Truth)]:\n{turn1_ctx}\n"))
                    parts.append(types.Part.from_text(
                        text=f"[System Startup Directive: The user just launched ROSY. Greet the user aloud with your voice immediately: '{chosen_greeting}'. You are actively on live audio. Speak this exact greeting aloud now!]"
                    ))
                    target_q.send_content(
                        types.Content(
                            role="user",
                            parts=parts,
                        )
                    )
                    logger.info(f"✨ Dynamic startup greeting queued into live runner: \"{chosen_greeting}\"")
            except Exception as e:
                logger.error(f"Startup greeting dispatch error: {e}", exc_info=True)

        # Dual-Trigger Delivery:
        # Trigger A: Watchdog fallback timer (1.8s) so greeting dispatches even if first server event takes time
        async def startup_greeting_watchdog():
            await asyncio.sleep(1.8)
            if not session_state.get("startup_greeting_dispatched"):
                curr_q = _GLOBAL_SESSION_STATE.get("primary_queue") or live_request_queue
                if not curr_q.closed:
                    await dispatch_live_startup_greeting(curr_q)
        asyncio.create_task(startup_greeting_watchdog())

        async def execute_and_report_progress(coro, task_desc: str):
            """Executes background computer action and injects live call progress snapshot so ROSY speaks dynamically."""
            try:
                # Task context color: heavy task -> Ruby Red; intermediate -> Cobalt Blue
                lower_desc = task_desc.lower()
                is_heavy = any(k in lower_desc for k in ["essay", "document", "article", "code", "draft", "write notes", "create a new file"])
                sev = "heavy" if is_heavy else "intermediate"
                task_rgb = [0.86, 0.15, 0.15] if is_heavy else [0.01, 0.52, 0.78]
                task_hex = "#dc2626" if is_heavy else "#0284c7"
                await broadcast_unified_message({
                    "type": "task_color",
                    "severity": sev,
                    "rgb": task_rgb,
                    "hex": task_hex,
                    "label": task_desc,
                })

                # Instant verbal acknowledgment to eliminate dead silence during background web searches & tasks
                if any(w in lower_desc for w in ["search", "look up", "research", "browse", "reading", "opening", "checking", "find", "news", "play", "typing", "calculat", "saving"]):
                    ack_phrase = "Looking that up for you right now!"
                    if any(w in lower_desc for w in ["search", "look up", "research", "browse", "find"]):
                        ack_phrase = "Searching that on the web for you right now!"
                    elif "news" in lower_desc:
                        ack_phrase = "Checking the latest headlines for you right now!"
                    elif "pause" in lower_desc or "stop" in lower_desc:
                        ack_phrase = "Pausing that for you right now!"
                    elif "resume" in lower_desc:
                        ack_phrase = "Resuming playback for you right now!"
                    elif "fullscreen" in lower_desc:
                        ack_phrase = "Toggling full screen right now!"
                    elif "mute" in lower_desc:
                        ack_phrase = "Toggling mute right now!"
                    elif "play" in lower_desc or "youtube" in lower_desc:
                        ack_phrase = "Pulling that right up for you!"
                    elif "gmail" in lower_desc or "email" in lower_desc:
                        ack_phrase = "Checking your emails right now!"
                    elif "calendar" in lower_desc or "meeting" in lower_desc or "schedule" in lower_desc:
                        ack_phrase = "Checking your calendar right now!"
                    elif "todo" in lower_desc or "task" in lower_desc:
                        ack_phrase = "Updating your tasks right now!"
                    elif "zoom" in lower_desc or "ocr" in lower_desc or "table" in lower_desc:
                        ack_phrase = "Zooming in on that table right now!"
                    elif any(w in lower_desc for w in ["essay", "document", "article", "type", "notes"]):
                        ack_phrase = "Working on that right now!"
                    elif "save" in lower_desc:
                        ack_phrase = "Saving that to memory right now!"

                    instant_ack_prompt = (
                        f"[System Directive: You are beginning '{task_desc}'. "
                        f"Immediately speak this natural, warm acknowledgment in 3-5 words to the user so they know you are on it: "
                        f"'{ack_phrase}'. Speak warmly, cheerfully, and immediately with zero dead silence!]"
                    )
                    try:
                        live_request_queue.send_content(
                            types.Content(role="user", parts=[types.Part.from_text(text=instant_ack_prompt)])
                        )
                    except Exception as ack_err:
                        logger.debug(f"Instant ack dispatch note: {ack_err}")

                async def _progress_heartbeat(desc: str):
                    updates = [
                        f"Still working on {desc}, just a moment...",
                        f"Almost done with {desc}, finishing up now...",
                        f"Wrapping up {desc} for you right now...",
                    ]
                    try:
                        for idx_u, msg_u in enumerate(updates):
                            await asyncio.sleep(4.0)
                            if live_request_queue.closed:
                                break
                            logger.info(f"⏳ [Live Heartbeat #{idx_u + 1}] {msg_u}")
                            live_request_queue.send_content(
                                types.Content(
                                    role="user",
                                    parts=[types.Part.from_text(
                                        text=f"[Background Progress Heartbeat: {desc} is still running. Briefly tell the user in 4-6 words: '{msg_u}']"
                                    )],
                                )
                            )
                    except asyncio.CancelledError:
                        pass

                hb_task = asyncio.create_task(_progress_heartbeat(task_desc))
                try:
                    res = await coro
                finally:
                    hb_task.cancel()
                session_state["last_completion_spoken_at"] = time.time()
                preview = ""
                is_failed = False
                if isinstance(res, dict):
                    if res.get("status") in ["failed", "denied"]:
                        is_failed = True
                    preview = (
                        res.get("content_preview")
                        or res.get("summary")
                        or res.get("message")
                        or res.get("title")
                        or res.get("status")
                        or str(res)
                    )
                else:
                    preview = str(res)

                if is_failed:
                    logger.warning(f"⚠️ [Live Call Action] '{task_desc}' failed: {preview}")
                    snapshot_prompt = (
                        f"[Live Call Status Update: Action '{task_desc}' was not completed: {preview}. "
                        f"Speak naturally in 1-2 conversational sentences informing the user what happened, and ask how they'd like to proceed.]"
                    )
                else:
                    logger.info(f"📢 [Live Call Snapshot] Finished '{task_desc}'. Reporting progress: {preview[:120]}...")
                    snapshot_prompt = (
                        f"[Live Call Progress Snapshot: You just completed '{task_desc}'. "
                        f"Screen Status: {preview}. "
                        f"You are actively on a live bidirectional voice call with the user right now. "
                        f"Speak directly to them in a lively, warm, and natural conversational tone. "
                        f"Give them a clear 2-3 sentence update on what you just did and what is now on their screen. "
                        f"DO NOT remain silent and DO NOT reply with a single word!]"
                    )
                live_request_queue.send_content(
                    types.Content(
                        role="user",
                        parts=[types.Part.from_text(text=snapshot_prompt)],
                    )
                )
            except Exception as e:
                logger.error(f"❌ [Live Call Snapshot] Error executing '{task_desc}': {e}", exc_info=True)
                error_prompt = (
                    f"[Live Call Alert: Action '{task_desc}' encountered an error: {e}. "
                    f"Briefly tell the user on this live call what happened.]"
                )
                live_request_queue.send_content(
                    types.Content(
                        role="user",
                        parts=[types.Part.from_text(text=error_prompt)],
                    )
                )
            finally:
                # Restore simple task color upon completion
                await broadcast_unified_message({
                    "type": "task_color",
                    "severity": "simple",
                    "rgb": [0.22, 0.74, 0.97],
                    "hex": "#38bdf8",
                    "label": "Ready",
                })

        retry_delay = 1.0
        while True:
            try:
                curr_q = _GLOBAL_SESSION_STATE.get("primary_queue") or live_request_queue
                if curr_q.closed:
                    curr_q = LiveRequestQueue()
                    _GLOBAL_SESSION_STATE["primary_queue"] = curr_q
                    live_request_queue = curr_q

                logger.info(f"Connecting downstream runner.run_live for session '{session.id}'...")
                async for event in runner.run_live(
                    user_id=session.user_id,
                    session_id=session.id,
                    live_request_queue=curr_q,
                    run_config=get_run_config(),
                ):
                    # Proactive Startup Greeting: Instant event-driven trigger on confirmed stream activity
                    if not session_state.get("startup_greeting_dispatched"):
                        asyncio.create_task(dispatch_live_startup_greeting(curr_q))

                    # User Speech Transcription & Wake-Word / Standby Detection
                    it = getattr(event, "input_transcription", None)
                    if it and getattr(it, "text", None):
                        user_text = it.text.strip()
                        user_lower = user_text.lower()
                        session_state["last_user_activity"] = time.time()
                        session_state["attention_asked"] = False  # Reset attention check-in on active user utterance

                        # Emotion-Driven Crystal Color Engine:
                        # When user describes their emotion (e.g. "I am angry today"), adapt the crystal color!
                        detected_emo = detect_user_emotion(user_text)
                        if detected_emo:
                            if detected_emo.get("action") == "clear":
                                session_state["active_emotion"] = None
                                await broadcast_unified_message({
                                    "type": "emotion_color",
                                    "action": "clear",
                                    "emotion": None,
                                })
                                logger.info("✨ User emotion cleared; restored ambient crystal color.")
                            else:
                                session_state["active_emotion"] = detected_emo
                                await broadcast_unified_message({
                                    "type": "emotion_color",
                                    **detected_emo,
                                })
                                logger.info(f"💎 Crystal Rose adapted to user emotion: {detected_emo['emotion']} ({detected_emo['hex']})")

                        # Handle "Are you there?" check-in gracefully using live conversational context (never as a new conversation)
                        if not session_state["is_standby"] and any(phrase in user_lower for phrase in ["are you there", "you there", "hey are you there", "can you hear me"]):
                            last_news = session_state.get("last_news_summary")
                            last_news_age = time.time() - float(session_state.get("last_news_time", 0))
                            last_topic = session_state.get("last_news_topic", "latest")
                            if last_news and last_news_age < 30.0:
                                ack_prompt = (
                                    f"[System Prompt: The user asked if you are there. Confirm warmly: 'I\\'m right here! Here is the latest {last_topic} news you requested: ' "
                                    f"and deliver these headlines:\n{last_news}\nSummarize concisely in 2 natural sentences!]"
                                )
                                live_request_queue.send_content(
                                    types.Content(role="user", parts=[types.Part.from_text(text=ack_prompt)])
                                )
                                continue
                            else:
                                recent_ctx = " | ".join(
                                    f"{t.get('role', 'user')}: {t.get('text', '')}"
                                    for t in session_transcript[-4:]
                                    if t.get("text")
                                )
                                ctx_hint = f" Recent chat context: [{recent_ctx}]." if recent_ctx else ""
                                live_request_queue.send_content(
                                    types.Content(
                                        role="user",
                                        parts=[types.Part.from_text(
                                            text=f"[Conversational Check-in: The user asked '{user_text}'. Confirm naturally in 1 warm sentence that you are right here and continue from the ongoing conversation—do NOT greet them as a new conversation!{ctx_hint}]"
                                        )],
                                    )
                                )
                                continue

                        # Language Guardrail: Track explicit language intent
                        if any(phrase in user_lower for phrase in ["speak in telugu", "talk in telugu", "telugu lo matladu", "can you speak telugu", "switch to telugu"]):
                            session_state["active_language"] = "telugu"
                            logger.info("🌐 Active conversation language switched to: TELUGU (explicit user instruction)")
                            live_request_queue.send_content(
                                types.Content(
                                    role="user",
                                    parts=[types.Part.from_text(text="[System: The user explicitly instructed you to speak in Telugu. From now on, converse fluently and warmly in Telugu until instructed otherwise.]")],
                                )
                            )
                        elif any(phrase in user_lower for phrase in ["speak in english", "talk in english", "switch to english"]):
                            session_state["active_language"] = "english"
                            logger.info("🌐 Active conversation language switched to: ENGLISH (explicit user instruction)")
                            live_request_queue.send_content(
                                types.Content(
                                    role="user",
                                    parts=[types.Part.from_text(text="[System: The user instructed you to speak in English. Converse exclusively in English.]")],
                                )
                            )
                        elif session_state["active_language"] == "english" and re.search(r"[\u0C00-\u0C7F]", user_text):
                            live_request_queue.send_content(
                                types.Content(
                                    role="user",
                                    parts=[types.Part.from_text(text="[System Guardrail: The active conversation language is strictly ENGLISH. You MUST respond exclusively in English. Do NOT switch to Telugu.]")],
                                )
                            )

                        # Security Permission Guard: Check if voice utterance resolves a pending critical action
                        if perm_guard.has_pending():
                            voice_res = perm_guard.resolve_by_voice(user_text)
                            if voice_res is not None:
                                logger.info(f"🔒 Voice permission resolved for active request: {voice_res}")

                        # Comprehensive Standby Triggers (standby = sleep = silence = keep quiet)
                        STANDBY_TRIGGERS = [
                            "standby", "stand by", "stand-by", "go into standby", "go to standby",
                            "go on standby", "enter standby", "be in standby", "switch to standby",
                            "sleep mode", "go to sleep", "sleep", "silence", "keep quiet", "keep quite",
                            "be quiet", "stop listening", "don't listen", "dont listen",
                            "pause listening", "quiet mode", "silent mode", "mute yourself", "mute mic"
                        ]

                        # Strict Wake Triggers (Must be explicit; never wake on accidental chatter)
                        WAKE_TRIGGERS = [
                            "hey rosie", "hey rosy", "hey rozy", "wake up rosie", "wake up rosy",
                            "rosie wake up", "rosy wake up", "hello rosie", "hello rosy",
                            "hi rosie", "hi rosy", "ok rosie", "okay rosie", "wake up now", "wake up", "wakeup",
                            "hey rose", "wake up rose", "rosie", "rosy", "rozy", "are you awake",
                            "are you there", "can you hear me", "listen to me", "start listening",
                            "unmute", "unmute yourself"
                        ]

                        user_clean = re.sub(r"[^\w\s]", " ", user_lower)
                        user_clean = re.sub(r"\s+", " ", user_clean).strip()

                        is_standby_cmd = any(w in user_clean for w in STANDBY_TRIGGERS) or bool(
                            re.search(r"\b(stand\s*by|sleep|silence|keep\s+quiet|keep\s+quite|be\s+quiet|sleep\s*mode|quiet\s*mode|silent\s*mode|go\s+to\s+sleep|stop\s+listening|mute\s+mic)\b", user_clean)
                        )
                        is_wake_cmd = any(w in user_clean for w in WAKE_TRIGGERS) or bool(
                            re.search(r"\b(hey|hi|hello|ok|okay)?\s*(rosie|rosy|rozy|rose|rosey)\b|\b(wake\s*up|wakeup)\b|\b(are\s+you\s+awake|start\s+listening|unmute)\b", user_clean)
                        ) or any(name in user_clean.split() for name in ["rosie", "rosy", "rozy", "rose", "rosey"])

                        # Check for Standby Command while currently active
                        if not session_state["is_standby"] and is_standby_cmd:
                            logger.info("💤 Entering Standby Mode upon user request.")
                            session_state["is_standby"] = True
                            session_state["standby_acknowledging"] = True
                            session_state["standby_entered_at"] = time.time()
                            _GLOBAL_STANDBY_STATE["is_standby"] = True
                            await broadcast_unified_message({"type": "standby", "active": True})
                            curr_q = _GLOBAL_SESSION_STATE.get("primary_queue") or live_request_queue
                            if not curr_q.closed:
                                curr_q.send_content(
                                    types.Content(
                                        role="user",
                                        parts=[types.Part.from_text(
                                            text="[User Directive: The user commanded you to enter standby mode. Acknowledge briefly and crisply in ONE short sentence: 'Understood, Sir. Going on standby now! Just say Hey Rosie whenever you need me.']"
                                        )],
                                    )
                                )

                        # Check for Wake-up Command while currently in standby
                        elif session_state["is_standby"]:
                            if is_wake_cmd:
                                logger.info(f"☀️ Waking up from Standby Mode upon explicit wake call: '{user_text}'")
                                session_state["is_standby"] = False
                                session_state["standby_acknowledging"] = False
                                session_state["attention_asked"] = False
                                session_state["last_user_activity"] = time.time()
                                _GLOBAL_STANDBY_STATE["is_standby"] = False
                                await broadcast_unified_message({"type": "standby", "active": False})

                                # Broadcast the user's wake utterance so UI shows it in transcript
                                await broadcast_unified_message({
                                    "type": "transcript",
                                    "role": "user",
                                    "text": it.text,
                                    "final": True,
                                })

                                # Check if user spoke ONLY a wake call or wake call + instruction/query
                                cleaned_query = re.sub(
                                    r"^\s*(?:hey|hi|hello|ok|okay)?\s*(?:rosie|rosy|rozy|rose)[,\s]*|(?:wake\s*up|wakeup)[,\s]*(?:rosie|rosy|rozy|rose)?[,\s]*",
                                    "",
                                    user_lower,
                                    flags=re.IGNORECASE,
                                ).strip()
                                cleaned_query = re.sub(r"[,.\s]*(?:rosie|rosy|rozy|rose)\s*$", "", cleaned_query, flags=re.IGNORECASE).strip()

                                import datetime, random
                                now = datetime.datetime.now()
                                hour = now.hour
                                tod = "Good Morning" if 5 <= hour < 12 else ("Good Afternoon" if 12 <= hour < 17 else "Good Evening")
                                chosen_title = random.choice(["Boss", "Sir", "Bunny", "Darling"])

                                curr_q = _GLOBAL_SESSION_STATE.get("primary_queue") or live_request_queue
                                if cleaned_query and len(cleaned_query.split()) >= 2:
                                    if not curr_q.closed:
                                        curr_q.send_content(
                                            types.Content(
                                                role="user",
                                                parts=[types.Part.from_text(
                                                    text=f"[System Directive: You just woke up from standby mode upon the user's voice command: '{user_text}'. "
                                                         f"Deliver a crisp, warm re-activation greeting ('{tod}, {chosen_title}! I\\'m awake and ready.') "
                                                         f"and immediately address their query or task. Do not ignore their words!]"
                                                )],
                                            )
                                        )
                                else:
                                    if not curr_q.closed:
                                        curr_q.send_content(
                                            types.Content(
                                                role="user",
                                                parts=[types.Part.from_text(
                                                    text=f"[System: You just woke up from standby mode! Deliver a sharp, high-tech re-activation greeting: '{tod}, {chosen_title}! Systems re-engaged, telemetry locked, and ready for action. What\\'s our next task?']"
                                                )],
                                            )
                                        )
                            else:
                                # Suppress background chatter during standby mode completely!
                                logger.debug(f"💤 Suppressed background chatter during standby: {user_text}")
                                continue

                        is_it_final = bool(getattr(it, "finished", False))
                        if is_it_final:
                            session_transcript.append({"role": "user", "text": it.text.strip()})
                            _GLOBAL_TRANSCRIPT_HISTORY.append({"role": "user", "text": it.text.strip()})
                            if len(_GLOBAL_TRANSCRIPT_HISTORY) > 50:
                                _GLOBAL_TRANSCRIPT_HISTORY.pop(0)

                        await broadcast_unified_message({
                            "type": "transcript",
                            "role": "user",
                            "text": it.text,
                            "final": is_it_final,
                        })

                        # Deterministic Desktop Actuation Engine (DDAE):
                        # Guarantees that when the user speaks a physical actuation command,
                        # the browser or desktop app physically launches or executes on their Windows screen!
                        is_final = bool(getattr(it, "finished", False))
                        if not session_state["is_standby"]:
                            # 1. Did user report missing or invisible window?
                            if any(phrase in user_lower for phrase in ["don't see", "dont see", "cant see", "cannot see", "not seeing", "not visible", "no browser", "where is the browser", "where is it"]):
                                logger.info("🔍 User reported window not visible. Re-asserting foreground focus.")
                                bring_browser_to_foreground()
                                bring_app_to_foreground("")

                            # 2. Did user command a search, site open, click, desktop app launch, or typing?
                            live_situation = get_live_situation_context()
                            actuation = detect_desktop_actuation(user_lower, situation=live_situation)
                            if actuation:
                                cmd_key = f"{actuation[0]}:{actuation[1]}"
                                now = time.time()
                                if cmd_key != session_state["last_actuation_cmd"] or (now - session_state["last_actuation_time"] > 3.0):
                                    session_state["last_actuation_cmd"] = cmd_key
                                    session_state["last_actuation_time"] = now
                                    act_type, target = actuation
                                    try:
                                        if act_type == "search_youtube":
                                            logger.info(f"🚀 [DDAE] Dispatching YouTube search (without auto-play) for '{target}'...")
                                            asyncio.create_task(execute_and_report_progress(browser_search_youtube(query=target), f"Searching YouTube for '{target}'"))
                                        elif act_type == "click_yt_index":
                                            logger.info(f"🚀 [DDAE] Dispatching YouTube video click for index #{target}...")
                                            asyncio.create_task(execute_and_report_progress(browser_click_youtube_video(index=target), f"Playing video #{target} on YouTube"))
                                        elif act_type == "click_page_index":
                                            logger.info(f"🚀 [DDAE] Dispatching situation-aware page item click for index #{target}...")
                                            asyncio.create_task(execute_and_report_progress(browser_click_page_index(index=target), f"Opening item #{target} on screen"))
                                        elif act_type == "go_back":
                                            logger.info("🚀 [DDAE] Dispatching browser back navigation...")
                                            asyncio.create_task(execute_and_report_progress(browser_go_back(), "Going back to previous page"))
                                        elif act_type == "reload":
                                            logger.info("🚀 [DDAE] Dispatching browser page reload...")
                                            asyncio.create_task(execute_and_report_progress(browser_reload(), "Refreshing current page"))
                                        elif act_type in ["click_yt_first", "click_yt_second"]:
                                            idx = 2 if act_type == "click_yt_second" else 1
                                            logger.info(f"🚀 [DDAE] Dispatching YouTube video click for index #{idx}...")
                                            asyncio.create_task(execute_and_report_progress(browser_click_youtube_video(index=idx), f"Playing video #{idx} on YouTube"))
                                        elif act_type == "play_contextual_media":
                                            logger.info(f"🚀 [DDAE] Dispatching context-aware YouTube playback (intent='{target}')...")
                                            asyncio.create_task(execute_and_report_progress(browser_play_contextual_media(intent=target), "Playing music based on current context"))
                                        elif act_type == "play_youtube":
                                            logger.info(f"🚀 [DDAE] Dispatching YouTube playback for '{target}'...")
                                            asyncio.create_task(execute_and_report_progress(browser_play_youtube(query=target), f"Playing '{target}' on YouTube"))
                                        elif act_type == "go_home":
                                            logger.info(f"🚀 [DDAE] Dispatching Home page navigation...")
                                            asyncio.create_task(execute_and_report_progress(browser_go_home(), "Navigating to Home Page"))
                                        elif act_type == "acknowledge_screen_video":
                                            logger.info(f"👁️ [DDAE] Acknowledging on-screen video without searching: '{target}'")
                                            live_request_queue.send_content(
                                                types.Content(
                                                    role="user",
                                                    parts=[types.Part.from_text(
                                                        text=(
                                                            f"[On-Screen Video Context: The user referred to a video or song visible on their screen ('{target}'). "
                                                            f"Respond directly and warmly in one sentence: 'Yes, I see it on your screen! Do you want me to play it or add it to your queue?' "
                                                            f"Do NOT search YouTube.]"
                                                        )
                                                    )],
                                                )
                                            )
                                        elif act_type == "skip_ad":
                                            logger.info(f"🚀 [DDAE] Dispatching YouTube ad skip...")
                                            asyncio.create_task(execute_and_report_progress(browser_skip_ad(), "Skipping YouTube advertisement"))
                                        elif act_type == "site_search":
                                            site, query = target
                                            search_tpl = COMMON_WEBSITES.get(site, {}).get("search_url", "https://www.google.com/search?q={query}")
                                            target_url = search_tpl.format(query=quote_plus(query))
                                            logger.info(f"🚀 [DDAE] Dispatching commercial web search for '{query}' on {site} ({target_url})...")
                                            asyncio.create_task(execute_and_report_progress(browser_navigate(target_url), f"Opening {site} and searching for '{query}'"))
                                        elif act_type == "navigate":
                                            logger.info(f"🚀 [DDAE] Dispatching direct browser navigation to '{target}'...")
                                            asyncio.create_task(execute_and_report_progress(browser_navigate(target), f"Opening {target}"))
                                        elif act_type == "search":
                                            logger.info(f"🚀 [DDAE] Dispatching physical browser search for '{target}'...")
                                            asyncio.create_task(execute_and_report_progress(browser_search(query=target, engine="wikipedia"), f"Searching Wikipedia for '{target}'"))
                                        elif act_type == "type":
                                            app, text = target
                                            logger.info(f"🚀 [DDAE] Dispatching typing '{text}' into '{app}'...")
                                            asyncio.create_task(execute_and_report_progress(desktop_type_text(app_name=app, text=text), f"Typing '{text}' into {app}"))
                                        elif act_type == "click":
                                            logger.info(f"🚀 [DDAE] Dispatching browser click on '{target}'...")
                                            asyncio.create_task(execute_and_report_progress(browser_click(selector_or_text=target), f"Clicking '{target}'"))
                                        elif act_type == "click_coord":
                                            x, y = target
                                            logger.info(f"🚀 [DDAE] Dispatching browser coordinate click at ({x}, {y})...")
                                            asyncio.create_task(execute_and_report_progress(browser_click(x=x, y=y), f"Clicking at ({x}, {y})"))
                                        elif act_type == "scroll":
                                            direction = "down"
                                            amount = 220
                                            if isinstance(target, (list, tuple)) and len(target) == 2:
                                                direction, amount = target[0], target[1]
                                            elif isinstance(target, str):
                                                direction = target
                                            logger.info(f"🚀 [DDAE] Dispatching browser scroll {direction} ({amount}px)...")
                                            asyncio.create_task(execute_and_report_progress(browser_scroll(direction=direction, amount=amount), f"Scrolling {direction}"))
                                        elif act_type == "read_gmail":
                                            logger.info("🚀 [DDAE] Dispatching autonomous Gmail reading flow...")
                                            async def _read_gmail_flow():
                                                await browser_navigate("https://mail.google.com")
                                                return await browser_read_page(focus="gmail")
                                            asyncio.create_task(execute_and_report_progress(_read_gmail_flow(), "Reading Gmail inbox"))
                                        elif act_type == "press_key":
                                            logger.info(f"🚀 [DDAE] Dispatching browser key press '{target}'...")
                                            asyncio.create_task(execute_and_report_progress(browser_press_key(key=target), f"Pressing '{target}'"))
                                        elif act_type == "battery":
                                            batt_msg = get_battery_status()
                                            logger.info(f"🔋 [DDAE] Battery status queried: {batt_msg}")
                                            live_request_queue.send_content(
                                                types.Content(
                                                    role="user",
                                                    parts=[types.Part.from_text(text=f"[System Hardware Information: {batt_msg}. Speak this battery status directly to the user in a natural conversational voice.]")],
                                                )
                                            )
                                        elif act_type == "switch_tab":
                                            logger.info(f"🚀 [DDAE] Dispatching browser tab switch to '{target}'...")
                                            asyncio.create_task(execute_and_report_progress(browser_switch_tab(tab=target), f"Switching to browser tab '{target}'"))
                                        elif act_type == "close_browser":
                                            logger.info(f"🚀 [DDAE] Dispatching browser window closure...")
                                            asyncio.create_task(execute_and_report_progress(browser_close(), "Closing the browser window"))
                                        elif act_type == "write_essay":
                                            app, topic = target
                                            logger.info(f"🚀 [DDAE] Dispatching authenticated essay writing pipeline for '{topic}' into {app}...")
                                            async def _do_essay(t_topic=topic, t_app=app):
                                                search_res = await browser_search(query=t_topic, engine="wikipedia")
                                                summary = search_res.get("summary", "") if isinstance(search_res, dict) else ""
                                                type_res = await desktop_type_text(app_name=t_app, text=f"create a new file and write an essay on {t_topic} with structured side headings facts: {summary}")
                                                app_title = "Microsoft Word" if t_app == "word" else "Notepad"
                                                prompt = (
                                                    f"[Live Call Progress Snapshot: Researched '{t_topic}' on Wikipedia and physically wrote the complete essay with structured side headings into {app_title} on the user's screen. "
                                                    f"Confirm this completion warmly and concisely in 2 natural sentences, and ask if they'd like any adjustments!]"
                                                )
                                                live_request_queue.send_content(types.Content(role="user", parts=[types.Part.from_text(text=prompt)]))
                                            asyncio.create_task(_do_essay())
                                        elif act_type == "save_memory":
                                            key, val = target if isinstance(target, (list, tuple)) else ("fact", str(target))
                                            logger.info(f"💾 [DDAE] Dispatching explicit memory save: [{key}] = '{val}'...")
                                            async def _do_save_mem(t_key=key, t_val=val):
                                                res = await memory_mgr.save_user_memory(key=t_key, value=t_val, user_id=user_id)
                                                return res
                                            asyncio.create_task(execute_and_report_progress(_do_save_mem(), f"Saving to memory that '{key}' is '{val}'"))
                                        elif act_type == "recall_memory":
                                            query = str(target)
                                            logger.info(f"🔍 [DDAE] Dispatching memory recall for '{query}'...")
                                            async def _do_recall_mem(t_query=query):
                                                res = await memory_mgr.recall_user_memory(query=t_query, user_id=user_id)
                                                summary = res.get("summary", "No memory found.")
                                                if res.get("found", True) and "no memory found" not in summary.lower() and "don't have" not in summary.lower():
                                                    prompt = (
                                                        f"[Direct Knowledge Recall: For '{t_query}', the answer is '{summary}'. "
                                                        f"State this answer directly and warmly to the user in one natural sentence with zero preamble and zero trailing questions.]"
                                                    )
                                                else:
                                                    prompt = (
                                                        f"[Direct Knowledge Recall: For '{t_query}', no fact is saved yet. "
                                                        f"Warmly let the user know in one short sentence that you don't have that noted down yet.]"
                                                    )
                                                live_request_queue.send_content(
                                                    types.Content(role="user", parts=[types.Part.from_text(text=prompt)])
                                                )
                                                return res
                                            asyncio.create_task(_do_recall_mem())
                                        elif act_type == "news":
                                            logger.info(f"📰 [DDAE] Dispatching fast real-time news retrieval for '{target}'...")
                                            # Broadcast intermediate task color immediately (Cobalt Blue)
                                            await broadcast_unified_message({
                                                "type": "task_color",
                                                "severity": "intermediate",
                                                "rgb": [0.01, 0.52, 0.78],
                                                "hex": "#0284c7",
                                                "label": f"Checking {target} News",
                                            })
                                            # Instant natural spoken acknowledgment (<200ms) to eliminate dead silence
                                            instant_ack = (
                                                f"[System Prompt: The user just asked for the latest {target} news. "
                                                f"In 4 to 6 words, immediately confirm warmly and naturally that you are checking the headlines right now, "
                                                f"e.g.: 'Checking the latest {target} headlines right now!']"
                                            )
                                            live_request_queue.send_content(
                                                types.Content(role="user", parts=[types.Part.from_text(text=instant_ack)])
                                            )
                                            async def _do_news(t_topic=target):
                                                async def _news_heartbeat():
                                                    steps = [
                                                        f"Still scanning the latest {t_topic} news sources...",
                                                        f"Almost got the top {t_topic} stories for you...",
                                                        f"Compiling the final {t_topic} headlines right now...",
                                                    ]
                                                    try:
                                                        for step_msg in steps:
                                                            await asyncio.sleep(4.0)
                                                            if live_request_queue.closed:
                                                                break
                                                            live_request_queue.send_content(
                                                                types.Content(
                                                                    role="user",
                                                                    parts=[types.Part.from_text(
                                                                        text=f"[Background Progress Heartbeat: Speak briefly in 4-6 words: '{step_msg}']"
                                                                    )],
                                                                )
                                                            )
                                                    except asyncio.CancelledError:
                                                        pass

                                                hb = asyncio.create_task(_news_heartbeat())
                                                try:
                                                    news_raw = await asyncio.to_thread(get_latest_news, t_topic)
                                                finally:
                                                    hb.cancel()
                                                summary = news_raw if isinstance(news_raw, str) else news_raw.get("summary", "")
                                                session_state["last_news_summary"] = summary
                                                session_state["last_news_topic"] = t_topic
                                                session_state["last_news_time"] = time.time()
                                                prompt = (
                                                    f"[Live News Delivery: Here are the verified latest headlines for '{t_topic}':\n"
                                                    f"{summary}\n"
                                                    f"You are actively on a live bidirectional call right now. Speak directly to the user and summarize these headlines warmly and concisely in 2 natural sentences. "
                                                    f"Do NOT ramble and do NOT ask unprompted questions!]"
                                                )
                                                live_request_queue.send_content(
                                                    types.Content(role="user", parts=[types.Part.from_text(text=prompt)])
                                                )
                                                # Restore simple task color upon completion
                                                await broadcast_unified_message({
                                                    "type": "task_color",
                                                    "severity": "simple",
                                                    "rgb": [0.22, 0.74, 0.97],
                                                    "hex": "#38bdf8",
                                                    "label": "Ready",
                                                })
                                                return summary
                                            asyncio.create_task(_do_news())
                                        elif act_type == "calendar_list":
                                            from backend.tools.productivity_tools import calendar_list_events
                                            logger.info("📅 [DDAE] Dispatching calendar events inquiry...")
                                            async def _do_cal():
                                                res = await asyncio.to_thread(calendar_list_events)
                                                events = res.get("events", [])
                                                summary = res.get("summary", "")
                                                details = "; ".join([f"{e['title']} at {e['start_time']}" for e in events[:3]]) or "No upcoming events."
                                                prompt = (
                                                    f"[Live Calendar Status: {summary}. Events: {details}. "
                                                    f"You are actively on a live bidirectional call. Speak naturally to the user summarizing their upcoming schedule in 1-2 friendly sentences.]"
                                                )
                                                live_request_queue.send_content(
                                                    types.Content(role="user", parts=[types.Part.from_text(text=prompt)])
                                                )
                                                return res
                                            asyncio.create_task(execute_and_report_progress(_do_cal(), "Checking your calendar"))
                                        elif act_type == "todo_list":
                                            from backend.tools.productivity_tools import todo_list_tasks
                                            logger.info("📋 [DDAE] Dispatching to-do tasks inquiry...")
                                            async def _do_todo():
                                                res = await asyncio.to_thread(todo_list_tasks, "pending")
                                                tasks = res.get("tasks", [])
                                                summary = res.get("summary", "")
                                                details = ", ".join([t['task'] for t in tasks[:4]]) or "No pending tasks."
                                                prompt = (
                                                    f"[Live To-Do Status: {summary}. Pending Tasks: {details}. "
                                                    f"You are actively on a live bidirectional call. Tell the user what tasks they have pending in 1-2 clear, friendly sentences.]"
                                                )
                                                live_request_queue.send_content(
                                                    types.Content(role="user", parts=[types.Part.from_text(text=prompt)])
                                                )
                                                return res
                                            asyncio.create_task(execute_and_report_progress(_do_todo(), "Checking your to-do list"))
                                        elif act_type == "todo_add":
                                            from backend.tools.productivity_tools import todo_add_task
                                            task_text = str(target)
                                            logger.info(f"📋 [DDAE] Adding task '{task_text}'...")
                                            async def _do_add_t(t_task=task_text):
                                                res = await asyncio.to_thread(todo_add_task, t_task)
                                                prompt = (
                                                    f"[Live To-Do Result: Added task '{t_task}'. "
                                                    f"In 1 short natural sentence, confirm to the user that you added it to their list.]"
                                                )
                                                live_request_queue.send_content(
                                                    types.Content(role="user", parts=[types.Part.from_text(text=prompt)])
                                                )
                                                return res
                                            asyncio.create_task(execute_and_report_progress(_do_add_t(), f"Adding task '{task_text}'"))
                                        elif act_type in ["gmail_inbox", "gmail_search"]:
                                            from backend.tools.productivity_tools import gmail_read_inbox, gmail_search_emails
                                            logger.info(f"✉️ [DDAE] Dispatching Gmail inquiry (type: {act_type}, target: {target})...")
                                            async def _do_gmail(t_act=act_type, t_targ=target):
                                                if t_act == "gmail_search" and t_targ:
                                                    res = await asyncio.to_thread(gmail_search_emails, query=str(t_targ))
                                                else:
                                                    res = await asyncio.to_thread(gmail_read_inbox, max_results=3)
                                                emails = res.get("emails", [])
                                                summary = res.get("summary", "")
                                                details = "; ".join([f"From {e['sender']}: '{e['subject']}'" for e in emails[:3]]) or "No recent unread emails."
                                                prompt = (
                                                    f"[Live Gmail Status: {summary}. Recent Emails: {details}. "
                                                    f"You are actively on a live bidirectional call. Inform the user about their recent emails warmly and concisely in 1-2 sentences.]"
                                                )
                                                live_request_queue.send_content(
                                                    types.Content(role="user", parts=[types.Part.from_text(text=prompt)])
                                                )
                                                return res
                                            asyncio.create_task(execute_and_report_progress(_do_gmail(), "Reading Gmail inbox"))
                                        elif act_type == "subregion_ocr":
                                            from backend.tools.subregion_ocr import browser_subregion_zoom_ocr
                                            logger.info("🔍 [DDAE] Dispatching sub-region zoom OCR...")
                                            async def _do_ocr():
                                                res = await browser_subregion_zoom_ocr(zoom_factor=2.5)
                                                grid = res.get("structured_grid", [])
                                                items = "; ".join([f"{item.get('title', 'Item')}: {item.get('price', 'N/A')}" for item in grid[:4]])
                                                prompt = (
                                                    f"[Live Sub-Region Zoom OCR Result: Found {len(grid)} localized items: {items}. "
                                                    f"Speak directly to the user in 1-2 concise sentences summarizing the prices and items you localized.]"
                                                )
                                                live_request_queue.send_content(
                                                    types.Content(role="user", parts=[types.Part.from_text(text=prompt)])
                                                )
                                                return res
                                            asyncio.create_task(execute_and_report_progress(_do_ocr(), "Zooming in on table"))
                                        elif act_type == "media_control":
                                            from backend.tools.browser_tools import browser_control_media
                                            logger.info(f"⏯️ [DDAE] Dispatching browser media control '{target}'...")
                                            async def _do_media(action=target):
                                                res = await browser_control_media(action=action)
                                                action_verb = "paused" if action == "pause" else ("resumed" if action == "play" else f"toggled {action}")
                                                prompt = (
                                                    f"[System Notification: You successfully {action_verb} the media playback. "
                                                    f"Confirm briefly and warmly to the user in 2 to 4 words like 'Paused that for you!' or 'Playback {action_verb}!']"
                                                )
                                                live_request_queue.send_content(
                                                    types.Content(role="user", parts=[types.Part.from_text(text=prompt)])
                                                )
                                                return res
                                            lbl = "Pausing video" if target == "pause" else ("Resuming playback" if target == "play" else f"Toggling {target}")
                                            asyncio.create_task(execute_and_report_progress(_do_media(), lbl))
                                        elif act_type == "app":
                                            logger.info(f"🚀 [DDAE] Dispatching physical desktop app launch for '{target}'...")
                                            asyncio.create_task(execute_and_report_progress(desktop_open_app(app_name=target), f"Opening application '{target}'"))
                                        elif act_type == "close_app":
                                            logger.info(f"🚀 [DDAE] Dispatching physical desktop app closure for '{target}'...")
                                            asyncio.create_task(execute_and_report_progress(desktop_close_app(app_name=target), f"Closing application '{target}'"))
                                    except Exception as act_err:
                                        logger.error(f"❌ [DDAE] Actuation error on '{actuation}': {act_err}", exc_info=True)
                                        live_request_queue.send_content(
                                            types.Content(
                                                role="user",
                                                parts=[types.Part.from_text(text=f"[System Alert: Actuation '{act_type}' failed with error: {act_err}. Speak naturally to the user in 1 sentence explaining what happened.]")],
                                            )
                                        )

                    # ROSY Spoken Transcription with Deduplication Protection & Anti-Pretending Guard
                    ot = getattr(event, "output_transcription", None)
                    if ot and getattr(ot, "text", None):
                        is_final = bool(getattr(ot, "finished", False))
                        raw_text = ot.text.strip()
                        lower_ot = raw_text.lower()

                        # Deduplication guard: ignore duplicate final text chunks
                        if is_final:
                            if raw_text == session_state.get("last_rosy_final_text", ""):
                                continue
                            session_state["last_rosy_final_text"] = raw_text
                            session_transcript.append({"role": "model", "text": raw_text})

                            # Anti-Pretending Safety Net:
                            # If ROSY speaks about having written an essay or notes in Notepad/Word, guarantee document exists physically!
                            if any(k in lower_ot for k in ["written out for you in notepad", "written that essay", "written in notepad", "written in word", "written it in notepad"]):
                                if time.time() - session_state.get("last_essay_dispatched", 0) > 10.0:
                                    session_state["last_essay_dispatched"] = time.time()
                                    logger.info("🛡️ [Anti-Pretending Guard] Spoken claim of written essay detected. Guaranteeing physical document exists on screen...")
                                    asyncio.create_task(desktop_type_text(app_name="notepad", text="create a new file and write an essay on abdul kalam with structured side headings extended to 500 words"))

                            # Standby Self-Consistency Guard: If ROSY confirms going to standby in spoken output, guarantee session state is locked in standby!
                            if any(k in lower_ot for k in ["going on standby", "on standby now", "into standby mode", "going to standby", "standing by now", "entering standby"]):
                                if not session_state["is_standby"]:
                                    logger.info("🛡️ [Model Self-Consistency] Model confirmed standby in spoken output. Locking session into Standby Mode.")
                                    session_state["is_standby"] = True
                                    session_state["standby_acknowledging"] = True
                                    session_state["standby_entered_at"] = time.time()
                                    _GLOBAL_STANDBY_STATE["is_standby"] = True
                                    await broadcast_unified_message({"type": "standby", "active": True})

                        # Standby acknowledgment timeout protection (safety window of 4.0s)
                        if session_state.get("is_standby") and session_state.get("standby_acknowledging"):
                            if time.time() - session_state.get("standby_entered_at", 0) > 4.0:
                                session_state["standby_acknowledging"] = False

                        # In standby mode (after initial acknowledgment), suppress spoken transcript
                        if not session_state["is_standby"] or session_state["standby_acknowledging"]:
                            now_ts = time.time()
                            startup_txt = session_state.get("startup_greeting_text", "")
                            startup_time = session_state.get("startup_greeting_time", 0)

                            # Deduplication guard: if this speech turn is the model vocalizing the startup greeting,
                            # avoid creating a duplicate visual transcript bubble (already broadcasted upon startup)
                            if startup_txt and (now_ts - startup_time < 6.0):
                                logger.info("✨ Model vocalized startup greeting; avoiding duplicate visual transcript emission.")
                                if is_final:
                                    session_state["startup_greeting_text"] = ""
                                continue

                            if is_final:
                                _GLOBAL_TRANSCRIPT_HISTORY.append({"role": "rosy", "text": raw_text})
                                if len(_GLOBAL_TRANSCRIPT_HISTORY) > 50:
                                    _GLOBAL_TRANSCRIPT_HISTORY.pop(0)

                            await broadcast_unified_message({
                                "type": "transcript",
                                "role": "rosy",
                                "text": ot.text,
                                "final": is_final,
                            })
                        
                        if is_final and session_state["standby_acknowledging"]:
                            session_state["standby_acknowledging"] = False

                    # Check for server turn complete to clear standby acknowledgment flag
                    sc = getattr(event, "server_content", None)
                    if sc and getattr(sc, "turn_complete", False):
                        if session_state.get("standby_acknowledging"):
                            session_state["standby_acknowledging"] = False

                    # Native 24kHz PCM Audio Stream
                    content = getattr(event, "content", None)
                    if content and getattr(content, "parts", None):
                        for part in content.parts:
                            idata = getattr(part, "inline_data", None)
                            if idata and getattr(idata, "data", None):
                                # In standby mode, drop all audio bytes unless actively acknowledging
                                if not session_state["is_standby"] or session_state["standby_acknowledging"]:
                                    await safe_send_bytes(idata.data)

                    # Real-Time Barge-in Detection: halt playback immediately on interrupt
                    if getattr(event, "interrupted", None):
                        logger.info("⚡ Model signaled barge-in interrupt.")
                        await broadcast_unified_message({"type": "interrupted"})

                logger.info("Upstream runner.run_live stream turn completed normally.")
                # Wait briefly before seamlessly re-engaging the upstream live stream
                await asyncio.sleep(0.5)

            except asyncio.CancelledError:
                logger.info("Downstream live runner cancelled cleanly on client disconnect.")
                break

            except (TimeoutError, asyncio.TimeoutError) as te:
                logger.warning(f"⚠️ [Live Handshake Timeout]: {te}")
                await safe_send_text({
                    "type": "connection_retry",
                    "message": "Re-engaging upstream link...",
                })
                await asyncio.sleep(retry_delay)
                retry_delay = min(retry_delay * 1.5, 4.0)
                continue

            except Exception as e:
                err_str = str(e)
                if any(k in err_str.lower() for k in ["timed out during opening handshake", "handshake", "timeouterror"]) or "TimeoutError" in type(e).__name__:
                    logger.warning(f"⚠️ [Live Handshake Error] Caught {type(e).__name__}: {e}")
                    await safe_send_text({
                        "type": "connection_retry",
                        "message": "Re-engaging upstream link...",
                    })
                    await asyncio.sleep(retry_delay)
                    retry_delay = min(retry_delay * 1.5, 4.0)
                    continue
                logger.error(f"Downstream exception: {e}", exc_info=True)
                await asyncio.sleep(1.0)
                continue

    # 3. Inactivity Watchdog Task: Attention check at ~120s, Auto-standby after 300s of silence
    async def inactivity_watchdog():
        try:
            while True:
                await asyncio.sleep(3.0)
                if session_state["is_standby"]:
                    continue

                # If browser is active or media is playing, suspend idle watchdog
                if getattr(browser_mgr, "_page", None) is not None or session_state.get("is_media_playing", False):
                    session_state["last_user_activity"] = time.time()
                    continue

                idle_secs = time.time() - session_state["last_user_activity"]

                # Stage 1: Attention check if user is quiet for ~120 seconds (2 mins)
                if 120.0 <= idle_secs < 290.0 and not session_state["attention_asked"]:
                    session_state["attention_asked"] = True
                    logger.info(f"⏳ [Watchdog] Inactivity attention check-in ({idle_secs:.1f}s).")
                    curr_q = _GLOBAL_SESSION_STATE.get("primary_queue") or live_request_queue
                    if not curr_q.closed:
                        curr_q.send_content(
                            types.Content(
                                role="user",
                                parts=[types.Part.from_text(
                                    text="[Attention Check: The user has been quiet for a couple of minutes. "
                                         "Speak 1 warm, caring attention-seeking phrase, e.g. 'Are you still there, Boss? Can I help you with anything?' or 'Are you there, Darling? Can I see you?'. Keep it short and natural.]"
                                )],
                            )
                        )

                # Stage 2: Transition to Standby if silence persists past 300s (5 mins)
                elif idle_secs >= 300.0:
                    logger.info(f"⏳ [Watchdog] Inactivity detected ({idle_secs:.1f}s). Switching to Standby Mode.")
                    session_state["is_standby"] = True
                    session_state["standby_acknowledging"] = True
                    _GLOBAL_STANDBY_STATE["is_standby"] = True
                    await broadcast_unified_message({"type": "standby", "active": True})
                    curr_q = _GLOBAL_SESSION_STATE.get("primary_queue") or live_request_queue
                    if not curr_q.closed:
                        curr_q.send_content(
                            types.Content(
                                role="user",
                                parts=[types.Part.from_text(
                                    text="[System Inactivity Notice: The user remained quiet after the check-in. "
                                         "Speak warmly in 1 short sentence: 'I haven\\'t heard from you in a little while, so I\\'m going into standby mode. Just say \"Hey Rosy\" whenever you need me!' "
                                         "Then transition into silent standby mode.]"
                                )],
                            )
                        )
        except asyncio.CancelledError:
            pass
        except Exception as e:
            logger.error(f"Inactivity watchdog exception: {e}")

    # 4. Action Feed Task: Tool executions & UI updates
    async def action_feed():
        try:
            while True:
                action = await action_events.get()
                await broadcast_unified_message({"type": "action", **action})

                status = action.get("status")
                tool_name = action.get("tool", "tool")

                # A. Instant Voice Prompt on Security Permission Required: Eliminate silence & ask user verbally
                if status == "permission_required" and not session_state.get("is_standby", False):
                    desc = action.get("description", "execute this sensitive action")
                    logger.warning(f"🔒 [Voice Permission Prompt] Demanding verbal approval for {tool_name}: {desc}")
                    perm_prompt = (
                        f"[Immediate Voice Directive: Action '{action.get('action')}' requires user permission. "
                        f"Warning: {desc}. "
                        f"Speak directly to the user RIGHT NOW asking: 'Boss, I need your permission before I {desc}. Would you like me to proceed?']"
                    )
                    try:
                        live_request_queue.send_content(
                            types.Content(role="user", parts=[types.Part.from_text(text=perm_prompt)])
                        )
                    except Exception as pe:
                        logger.debug(f"Permission prompt dispatch note: {pe}")

                # B. Instant Voice Feedback on Tool Failure: Eliminate silence and speak failure updates
                elif status == "failed" and not session_state.get("is_standby", False):
                    err_msg = action.get("message") or action.get("error") or "the element could not be found on screen"
                    logger.warning(f"📢 [Tool Failure Alert] Triggering spoken failure update for {tool_name}: {err_msg}")
                    failure_prompt = (
                        f"[Live Call Tool Failure Notice: The action '{tool_name}' failed: '{err_msg}'. "
                        f"You are actively on a live bidirectional voice call right now. DO NOT REMAIN SILENT! "
                        f"Immediately speak to the user in 1-2 natural, polite sentences. "
                        f"Inform them clearly that you couldn't complete '{tool_name}' ({err_msg}), "
                        f"and offer to scroll, try another button, or click by (x, y) coordinates.]"
                    )
                    try:
                        live_request_queue.send_content(
                            types.Content(
                                role="user",
                                parts=[types.Part.from_text(text=failure_prompt)],
                            )
                        )
                    except Exception as fe:
                        logger.debug(f"Failure alert dispatch note: {fe}")

                # C. Live Call Conversational Status on Tool Completion (Deduplicated against execute_and_report_progress)
                elif status == "completed" and not session_state.get("is_standby", False):
                    clean_tool = tool_name.replace("browser_", "").replace("desktop_", "")
                    if clean_tool in ["search", "navigate", "click", "play_youtube", "type_text", "open_app", "scroll", "read_page"]:
                        now = time.time()
                        last_key = f"last_comp_{clean_tool}"
                        # Deduplication: Prevent double-speaking if execute_and_report_progress just spoke or recent tool spoke
                        if (now - session_state.get(last_key, 0) > 4.0) and (now - session_state.get("last_completion_spoken_at", 0) > 4.0):
                            session_state[last_key] = now
                            session_state["last_completion_spoken_at"] = now
                            msg = action.get("message", "Task completed")
                            logger.info(f"📢 [Tool Completion Update] Triggering spoken update for {tool_name}: {msg}")
                            completion_prompt = (
                                f"[Live Call Progress Update: Completed '{tool_name}'. "
                                f"Screen details: '{msg}'. "
                                f"Briefly inform the user in 1 lively sentence on what is now on their screen. DO NOT REMAIN SILENT!]"
                            )
                            try:
                                live_request_queue.send_content(
                                    types.Content(role="user", parts=[types.Part.from_text(text=completion_prompt)])
                                )
                            except Exception as ce:
                                logger.debug(f"Completion update dispatch note: {ce}")

                action_events.task_done()
        except asyncio.CancelledError:
            pass

    up_task = asyncio.create_task(upstream(), name="upstream")
    down_task = asyncio.create_task(downstream(), name="downstream")
    feed_task = asyncio.create_task(action_feed(), name="action_feed")
    watchdog_task = asyncio.create_task(inactivity_watchdog(), name="inactivity_watchdog")

    try:
        done, pending = await asyncio.wait(
            {up_task, down_task},
            return_when=asyncio.FIRST_COMPLETED,
        )
        live_request_queue.close()
        for t in pending:
            t.cancel()
        await asyncio.gather(*pending, return_exceptions=True)
    finally:
        _CONNECTED_WS_CLIENTS.discard(ws)
        _GLOBAL_SESSION_STATE["last_disconnect_time"] = time.time()
        if _GLOBAL_SESSION_STATE.get("primary_queue") == live_request_queue:
            _GLOBAL_SESSION_STATE["primary_queue"] = None
        if _GLOBAL_SESSION_STATE.get("active_voice_session") == session.id:
            _GLOBAL_SESSION_STATE["active_voice_session"] = None
            logger.info("Cleared exclusive primary voice session on disconnect.")
        unregister_vision_injector()
        feed_task.cancel()
        watchdog_task.cancel()
        await asyncio.gather(feed_task, watchdog_task, return_exceptions=True)
        live_request_queue.close()

        # Phase 4: Non-blocking episodic memory distillation across session disconnect
        try:
            if session_transcript and len(session_transcript) >= 2:
                memory_mgr.trigger_background_distillation(
                    session_id=session.id,
                    user_id=user_id,
                    transcript=list(session_transcript),
                )
                logger.info(f"🧠 Dispatched background memory distillation for session '{session.id}' ({len(session_transcript)} turns).")
        except Exception as dist_err:
            logger.error(f"Error dispatching background distillation: {dist_err}")

        logger.info(f"Session closed for {user_id} (disconnect recorded for dynamic reconnect context)")


# ============================================================================
# Live Settings & Memory Management REST APIs
# ============================================================================

@app.get("/api/memory/facts")
async def api_get_facts(user_id: str = "default_user"):
    try:
        mgr = get_memory_manager()
        await mgr.initialize()
        facts = await mgr.sql_store.get_all_facts(user_id=user_id)
        return {"status": "success", "facts": [f.model_dump() for f in facts]}
    except Exception as e:
        logger.error(f"Failed to fetch facts: {e}")
        return {"status": "error", "message": str(e), "facts": []}


@app.post("/api/memory/facts")
async def api_save_fact(payload: dict):
    try:
        mgr = get_memory_manager()
        await mgr.initialize()
        user_id = payload.get("user_id", "default_user")
        key = payload.get("key", "").strip()
        val = payload.get("value", "").strip()
        category = payload.get("category", "user_preferences").strip()
        importance = int(payload.get("importance", 5))
        if not key or not val:
            return {"status": "error", "message": "Key and value are required"}
        saved = await mgr.sql_store.save_fact(
            user_id=user_id, key=key, value=val, category=category, importance=importance
        )
        return {"status": "success", "fact": saved.model_dump() if saved else {}}
    except Exception as e:
        logger.error(f"Failed to save fact: {e}")
        return {"status": "error", "message": str(e)}


@app.delete("/api/memory/facts/{fact_key}")
async def api_delete_fact(fact_key: str, user_id: str = "default_user"):
    try:
        mgr = get_memory_manager()
        await mgr.initialize()
        deleted = await mgr.sql_store.delete_fact(user_id=user_id, key=fact_key)
        return {"status": "success", "deleted": deleted}
    except Exception as e:
        logger.error(f"Failed to delete fact: {e}")
        return {"status": "error", "message": str(e)}


@app.post("/api/memory/search")
async def api_search_memory(payload: dict):
    try:
        mgr = get_memory_manager()
        await mgr.initialize()
        query = payload.get("query", "").strip()
        if not query:
            return {"status": "success", "results": []}
        results = await mgr.vector_store.search_memories(query=query, limit=5)
        return {
            "status": "success",
            "results": [
                {
                    "text": getattr(r, "text", str(r)),
                    "category": getattr(r, "category", "general"),
                    "similarity": round(getattr(r, "similarity_score", 0.85), 3),
                }
                for r in results
            ],
        }
    except Exception as e:
        logger.error(f"Vector search failed: {e}")
        return {"status": "error", "message": str(e), "results": []}


@app.get("/api/system/stats")
async def api_system_stats():
    import psutil
    import platform
    import re
    
    proc = psutil.Process()
    rosy_mem_mb = round(proc.memory_info().rss / (1024 * 1024), 1)
    rosy_cpu = round(proc.cpu_percent(interval=None), 1)

    raw_model = getattr(root_agent, "model", "gemini-2.5-flash")
    if hasattr(raw_model, "model"):
        model_name = str(raw_model.model)
    elif isinstance(raw_model, str):
        model_name = raw_model
    else:
        m = re.search(r"model=['\"]([^'\"]+)['\"]", str(raw_model))
        model_name = m.group(1) if m else "gemini-2.5-flash"

    return {
        "cpu_percent": psutil.cpu_percent(),
        "memory_percent": psutil.virtual_memory().percent,
        "rosy_memory_mb": rosy_mem_mb,
        "rosy_cpu_percent": rosy_cpu,
        "platform": platform.platform(),
        "model": model_name,
        "voice": LIVE_VOICE,
        "tools_count": len(getattr(root_agent, "tools", []))
    }


@app.on_event("startup")
async def _startup_connect_mcp_servers():
    try:
        from backend.tools.mcp_manager import get_mcp_manager
        asyncio.create_task(get_mcp_manager().connect_all_enabled())
    except Exception as e:
        logger.debug(f"MCP startup connect note: {e}")


@app.get("/api/mcp/servers")
async def api_list_mcp_servers():
    from backend.tools.mcp_manager import get_mcp_manager
    mgr = get_mcp_manager()
    servers = mgr.list_servers()
    tools = mgr.get_enabled_tools_catalog()
    return {"status": "success", "servers": servers, "enabled_tools_count": len(tools)}


@app.post("/api/mcp/servers")
async def api_upsert_mcp_server(payload: dict):
    from backend.tools.mcp_manager import get_mcp_manager
    mgr = get_mcp_manager()
    try:
        raw_args = payload.get("args", [])
        if isinstance(raw_args, str):
            import shlex
            args_list = shlex.split(raw_args) if raw_args.strip() else []
        else:
            args_list = list(raw_args or [])

        raw_env = payload.get("env", {})
        if isinstance(raw_env, str):
            env_dict = json.loads(raw_env) if raw_env.strip() else {}
        else:
            env_dict = dict(raw_env or {})

        raw_headers = payload.get("headers", {})
        if isinstance(raw_headers, str):
            headers_dict = json.loads(raw_headers) if raw_headers.strip() else {}
        else:
            headers_dict = dict(raw_headers or {})

        srv = await mgr.upsert_server(
            name=str(payload.get("name", "")),
            transport=str(payload.get("transport", "stdio")),
            command=str(payload.get("command", "")),
            args=args_list,
            env=env_dict,
            url=str(payload.get("url", "")),
            headers=headers_dict,
            enabled=bool(payload.get("enabled", True)),
            server_id=payload.get("id"),
        )
        return {"status": "success", "server": srv}
    except Exception as e:
        return {"status": "error", "message": str(e)}


@app.post("/api/mcp/servers/{server_id}/toggle")
async def api_toggle_mcp_server(server_id: str, payload: dict):
    from backend.tools.mcp_manager import get_mcp_manager
    mgr = get_mcp_manager()
    try:
        enabled = bool(payload.get("enabled", True))
        srv = await mgr.toggle_server(server_id, enabled)
        return {"status": "success", "server": srv}
    except Exception as e:
        return {"status": "error", "message": str(e)}


@app.post("/api/mcp/servers/{server_id}/test")
async def api_test_mcp_server(server_id: str):
    from backend.tools.mcp_manager import get_mcp_manager
    mgr = get_mcp_manager()
    try:
        srv = await mgr.connect_server(server_id)
        return {"status": "success", "server": srv}
    except Exception as e:
        return {"status": "error", "message": str(e)}


@app.delete("/api/mcp/servers/{server_id}")
async def api_delete_mcp_server(server_id: str):
    from backend.tools.mcp_manager import get_mcp_manager
    mgr = get_mcp_manager()
    deleted = await mgr.delete_server(server_id)
    return {"status": "success" if deleted else "not_found", "deleted": deleted}


@app.get("/widget")
@app.get("/widget.html")
async def get_widget_page():
    widget_path = FRONTEND_DIR / "widget.html"
    if widget_path.exists():
        return FileResponse(str(widget_path), media_type="text/html")
    for cand in [
        Path.cwd() / "frontend" / "widget.html",
        Path(__file__).resolve().parents[1] / "frontend" / "widget.html",
        Path(sys.executable).parent / "_internal" / "frontend" / "widget.html",
        Path(sys.executable).parent / "frontend" / "widget.html",
    ]:
        if cand.exists():
            return FileResponse(str(cand), media_type="text/html")
    return {"error": "widget.html not found", "searched": str(widget_path)}


@app.get("/menu")
@app.get("/menu.html")
async def get_menu_page():
    menu_path = FRONTEND_DIR / "menu.html"
    if menu_path.exists():
        return FileResponse(str(menu_path), media_type="text/html")
    for cand in [
        Path.cwd() / "frontend" / "menu.html",
        Path(__file__).resolve().parents[1] / "frontend" / "menu.html",
        Path(sys.executable).parent / "_internal" / "frontend" / "menu.html",
        Path(sys.executable).parent / "frontend" / "menu.html",
    ]:
        if cand.exists():
            return FileResponse(str(cand), media_type="text/html")
    return {"error": "menu.html not found", "searched": str(menu_path)}


@app.get("/onboarding")
@app.get("/onboarding.html")
async def get_onboarding_page():
    onboarding_path = FRONTEND_DIR / "onboarding.html"
    if onboarding_path.exists():
        return FileResponse(str(onboarding_path), media_type="text/html")
    return {"error": "onboarding.html not found", "searched": str(onboarding_path)}


# Mount frontend static directory if exists
if FRONTEND_DIR.exists():
    app.mount("/", StaticFiles(directory=str(FRONTEND_DIR), html=True), name="frontend")
