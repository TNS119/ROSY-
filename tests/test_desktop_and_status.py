"""
Test suite for ROSY Desktop Actuation & Visual Status Confirmation Engine.
Tests:
1. Intent detection from user speech (search vs native desktop apps).
2. Physical app launching on Windows (Notepad, Calculator).
3. Visual confirmation prompt invariants.
"""
import asyncio
import subprocess
import sys
from pathlib import Path

# Add project root to sys.path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

# pyrefly: ignore[missing-import]
import pytest
from backend.tools.desktop_tools import (
    desktop_open_app,
    desktop_close_app,
    desktop_type_text,
    desktop_press_key,
    detect_desktop_actuation,
    COMMON_APPS,
    COMMON_WEBSITES,
)
from backend.tools.system_tools import get_battery_status

@pytest.mark.asyncio
async def test_detect_desktop_actuation():
    # Test Commercial / E-Commerce site search patterns
    res_site1 = detect_desktop_actuation("open flipkart and search for iphone 15")
    assert res_site1 == ("site_search", ("flipkart", "iphone 15"))

    res_site2 = detect_desktop_actuation("search for macbook pro on amazon")
    assert res_site2 == ("site_search", ("amazon", "macbook pro"))

    # Test Direct site open
    res_site3 = detect_desktop_actuation("open youtube")
    assert res_site3 == ("navigate", "https://www.youtube.com")

    # Test YouTube & Media Play Commands
    res_yt1 = detect_desktop_actuation("YouTube and play")
    assert res_yt1 == ("play_youtube", "trending songs")

    res_yt2 = detect_desktop_actuation("I want you to play Ramayana Telugu songs, which is Namit Malhotra's Ramayana. Telugu songs")
    assert res_yt2 is not None and res_yt2[0] == "play_youtube"
    assert "ramayana telugu songs" in res_yt2[1]

    res_yt3 = detect_desktop_actuation("Ravana song. from it")
    assert res_yt3 == ("play_youtube", "ravana song")

    # Ordinal YouTube video / song selection (contextual list selection)
    res_yt4 = detect_desktop_actuation("play the first video")
    assert res_yt4 == ("click_yt_index", 1)

    res_yt5 = detect_desktop_actuation("play the second song")
    assert res_yt5 == ("click_yt_index", 2)

    res_yt6 = detect_desktop_actuation("play the 2nd video")
    assert res_yt6 == ("click_yt_index", 2)

    res_yt7 = detect_desktop_actuation("play the third song")
    assert res_yt7 == ("click_yt_index", 3)

    # YouTube search without auto-play
    res_search_yt = detect_desktop_actuation("search for a movie song")
    assert res_search_yt is not None and res_search_yt[0] == "search_youtube"

    # Home page navigation
    res_home = detect_desktop_actuation("go to home page")
    assert res_home == ("go_home", "")

    # Test Calculator typing / arithmetic
    res_calc = detect_desktop_actuation("type 125 * 8 in calculator")
    assert res_calc == ("type", ("calculator", "125*8="))

    # Test Battery inquiry
    res_batt = detect_desktop_actuation("how much battery percentage is left?")
    assert res_batt == ("battery", "")

    # Test Media Playback Controls (Pause / Stop / Resume / Fullscreen / Mute)
    assert detect_desktop_actuation("stop the sun") == ("media_control", "pause")
    assert detect_desktop_actuation("stop the song") == ("media_control", "pause")
    assert detect_desktop_actuation("pause the video") == ("media_control", "pause")
    assert detect_desktop_actuation("resume the song") == ("media_control", "play")
    assert detect_desktop_actuation("full screen") == ("media_control", "fullscreen")
    assert detect_desktop_actuation("mute the video") == ("media_control", "mute")

    # Test Wikipedia site search pattern
    res1 = detect_desktop_actuation("open wikipedia and search for black holes.")
    assert res1 == ("site_search", ("wikipedia", "black holes"))

    res2 = detect_desktop_actuation("search for quantum computing on wikipedia")
    assert res2 == ("site_search", ("wikipedia", "quantum computing"))

    # Test General search pattern (explicit browser instruction)
    res_gen = detect_desktop_actuation("search for artificial intelligence on browser")
    assert res_gen == ("search", "artificial intelligence")

    # Conversational knowledge queries must NEVER trigger desktop actuation / browser popups
    assert detect_desktop_actuation("tell me about abdul kalam") is None
    assert detect_desktop_actuation("who was einstein") is None

    # Test Native Desktop app patterns
    res3 = detect_desktop_actuation("please open notepad now")
    assert res3 == ("app", "notepad")

    res4 = detect_desktop_actuation("can you launch calculator")
    assert res4 == ("app", "calculator")

    res5 = detect_desktop_actuation("open file explorer")
    assert res5 == ("app", "file explorer")

    # Test Combined Open and Type/Calculate into Calculator
    res_comb_calc = detect_desktop_actuation("open calculator and type 15 * 40 in it")
    assert res_comb_calc == ("type", ("calculator", "15*40="))

    res_stt_calc = detect_desktop_actuation("Can you open car repair manual type 15 to 40 in it?")
    assert res_stt_calc == ("type", ("calculator", "15*40="))

    # Test Combined Open and Write into Notepad / Word
    res_comb_note = detect_desktop_actuation("open notepad and write an essay on abdul kalam")
    assert res_comb_note == ("write_essay", ("notepad", "abdul kalam"))

    res_word_note = detect_desktop_actuation("write an essay about quantum computing in word")
    assert res_word_note == ("write_essay", ("word", "quantum computing"))

    # Test Multi-Tab and Window commands
    res_tab = detect_desktop_actuation("switch to tab 2")
    assert res_tab == ("switch_tab", "2")

    res_tab_other = detect_desktop_actuation("switch to the other tab")
    assert res_tab_other == ("switch_tab", "other")

    res_close_win = detect_desktop_actuation("close the window")
    assert res_close_win == ("close_browser", "")

    # Test Browser Open variations
    res_br1 = detect_desktop_actuation("open the browser")
    assert res_br1 == ("navigate", "https://www.google.com")

    res_br2 = detect_desktop_actuation("can you open the browser")
    assert res_br2 == ("navigate", "https://www.google.com")

    # Test Close app patterns
    res_close1 = detect_desktop_actuation("close the unnecessary one")
    assert res_close1 == ("close_app", "notepad")

    res_close2 = detect_desktop_actuation("close notepad")
    assert res_close2 == ("close_app", "notepad")

    # Test Autonomous Gmail & Inbox intent
    res_gmail = detect_desktop_actuation("open gmail and read the first mail")
    assert res_gmail == ("read_gmail", "")

    # Test Dynamic Scroll and Coordinate Click commands
    res_scroll_down = detect_desktop_actuation("scroll down")
    assert res_scroll_down == ("scroll", ("down", 220))

    res_scroll_up = detect_desktop_actuation("scroll up a little")
    assert res_scroll_up == ("scroll", ("up", 120))

    # Test explicit pixel amount scrolling (e.g. "I want you to scroll up to 1000 pixel.")
    res_scroll_1000 = detect_desktop_actuation("I want you to scroll up to 1000 pixel.")
    assert res_scroll_1000 == ("scroll", ("up", 1000))

    res_scroll_500 = detect_desktop_actuation("scroll down 500px")
    assert res_scroll_500 == ("scroll", ("down", 500))

    res_scroll_top = detect_desktop_actuation("scroll to top")
    assert res_scroll_top == ("scroll", ("top", 0))

    res_coord_click = detect_desktop_actuation("click at 450, 320")
    assert res_coord_click == ("click_coord", (450, 320))

    # Test non-actuation query
    res6 = detect_desktop_actuation("tell me a joke about robots")
    assert res6 is None
    print("\n[TEST PASS] Intent detection for search, open apps, typing, and close apps verified.")

