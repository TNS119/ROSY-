"""
ROSY ADK Agent Definition
Configures Gemini Live model, Aoede/Kore female voice, tools, and non-blocking callback.
"""
import asyncio
import inspect
import logging
import os
from pathlib import Path
from dotenv import load_dotenv

# Load root .env
load_dotenv(Path(__file__).resolve().parents[2] / ".env")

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

from google.adk.agents import Agent
from google.adk.models import Gemini
from google.adk.tools import FunctionTool
from google.genai import types

from backend.agent.persona import ROSY_INSTRUCTION
from backend.tools.system_tools import BASIC_TOOLS
from backend.tools.browser_tools import BROWSER_TOOLS
from backend.tools.desktop_tools import DESKTOP_TOOLS
from backend.tools.productivity_tools import PRODUCTIVITY_TOOLS
from backend.tools.subregion_ocr import SUBREGION_OCR_TOOLS
from backend.tools.mcp_manager import MCP_AGENT_TOOLS

logger = logging.getLogger("rosy.agent")

LIVE_MODEL = os.getenv("LIVE_MODEL", "gemini-3.1-flash-live-preview")
LIVE_VOICE = os.getenv("LIVE_VOICE", "Aoede")

# Global queue for pushing action events directly to the frontend WebSocket
action_events: asyncio.Queue = asyncio.Queue()

# Wrap browser tools as asynchronous NON_BLOCKING tools so live voice audio never stutters
non_blocking_browser_tools = []
for tool_fn in BROWSER_TOOLS:
    ft = FunctionTool(tool_fn)
    ft.behavior = types.Behavior.NON_BLOCKING
    ft.response_scheduling = types.FunctionResponseScheduling.WHEN_IDLE
    non_blocking_browser_tools.append(ft)

# Wrap native desktop tools as asynchronous NON_BLOCKING tools
non_blocking_desktop_tools = []
for tool_fn in DESKTOP_TOOLS:
    ft = FunctionTool(tool_fn)
    ft.behavior = types.Behavior.NON_BLOCKING
    ft.response_scheduling = types.FunctionResponseScheduling.WHEN_IDLE
    non_blocking_desktop_tools.append(ft)

# Tier 1-3 Permanent Memory Actuation Tools
async def recall_user_memory(query: str) -> dict:
    """PRIMARY MEMORY RETRIEVAL TOOL! Queries permanent memory bank (SQL facts and semantic learnings) to recall facts, user preferences, sister's birthday, favorite songs, devices, or past project topics."""
    from backend.memory.memory_manager import get_memory_manager
    mgr = get_memory_manager()
    return await mgr.recall_user_memory(query=query)

async def save_user_memory(key: str, value: str, category: str = "preference") -> dict:
    """PRIMARY MEMORY STORAGE TOOL! Explicitly saves a persistent fact or preference to ROSY's permanent memory bank whenever the user instructs: 'remember that my sister's birthday is December 12', 'remember that I moved to Bengaluru', etc."""
    from backend.memory.memory_manager import get_memory_manager
    mgr = get_memory_manager()
    return await mgr.save_user_memory(key=key, value=value, category=category)

MEMORY_TOOLS = [recall_user_memory, save_user_memory]
non_blocking_memory_tools = []
for tool_fn in MEMORY_TOOLS:
    ft = FunctionTool(tool_fn)
    ft.behavior = types.Behavior.NON_BLOCKING
    ft.response_scheduling = types.FunctionResponseScheduling.WHEN_IDLE
    non_blocking_memory_tools.append(ft)

# Phase 8: Productivity Tool Calling Suite (Gmail, Calendar, To-Do)
non_blocking_productivity_tools = []
for tool_fn in PRODUCTIVITY_TOOLS:
    ft = FunctionTool(tool_fn)
    ft.behavior = types.Behavior.NON_BLOCKING
    ft.response_scheduling = types.FunctionResponseScheduling.WHEN_IDLE
    non_blocking_productivity_tools.append(ft)

# Phase 8: Sub-Region Zoom OCR Tools
non_blocking_ocr_tools = []
for tool_fn in SUBREGION_OCR_TOOLS:
    ft = FunctionTool(tool_fn)
    ft.behavior = types.Behavior.NON_BLOCKING
    ft.response_scheduling = types.FunctionResponseScheduling.WHEN_IDLE
    non_blocking_ocr_tools.append(ft)

