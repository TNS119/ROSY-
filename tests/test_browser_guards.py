"""
Regression and Verification Tests for Browser Guards & Immunity Protocols
Verifies:
1. Chrome unsupported flag infobar suppression (--test-type, --disable-infobars).
2. Parallel browser non-interference: bring_app_to_foreground never steals focus from user's personal Chrome windows.
3. YouTube ad-skip engine: fast-forward 16x, strict non-anchor buttons, and signin redirect immunity.
4. Tool registration: browser_skip_ad registered in _BACKGROUND_TOOLS and persona.
"""
import pytest
import re
from backend.tools.browser_tools import BROWSER_TOOLS, browser_skip_ad, browser_click, browser_control_media
from backend.agent.rosy_agent import _BACKGROUND_TOOLS
from backend.agent.persona import ROSY_INSTRUCTION


def test_browser_skip_ad_registration():
    """Asserts browser_skip_ad is registered across tools, background workers, and instructions."""
    assert browser_skip_ad in BROWSER_TOOLS, "browser_skip_ad must be in BROWSER_TOOLS"
    assert "browser_skip_ad" in _BACKGROUND_TOOLS, "browser_skip_ad must be in _BACKGROUND_TOOLS"
    assert "browser_skip_ad()" in ROSY_INSTRUCTION, "browser_skip_ad must be documented in ROSY_INSTRUCTION"


def test_browser_control_media_registration():
    """Asserts browser_control_media is registered in BROWSER_TOOLS and _BACKGROUND_TOOLS."""
    assert browser_control_media in BROWSER_TOOLS, "browser_control_media must be in BROWSER_TOOLS"
    assert "browser_control_media" in _BACKGROUND_TOOLS, "browser_control_media must be in _BACKGROUND_TOOLS"


def test_browser_maximized_no_viewport():
    """Asserts that BrowserManager launches with --start-maximized and no_viewport=True to fill 100% of the screen."""
    import inspect
    from backend.tools.browser_tools import BrowserManager

    src = inspect.getsource(BrowserManager.get_page)
    assert "--start-maximized" in src, "--start-maximized must be present for full screen presentation"
    assert "no_viewport=True" in src, "no_viewport=True must be configured for headed mode"
    assert "viewport=None" in src, "viewport=None must be passed to avoid half-screen constraint"


def test_chrome_launch_args_suppress_infobars():
    """Asserts that BrowserManager launch args contain --test-type and infobar suppression flags."""
    import inspect
    from backend.tools.browser_tools import BrowserManager

    src = inspect.getsource(BrowserManager.get_page)
    assert "--test-type" in src, "--test-type flag must be present to suppress unsupported command line flag infobar"
    assert "--disable-infobars" in src, "--disable-infobars flag must be present"
    assert "--silent-debugger-extension-api" in src, "--silent-debugger-extension-api must be present"
    assert "ignore_default_args" in src, "ignore_default_args must be configured"
    assert "--disable-blink-features=AutomationControlled" in src, "Must ignore AutomationControlled flag"


def test_parallel_browser_non_interference():
    """Asserts that bring_app_to_foreground protects parallel browsers from focus stealing."""
    import inspect
    from backend.tools.desktop_tools import bring_app_to_foreground

    src = inspect.getsource(bring_app_to_foreground)
    # Check protected titles
    for prot in ["gmail", "mail.google", "outlook", "claude", "chatgpt", "gemini", "github", "cursor", "vscode"]:
        assert prot in src, f"Protected title '{prot}' must be in exclusion list"

    # Check that generic Chrome aliases are NOT matched without specific_title
    assert "search_term in [\"chrome\", \"google chrome\", \"browser\"]" in src
    assert "Skip matching generic Chrome windows" in src or "Skip" in src