@pytest.mark.asyncio
async def test_desktop_type_text():
    # Test typing standard arithmetic into Calculator
    calc_res = await desktop_type_text("calculator", "15 * 40")
    assert calc_res["status"] == "success"
    assert calc_res["result"] == 600
    print("\n[TEST PASS] Calculator typing: 15 * 40 = 600 verified.")

    # Test square root typing: 5√3
    calc_sqrt = await desktop_type_text("calculator", "5√3")
    assert calc_sqrt["status"] == "success"
    assert round(calc_sqrt["result"], 2) == 8.66
    print(f"\n[TEST PASS] Calculator 5√3 verified: {calc_sqrt['result']}")

    # Test spoken square root: 5 root 3
    calc_root = await desktop_type_text("calculator", "5 root 3")
    assert calc_root["status"] == "success"
    assert round(calc_root["result"], 2) == 8.66
    print(f"\n[TEST PASS] Calculator '5 root 3' verified: {calc_root['result']}")

    # Test creating a new file in Notepad with structured side headings
    note_res = await desktop_type_text("notepad", "create a new file and write an essay on abdul kalam with structured side headings")
    assert note_res["status"] == "success"
    assert "abdul kalam" in note_res["text"].lower()
    assert "file_created" in note_res
    assert "--- early life" in note_res["text"].lower()
    print(f"\n[TEST PASS] Notepad fresh file creation with side headings verified: {note_res.get('file_created')}")

    # Clean up
    await desktop_close_app("calculator")
    await desktop_close_app("notepad")
    subprocess.run(["taskkill", "/F", "/IM", "notepad.exe"], capture_output=True)