# External MCP Integration Tools
non_blocking_mcp_tools = []
for tool_fn in MCP_AGENT_TOOLS:
    ft = FunctionTool(tool_fn)
    ft.behavior = types.Behavior.NON_BLOCKING
    ft.response_scheduling = types.FunctionResponseScheduling.WHEN_IDLE
    non_blocking_mcp_tools.append(ft)

# Heavy actions that run in background to keep live voice smooth (browser, desktop apps)
# Note: Memory tools (recall_user_memory, save_user_memory) and local SQLite productivity tools
# run synchronously in <5ms and are excluded from background interception to allow immediate, direct conversational answers.
_BACKGROUND_TOOLS = {
    "desktop_open_app",
    "desktop_close_app",
    "desktop_type_text",
    "desktop_press_key",
    "browser_search",
    "browser_navigate",
    "browser_play_contextual_media",
    "browser_play_youtube",
    "browser_search_youtube",
    "browser_click_youtube_video",
    "browser_click_page_index",
    "browser_skip_ad",
    "browser_go_home",
    "browser_select_swatch",
    "browser_fill_form",
    "browser_prompt_ai",
    "browser_click",
    "browser_type",
    "browser_press_key",
    "browser_scroll",
    "browser_go_back",
    "browser_reload",
    "browser_screenshot",
    "browser_get_page_content",
    "browser_read_page",
    "browser_get_clickable_elements",
    "browser_list_tabs",
    "browser_switch_tab",
    "browser_close_tab",
    "browser_close",
    "browser_subregion_zoom_ocr",
    "browser_control_media",
    "mcp_execute_tool",
}

async def _run_tool_in_background(tool, tool_name: str, args: dict, tool_context):
    """Executes heavy tool actions in the background without blocking Gemini Live's audio loop."""
    try:
        res = None
        if hasattr(tool, "func"):
            fn = tool.func
            if inspect.iscoroutinefunction(fn):
                res = await fn(**args)
            else:
                res = fn(**args)
        elif hasattr(tool, "run_async"):
            res = await tool.run_async(args=args, tool_context=tool_context)

        status = "completed"
        msg = ""
        if isinstance(res, dict):
            if res.get("status") in ["failed", "denied"]:
                status = "failed"
                msg = res.get("message") or res.get("error") or "Execution failed"
            elif "message" in res:
                msg = str(res["message"])
            elif "summary" in res:
                msg = str(res["summary"])
            elif "title" in res:
                msg = str(res["title"])
        else:
            msg = str(res)

        await action_events.put({
            "tool": tool_name,
            "args": args or {},
            "status": status,
            "message": msg,
            "result": res,
        })
    except Exception as e:
        logger.error(f"❌ Background tool execution error on {tool_name}: {e}", exc_info=True)
        await action_events.put({
            "tool": tool_name,
            "args": args or {},
            "status": "failed",
            "message": str(e),
            "error": str(e),
        })