def test_youtube_controls_and_on_screen_clicks():
    """Asserts that media controls (play, pause, fullscreen, mute) and on-screen song clicks
    route to direct DOM actions and NEVER trigger unwanted YouTube search queries."""
    from backend.tools.desktop_tools import detect_desktop_actuation

    # 1. Media controls
    assert detect_desktop_actuation("stop the sun") == ("media_control", "pause")
    assert detect_desktop_actuation("stop the song") == ("media_control", "pause")
    assert detect_desktop_actuation("pause the song") == ("media_control", "pause")
    assert detect_desktop_actuation("pause the video") == ("media_control", "pause")
    assert detect_desktop_actuation("click pause") == ("media_control", "pause")
    assert detect_desktop_actuation("click stop") == ("media_control", "pause")
    assert detect_desktop_actuation("resume the song") == ("media_control", "play")
    assert detect_desktop_actuation("click play") == ("media_control", "play")
    assert detect_desktop_actuation("full screen") == ("media_control", "fullscreen")
    assert detect_desktop_actuation("make it full screen") == ("media_control", "fullscreen")
    assert detect_desktop_actuation("click full screen") == ("media_control", "fullscreen")
    assert detect_desktop_actuation("click fullscreen") == ("media_control", "fullscreen")
    assert detect_desktop_actuation("unmute the song") == ("media_control", "mute")
    assert detect_desktop_actuation("click mute") == ("media_control", "mute")
    assert detect_desktop_actuation("click unmute") == ("media_control", "mute")

    # 2. On-screen song and video clicks (Must NEVER trigger play_youtube search!)
    assert detect_desktop_actuation("click on the Govinda song") == ("click", "govinda")
    assert detect_desktop_actuation("click on Stop That") == ("click", "stop that")
    assert detect_desktop_actuation("click on Rabbaru Gajulu") == ("click", "rabbaru gajulu")
    assert detect_desktop_actuation("click that song") == ("click_yt_index", 1)
    assert detect_desktop_actuation("click on that video") == ("click_yt_index", 1)
    assert detect_desktop_actuation("click the video on screen") == ("click_yt_index", 1)
    assert detect_desktop_actuation("click the first song on screen") == ("click_yt_index", 1)
    assert detect_desktop_actuation("click 2nd song") == ("click_yt_index", 2)
    assert detect_desktop_actuation("play the second song") == ("click_yt_index", 2)
    assert detect_desktop_actuation("play the song") == ("click_yt_index", 1)
    assert detect_desktop_actuation("play that song") == ("click_yt_index", 1)

    # 3. Context-aware playback (NO unprompted search) vs explicit "search"
    assert detect_desktop_actuation("play a song") == ("play_contextual_media", "generic")
    assert detect_desktop_actuation("play music") == ("play_contextual_media", "generic")
    assert detect_desktop_actuation("play a song on youtube") == ("play_contextual_media", "generic")
    assert detect_desktop_actuation("play another song") == ("play_contextual_media", "next")
    assert detect_desktop_actuation("next song") == ("play_contextual_media", "next")
    assert detect_desktop_actuation("search for a song") == ("search_youtube", "trending songs")
    assert detect_desktop_actuation("search for a song on youtube") == ("search_youtube", "trending songs")
    assert detect_desktop_actuation("open youtube search for a song") == ("search_youtube", "trending songs")
    assert detect_desktop_actuation("click a song") == ("click_yt_index", 1)

    # 4. Acoustic misrecognition and pause variants ("stop the sun", "stop it", "stop that sun")
    assert detect_desktop_actuation("stop the sun") == ("media_control", "pause")
    assert detect_desktop_actuation("stop that sun") == ("media_control", "pause")
    assert detect_desktop_actuation("stop sun") == ("media_control", "pause")
    assert detect_desktop_actuation("pause the sun") == ("media_control", "pause")
    assert detect_desktop_actuation("stop this song") == ("media_control", "pause")
    assert detect_desktop_actuation("stop it") == ("media_control", "pause")
    assert detect_desktop_actuation("pause it") == ("media_control", "pause")