@pytest.mark.asyncio
async def test_battery_status_read():
    status = get_battery_status()
    assert isinstance(status, str)
    assert len(status) > 10
    print(f"\n[TEST PASS] Battery reader returned: {status}")

@pytest.mark.asyncio
async def test_physical_app_launch_and_status():
    # Test launching Notepad
    res = await desktop_open_app("notepad")
    assert res["status"] == "success"
    assert res["action"] == "open_app"

    # Test debouncing / deduplication on rapid second launch
    res_dup = await desktop_open_app("notepad")
    assert res_dup["status"] == "success"
    assert res_dup.get("deduplicated") is True
    print("\n[TEST PASS] Deduplication verified on rapid duplicate launch.")

    # Test closing Notepad via desktop_close_app
    await asyncio.sleep(0.5)
    res_close = await desktop_close_app("notepad")
    assert res_close["status"] == "success"
    print("\n[TEST PASS] Graceful window closure via desktop_close_app verified.")

    # Clean up any leftover notepad process
    subprocess.run(["taskkill", "/F", "/IM", "notepad.exe"], capture_output=True)

@pytest.mark.asyncio
async def test_ddae_symbols_contract_in_main():
    """Verify that every symbol used by DDAE and actuation in backend/main.py is imported and callable."""
    import backend.main as main_mod

    required_callables = [
        "browser_scroll",
        "browser_click",
        "browser_type",
        "browser_press_key",
        "browser_search",
        "browser_navigate",
        "browser_play_youtube",
        "browser_skip_ad",
        "browser_read_page",
        "browser_get_clickable_elements",
        "browser_switch_tab",
        "browser_close",
        "bring_browser_to_foreground",
        "desktop_open_app",
        "desktop_close_app",
        "desktop_type_text",
        "desktop_press_key",
        "bring_app_to_foreground",
        "detect_desktop_actuation",
        "get_battery_status",
    ]

    for sym in required_callables:
        assert hasattr(main_mod, sym), f"Symbol '{sym}' missing from backend/main.py!"
        assert callable(getattr(main_mod, sym)), f"Symbol '{sym}' in backend/main.py is not callable!"

    print(f"\n[TEST PASS] All {len(required_callables)} DDAE actuation symbols verified imported and callable in backend/main.py.")

@pytest.mark.asyncio
async def test_zero_undefined_globals_across_codebase():
    """Permanent Anti-Recurrence Invariant: Verify 0 undefined global variables in any Python module in backend/."""
    import ast
    import builtins
    import os
    import symtable

    builtins_set = set(dir(builtins))
    allowed_special = {"__file__", "__name__", "__conditional_annotations__", "pytest"}
    undefined_found = []

    for root, _, files in os.walk("backend"):
        for file in files:
            if file.endswith(".py"):
                path = os.path.join(root, file)
                with open(path, "r", encoding="utf-8") as f:
                    src = f.read()
                tree = ast.parse(src, filename=path)
                defined = set(builtins_set)
                for node in ast.walk(tree):
                    if isinstance(node, ast.Import):
                        for alias in node.names:
                            defined.add(alias.asname or alias.name.split(".")[0])
                    elif isinstance(node, ast.ImportFrom):
                        for alias in node.names:
                            defined.add(alias.asname or alias.name)
                    elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                        defined.add(node.name)
                    elif isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store):
                        defined.add(node.id)

                st = symtable.symtable(src, path, "exec")
                def check_table(t, scope=""):
                    for sym in t.get_symbols():
                        if sym.is_global() and sym.is_referenced() and not sym.is_assigned():
                            name = sym.get_name()
                            if name not in defined and name not in allowed_special:
                                undefined_found.append(f"{path} in scope {scope}: undefined global '{name}'")
                    for child in t.get_children():
                        check_table(child, f"{scope}->{child.get_name()}")

                check_table(st, "module")

    assert not undefined_found, f"Found undefined globals in backend: {undefined_found}"
    print(f"\n[TEST PASS] 0 undefined globals verified across all modules in backend/.")