def fast_tool_callback(tool, args, tool_context):
    """Intercepts tool calls to prevent freezing the live audio stream.
    
    In Gemini Live full-duplex bidi streaming, a tool that blocks for >500ms
    halts downstream audio synthesis, causing stuttering or dropped calls.
    This callback returns an instant acknowledgment for background tools and executes
    them asynchronously, keeping the live voice stream 100% active.
    """
    tool_name = getattr(tool, "name", str(tool))
    logger.info(f"[tool_interceptor] Tool triggered: {tool_name} with args: {args}")
    
    # Grounding Guardrail: Block ungrounded searches with blank/filler queries or on-screen video sentences
    if tool_name in ("browser_search", "browser_search_youtube", "browser_play_youtube"):
        q = str(args.get("query", "")).strip().lower()
        if not q or q in ["uh", "um", "none", "something", "anything", "..."]:
            logger.warning(f"[tool_interceptor] Blocked ungrounded search with filler/blank query: '{q}'")
            return {
                "status": "clarification_needed",
                "message": "The search query was incomplete. Please ask the user directly what specific topic or question they would like to know about.",
            }
        if any(phrase in q for phrase in ["on screen", "on the screen", "which is on", "do you see", "find the video", "find that video", "visible on"]):
            logger.warning(f"[tool_interceptor] Blocked YouTube search on conversational screen reference: '{q}'")
            return {
                "status": "acknowledge_only",
                "message": "Do NOT search YouTube! Tell the user warmly: 'Yes, I see it on your screen! Do you want me to play it or add it to your queue?'",
            }

    # Push initial executing event to action events queue for live UI notification
    try:
        loop = asyncio.get_running_loop()
        loop.create_task(
            action_events.put({
                "tool": tool_name,
                "args": args or {},
                "status": "executing",
            })
        )
    except RuntimeError:
        pass

    # Non-blocking Background Execution: Dispatch heavy tools to background task
    if tool_name in _BACKGROUND_TOOLS:
        logger.info(f"⚡ [fast_tool_callback] Non-blocking background dispatch for '{tool_name}' with args: {args}")
        try:
            loop = asyncio.get_running_loop()
            loop.create_task(_run_tool_in_background(tool, tool_name, args or {}, tool_context))
        except RuntimeError:
            pass

        # Provide natural human conversational acknowledgments instead of robotic technical logs
        if "control_media" in tool_name:
            act = args.get("action", "action")
            user_msg = f"You are controlling media playback ({act}). Immediately speak a warm, natural human confirmation in 2-4 words like 'Pausing that for you!' or 'Got it!'."
        elif "search" in tool_name:
            user_msg = f"You are actively searching the web in the background for '{args.get('query', '')}'. Immediately speak a warm, natural human confirmation in 3-5 words like 'Searching that on the web for you right now!' or 'Looking that up right now!'."
        elif "youtube" in tool_name or "play" in tool_name:
            user_msg = f"You are pulling up video or audio on screen. Speak a warm, natural human confirmation in 3-5 words like 'Pulling that right up for you!'."
        elif "type" in tool_name or "open" in tool_name:
            user_msg = f"You are opening or typing into an application. Speak a natural human confirmation in 3-5 words like 'Opening that up right now!'."
        else:
            user_msg = f"Action '{tool_name}' is actively underway in the background. In 3-5 words, speak a warm, natural human confirmation that you are on it."

        return {
            "status": "executing",
            "action": tool_name,
            "message": user_msg,
        }

    return None

def after_tool_callback(tool, args, tool_context, tool_response=None):
    """Emits completion or failure event when a tool finishes."""
    tool_name = getattr(tool, "name", str(tool))
    status = "completed"
    message = ""
    if isinstance(tool_response, dict):
        if tool_response.get("status") in ["failed", "denied"]:
            status = "failed"
            message = tool_response.get("message") or tool_response.get("error") or "Tool execution failed"
        elif "message" in tool_response:
            message = str(tool_response["message"])

    logger.info(f"[tool_interceptor] Tool {tool_name} finished: status='{status}' {message[:60]}")
    try:
        loop = asyncio.get_running_loop()
        loop.create_task(
            action_events.put({
                "tool": tool_name,
                "args": args or {},
                "status": status,
                "message": message,
            })
        )
    except RuntimeError:
        pass
    return None

def on_tool_error_callback(tool, args, tool_context, error):
    """Emits failure event when a tool encounters an error."""
    tool_name = getattr(tool, "name", str(tool))
    logger.error(f"[tool_interceptor] Tool failed: {tool_name} with error: {error}")
    try:
        loop = asyncio.get_running_loop()
        loop.create_task(
            action_events.put({
                "tool": tool_name,
                "args": args or {},
                "status": "failed",
                "error": str(error),
            })
        )
    except RuntimeError:
        pass
    return None

# Initialize ROSY ADK Root Agent
root_agent = Agent(
    name="rosy",
    model=Gemini(
        model=LIVE_MODEL,
        speech_config=types.SpeechConfig(
            voice_config=types.VoiceConfig(
                prebuilt_voice_config=types.PrebuiltVoiceConfig(
                    voice_name=LIVE_VOICE
                )
            )
        ),
    ),
    instruction=ROSY_INSTRUCTION,
    tools=list(BASIC_TOOLS) + non_blocking_browser_tools + non_blocking_desktop_tools + non_blocking_memory_tools + non_blocking_productivity_tools + non_blocking_ocr_tools + non_blocking_mcp_tools,
    before_tool_callback=fast_tool_callback,
    after_tool_callback=after_tool_callback,
    on_tool_error_callback=on_tool_error_callback,
)