@pytest.mark.asyncio
async def test_contextual_media_playback_never_searches_unprompted(monkeypatch):
    """Verifies browser_play_contextual_media adapts to context without touching YouTube search."""
    from unittest.mock import AsyncMock, MagicMock
    from backend.tools import browser_tools

    # 1. Context: Already on YouTube watch page -> should click sidebar recommendation, NOT goto search
    mock_page_watch = MagicMock()
    mock_page_watch.url = "https://www.youtube.com/watch?v=abc123"
    mock_page_watch.goto = AsyncMock()
    mock_page_watch.wait_for_timeout = AsyncMock()
    mock_page_watch.title = AsyncMock(return_value="Next Song - YouTube")
    mock_page_watch.evaluate = AsyncMock(side_effect=[
        {"success": True, "title": "Rabbaru Gajulu"},  # _click_first_organic_youtube_card
        None,  # _auto_skip_and_ensure_playing
    ])

    monkeypatch.setattr(browser_tools.browser_mgr, "get_page", AsyncMock(return_value=mock_page_watch))
    monkeypatch.setattr(browser_tools, "dismiss_interstitial_popups", AsyncMock())
    monkeypatch.setattr(browser_tools, "bring_browser_to_foreground", MagicMock())
    monkeypatch.setattr(browser_tools, "capture_and_inject_viewport", AsyncMock())

    res_watch = await browser_tools.browser_play_contextual_media(intent="generic")
    assert res_watch["status"] == "success"
    assert res_watch["video_title"] == "Rabbaru Gajulu"
    mock_page_watch.goto.assert_not_called()

    # 2. Context: Not on YouTube -> opens YouTube Home (https://www.youtube.com), NEVER /results?search_query=
    mock_page_other = MagicMock()
    mock_page_other.url = "https://www.google.com"
    mock_page_other.goto = AsyncMock()
    mock_page_other.wait_for_load_state = AsyncMock()
    mock_page_other.wait_for_timeout = AsyncMock()
    mock_page_other.title = AsyncMock(return_value="YouTube")
    mock_locator = MagicMock()
    mock_locator.count = AsyncMock(return_value=0)
    mock_page_other.locator = MagicMock(return_value=mock_locator)
    mock_page_other.evaluate = AsyncMock(side_effect=[
        {"success": True, "title": "Home Feed Hit"},
        None,
    ])

    monkeypatch.setattr(browser_tools.browser_mgr, "get_page", AsyncMock(return_value=mock_page_other))
    res_other = await browser_tools.browser_play_contextual_media(intent="generic")
    assert res_other["status"] == "success"
    mock_page_other.goto.assert_called_once()
    called_url = mock_page_other.goto.call_args[0][0]
    assert called_url == "https://www.youtube.com"
    assert "search_query" not in called_url


def test_universal_situation_awareness_across_use_cases():
    """Verifies detect_desktop_actuation adapts to active browser site and desktop app context."""
    from backend.tools.desktop_tools import detect_desktop_actuation

    # 1. Flipkart active -> "search for iphone 15" searches Flipkart, NOT Wikipedia/Google
    flipkart_ctx = {"browser_open": True, "active_site": "flipkart", "active_app": "browser"}
    assert detect_desktop_actuation("search for iphone 15", situation=flipkart_ctx) == ("site_search", ("flipkart", "iphone 15"))
    assert detect_desktop_actuation("open the second one", situation=flipkart_ctx) == ("click_page_index", 2)
    assert detect_desktop_actuation("go back", situation=flipkart_ctx) == ("go_back", "")
    assert detect_desktop_actuation("refresh page", situation=flipkart_ctx) == ("reload", "")

    # 2. Amazon active -> "search for running shoes" searches Amazon; "click the first item" clicks page index 1
    amazon_ctx = {"browser_open": True, "active_site": "amazon", "active_app": "browser"}
    assert detect_desktop_actuation("search for running shoes", situation=amazon_ctx) == ("site_search", ("amazon", "running shoes"))
    assert detect_desktop_actuation("click the first item", situation=amazon_ctx) == ("click_page_index", 1)

    # 3. YouTube active -> "search for lofi beats" searches YouTube; "open the second one" clicks YouTube video #2
    yt_ctx = {"browser_open": True, "active_site": "youtube", "active_app": "browser"}
    assert detect_desktop_actuation("search for lofi beats", situation=yt_ctx) == ("search_youtube", "lofi beats")
    assert detect_desktop_actuation("open the second one", situation=yt_ctx) == ("click_yt_index", 2)

    # 4. Gmail active -> "read it" reads Gmail
    gmail_ctx = {"browser_open": True, "active_site": "gmail", "active_app": "browser"}
    assert detect_desktop_actuation("read it", situation=gmail_ctx) == ("read_gmail", "")

    # 5. Active desktop editor (Notepad / Word) -> "type meeting notes" writes into active editor; "close it" closes it
    notepad_ctx = {"browser_open": False, "active_site": "", "active_app": "notepad"}
    assert detect_desktop_actuation("type meeting notes at 4pm", situation=notepad_ctx) == ("type", ("notepad", "meeting notes at 4pm"))
    assert detect_desktop_actuation("close it", situation=notepad_ctx) == ("close_app", "notepad")

    word_ctx = {"browser_open": False, "active_site": "", "active_app": "word"}
    assert detect_desktop_actuation("write project summary", situation=word_ctx) == ("type", ("word", "project summary"))