@pytest.mark.asyncio
async def test_all_imports_and_symbols_resolve_cleanly():
    """Verify that every module in backend/ and tests/ can be cleanly imported and all imported symbols exist."""
    import importlib
    import os
    from pathlib import Path

    repo_root = Path(__file__).resolve().parents[1]
    py_files = []
    for folder in ["backend", "tests"]:
        folder_path = repo_root / folder
        for root, _, files in os.walk(folder_path):
            for f in files:
                if f.endswith(".py"):
                    py_files.append(Path(root) / f)

    import_errors = []
    for fp in py_files:
        rel = fp.relative_to(repo_root)
        parts = list(rel.parts)
        if parts[-1].endswith(".py"):
            parts[-1] = parts[-1][:-3]
        mod_name = ".".join(parts)
        try:
            importlib.import_module(mod_name)
        except Exception as e:
            import_errors.append(f"{mod_name}: {type(e).__name__} - {e}")

    assert not import_errors, f"Import errors detected: {import_errors}"
    print(f"\n[TEST PASS] Clean dynamic import verified across {len(py_files)} Python files.")

@pytest.mark.asyncio
async def test_grounding_and_anti_hallucination_guardrails():
    """Verify that ungrounded, trailing, or ambiguous queries are blocked from launching searches or tools."""
    from backend.tools.browser_tools import browser_search, browser_navigate
    from backend.agent.rosy_agent import fast_tool_callback

    # 1. Trailing or hesitant speech must NOT trigger any actuation
    assert detect_desktop_actuation("I think more uh I just want to know about uh") is None
    assert detect_desktop_actuation("Can you look up uh") is None
    assert detect_desktop_actuation("I just want to know about") is None

    # 2. browser_search must reject blank or filler queries
    res_blank = await browser_search(query="  uh  ")
    assert res_blank["status"] == "clarification_needed"
    assert "clarification" in res_blank.get("status", "") or "clarification" in res_blank.get("message", "").lower()

    res_empty = await browser_search(query="")
    assert res_empty["status"] == "clarification_needed"

    # 3. browser_navigate must reject invalid or empty URLs
    res_nav_empty = await browser_navigate(url="")
    assert res_nav_empty["status"] == "failed"

    # 4. fast_tool_callback must intercept ungrounded search
    class DummyTool:
        name = "browser_search"
    res_intercept = fast_tool_callback(DummyTool(), {"query": "uh"}, None)
    assert res_intercept is not None
    assert res_intercept["status"] == "clarification_needed"

    print("\n[TEST PASS] Grounding and anti-hallucination guardrails verified.")

@pytest.mark.asyncio
async def test_dynamic_contextual_greeting_engine():
    """Verify that startup greetings are dynamic, contextual, time-aware, and never repeat consecutively."""
    from backend.main import generate_dynamic_greeting, _GLOBAL_SESSION_STATE
    import time

    # Fresh session
    _GLOBAL_SESSION_STATE["session_count"] = 1
    _GLOBAL_SESSION_STATE["last_disconnect_time"] = 0.0
    _GLOBAL_SESSION_STATE["last_greeting_idx"] = -1

    g1 = generate_dynamic_greeting()
    assert isinstance(g1, str) and len(g1) > 10
    assert any(title in g1 for title in ["Boss", "Sir", "Bunny", "Darling"])

    # Consecutive greeting must not be identical
    g2 = generate_dynamic_greeting()
    assert isinstance(g2, str) and len(g2) > 10
    assert g1 != g2, "Consecutive greetings must rotate dynamically and not be identical!"

    # Simulate quick reconnect (< 15 mins)
    _GLOBAL_SESSION_STATE["session_count"] = 2
    _GLOBAL_SESSION_STATE["last_disconnect_time"] = time.time() - 30.0  # 30 seconds ago
    g_reconnect = generate_dynamic_greeting()
    assert any(w in g_reconnect.lower() for w in ["welcome back", "back with you", "reconnected", "back on the deck", "connection restored"])

    print("\n[TEST PASS] Dynamic contextual greeting engine verified.")

@pytest.mark.asyncio
async def test_standby_mode_and_wake_loop():
    """Verify that user standby commands are accurately detected, background noise during standby is suppressed, and only explicit wake triggers restore the session."""
    from backend.tools.desktop_tools import detect_desktop_actuation

    # 1. Test diverse natural language standby commands
    standby_phrases = [
        "No. Go into standby mode. Don't listen to my watch.",
        "Rosy, go to standby",
        "Be in standby mode",
        "Please enter standby mode",
        "Stop listening for a while",
        "Sleep mode",
    ]
    for phrase in standby_phrases:
        res = detect_desktop_actuation(phrase)
        assert res == ("standby", "enter"), f"Failed to detect standby intent in: '{phrase}'"

    # 2. Test explicit wake triggers
    wake_phrases = [
        "Hey Rosie",
        "Hey Rosy",
        "Wake up Rosie",
        "Wake up now",
        "Okay Rosie, wake up",
    ]
    for phrase in wake_phrases:
        res = detect_desktop_actuation(phrase)
        assert res == ("standby", "wake"), f"Failed to detect wake intent in: '{phrase}'"

    # 3. Test background room conversation that MUST NOT trigger standby or wake
    casual_chatter = [
        "Okay, right. Great, how are you?",
        "What are we having for lunch?",
        "Did you see the weather forecast?",
        "Let me call John real quick.",
    ]
    for phrase in casual_chatter:
        res = detect_desktop_actuation(phrase)
        assert res is None or res[0] != "standby", f"Background chatter triggered false standby/wake: '{phrase}'"

    print("\n[TEST PASS] Standby mode & wake loop state machine verified.")

@pytest.mark.asyncio
async def test_non_blocking_fast_tool_callback_and_permission_prompt():
    """Verify that fast_tool_callback dispatches background tools asynchronously with instant status ack, and permission_guard emits verbal prompt events."""
    from backend.agent.rosy_agent import fast_tool_callback, action_events, _BACKGROUND_TOOLS
    from backend.security.permission_guard import perm_guard
    from unittest.mock import MagicMock

    # Clear any residual events from previous test cases
    while not action_events.empty():
        action_events.get_nowait()

    # 1. Test fast_tool_callback for background tool (browser_click)
    mock_tool = MagicMock()
    mock_tool.name = "browser_click"
    mock_tool.func = lambda **kw: {"status": "success", "message": "Clicked button"}

    res = fast_tool_callback(mock_tool, {"selector_or_text": "Sign In"}, None)
    assert res is not None, "fast_tool_callback must return instant acknowledgment for background tools!"
    assert res.get("status") == "executing"
    assert res.get("action") == "browser_click"

    # Verify action event was queued
    evt = await action_events.get()
    assert evt["tool"] == "browser_click"
    assert evt["status"] == "executing"

    # Wait for background task to complete and clear queue
    await asyncio.sleep(0.05)
    while not action_events.empty():
        action_events.get_nowait()

    # 2. Test permission prompt event emission
    req_task = asyncio.create_task(
        perm_guard.request_permission("browser_click", "Click Buy with EMI button", timeout=2.0)
    )
    await asyncio.sleep(0.05)

    perm_evt = await action_events.get()
    assert perm_evt["status"] == "permission_required"
    assert "Buy with EMI" in perm_evt["description"]

    # Cleanly resolve permission
    perm_guard.resolve_by_voice("Yes proceed")
    approved = await req_task
    assert approved is True

    print("\n[TEST PASS] Non-blocking fast_tool_callback & verbal permission prompt verified.")

if __name__ == "__main__":
    async def main():
        print("Running Desktop Actuation & Visual Status Confirmation Tests...")
        await test_detect_desktop_actuation()
        await test_physical_app_launch_and_status()
        print("\nALL DESKTOP ACTUATION & STATUS CONFIRMATION TESTS PASSED!")

    asyncio.run(main())