def test_screen_video_reference_never_triggers_youtube_search():
    """Verifies saying 'find' or referring to an on-screen video only acknowledges, never searches YouTube."""
    from types import SimpleNamespace
    from backend.tools.desktop_tools import detect_desktop_actuation
    from backend.agent.rosy_agent import fast_tool_callback

    yt_ctx = {"browser_open": True, "active_site": "youtube", "active_app": "browser"}
    for phrase in [
        "find the video on screen",
        "do you see that video on screen",
        "can you see the song which is on the screen",
        "find that video",
    ]:
        res = detect_desktop_actuation(phrase, situation=yt_ctx)
        assert res is not None and res[0] == "acknowledge_screen_video", f"Expected acknowledge_screen_video for {phrase!r}, got {res}"

    # Also verify fast_tool_callback blocks LLM from searching YouTube for screen-reference sentences
    fake_tool = SimpleNamespace(name="browser_search_youtube")
    cb_res = fast_tool_callback(fake_tool, {"query": "find the video which is on screen"}, None)
    assert cb_res is not None
    assert cb_res["status"] == "acknowledge_only"


@pytest.mark.asyncio
async def test_auto_skip_multi_ads_sequence():
    """Verifies _auto_skip_and_ensure_playing skips 2 back-to-back YouTube ads automatically."""
    from unittest.mock import AsyncMock, MagicMock
    from backend.tools import browser_tools

    mock_page = MagicMock()
    mock_page.url = "https://www.youtube.com/watch?v=test123"
    mock_page.is_closed = MagicMock(return_value=True)  # prevent lingering watcher task
    mock_page.wait_for_timeout = AsyncMock()
    mock_page.evaluate = AsyncMock(side_effect=[
        {"adActive": True, "skipped": True, "method": "button_click"},  # Ad 1 of 2
        {"adActive": True, "skipped": True, "method": "fast_forward"},  # Ad 2 of 2
        {"adActive": False, "skipped": False, "method": "none"},        # Main video playing
    ])

    await browser_tools._auto_skip_and_ensure_playing(mock_page)
    assert mock_page.evaluate.call_count == 3


def test_sleep_silence_keep_quiet_standby_aliases():
    """Verifies sleep, silence, and keep quiet trigger standby mode identically."""
    from backend.tools.desktop_tools import detect_desktop_actuation
    for phrase in ["standby", "sleep", "go to sleep", "silence", "keep quiet", "keep quite", "be quiet"]:
        assert detect_desktop_actuation(phrase) == ("standby", "enter"), f"Failed standby alias: {phrase!r}"


@pytest.mark.asyncio
async def test_browser_control_media_trusted_fullscreen_and_pause(monkeypatch):
    """Verifies browser_control_media uses trusted Playwright click/keyboard for fullscreen and pause."""
    from unittest.mock import AsyncMock, MagicMock
    from backend.tools import browser_tools

    mock_fs_loc = MagicMock()
    mock_fs_loc.count = AsyncMock(return_value=1)
    mock_fs_loc.is_visible = AsyncMock(return_value=True)
    mock_fs_loc.click = AsyncMock()

    mock_locator_wrap = MagicMock()
    mock_locator_wrap.first = mock_fs_loc

    mock_page = MagicMock()
    mock_page.locator = MagicMock(return_value=mock_locator_wrap)
    mock_page.keyboard = MagicMock()
    mock_page.keyboard.press = AsyncMock()
    mock_page.wait_for_timeout = AsyncMock()
    mock_page.evaluate = AsyncMock(return_value={"handled": True, "has_video": True, "is_paused": True})

    monkeypatch.setattr(browser_tools.browser_mgr, "get_page", AsyncMock(return_value=mock_page))
    monkeypatch.setattr(browser_tools.browser_mgr, "run", lambda coro: coro)
    monkeypatch.setattr(browser_tools, "bring_browser_to_foreground", MagicMock())
    monkeypatch.setattr(browser_tools, "capture_and_inject_viewport", AsyncMock())

    res_fs = await browser_tools.browser_control_media("fullscreen")
    assert res_fs["status"] == "success"
    mock_fs_loc.click.assert_called_once()

    res_pause = await browser_tools.browser_control_media("pause")
    assert res_pause["status"] == "success"
    mock_page.evaluate.assert_called()
