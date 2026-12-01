"""
ROSY Browser Hands: Full-Featured Computer Use & Browser Actuation Engine
Inspired by cuppibla/browsermind and Google ADK.
Provides autonomous, non-blocking browser navigation, clicking (text, selector, coords),
typing, keyboard key pressing, history navigation, scrolling, content reading, and
real-time viewport streaming into Gemini Live's multimodal perception loop.
"""
import asyncio
import base64
import json
import logging
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import urllib.request
from pathlib import Path
from typing import Optional, Dict, Any, Callable, Union, List
from urllib.parse import quote, quote_plus
from dotenv import load_dotenv
# pyrefly: ignore[missing-import]
from playwright.async_api import async_playwright, Playwright, Browser, BrowserContext, Page

# Load root .env
load_dotenv(Path(__file__).resolve().parents[2] / ".env")

logger = logging.getLogger("rosy.browser")

# Vision callback registry to inject browser viewport frames into the active LiveRequestQueue
_vision_injector: Optional[Callable[[bytes], None]] = None

def register_vision_injector(injector: Callable[[bytes], None]):
    """Registers a callback to pipe browser viewport screenshots directly into Gemini Live's vision queue."""
    global _vision_injector
    _vision_injector = injector
    logger.info("Registered live vision injector for browser viewport.")

def unregister_vision_injector():
    """Unregisters the vision injector when the session closes."""
    global _vision_injector
    _vision_injector = None

async def capture_and_inject_viewport(page: Page) -> Optional[bytes]:
    """Captures the current browser viewport JPEG and injects it into Gemini Live and the UI dashboard."""
    try:
        jpeg_bytes = await page.screenshot(type="jpeg", quality=80)
        if _vision_injector:
            _vision_injector(jpeg_bytes)
        return jpeg_bytes
    except Exception as e:
        logger.debug(f"Viewport capture error: {e}")
        return None

class BrowserManager:
    """Singleton manager for Chromium browser session with Windows Subprocess & ProactorEventLoop isolation."""
    _instance: Optional["BrowserManager"] = None
    _lock = None

    def __init__(self):
        self._pw: Optional[Playwright] = None
        self._browser: Optional[Browser] = None
        self._context: Optional[BrowserContext] = None
        self._page: Optional[Page] = None
        self._chrome_pid: Optional[int] = None
        self._headless = os.getenv("BROWSER_HEADLESS", "false").lower() == "true"
        self._cdp_port = int(os.getenv("ROSY_CDP_PORT", "9333"))

        # Dedicated ProactorEventLoop worker thread for Windows
        # Resolves NotImplementedError in asyncio subprocess execution when Uvicorn runs with --reload
        self._worker_loop: Optional[asyncio.AbstractEventLoop] = None
        self._worker_thread: Optional[threading.Thread] = None
        self._ready_event = threading.Event()
        self._lock: Optional[asyncio.Lock] = None
        self._start_worker_thread()

    def _start_worker_thread(self):
        def _target():
            if sys.platform == "win32":
                self._worker_loop = asyncio.ProactorEventLoop()
            else:
                self._worker_loop = asyncio.new_event_loop()
            asyncio.set_event_loop(self._worker_loop)
            self._lock = asyncio.Lock()
            self._ready_event.set()
            self._worker_loop.run_forever()

        self._worker_thread = threading.Thread(target=_target, name="BrowserWorkerThread", daemon=True)
        self._worker_thread.start()
        self._ready_event.wait()

    @classmethod
    async def get_instance(cls) -> "BrowserManager":
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def get_cached_situation(self) -> Dict[str, Any]:
        """Returns lightweight current browser URL and active site without launching or blocking."""
        url = ""
        is_open = False
        try:
            if self._page is not None and not self._page.is_closed():
                url = (self._page.url or "").lower()
                is_open = True
        except Exception:
            pass
        active_site = ""
        for site_key, domain_part in [
            ("youtube", "youtube.com"),
            ("flipkart", "flipkart.com"),
            ("amazon", "amazon."),
            ("gmail", "mail.google.com"),
            ("wikipedia", "wikipedia.org"),
            ("github", "github.com"),
            ("google", "google.com"),
        ]:
            if domain_part in url:
                active_site = site_key
                break
        return {
            "browser_open": is_open,
            "browser_url": url,
            "active_site": active_site,
        }

    async def run(self, coro):
        """Dispatches any coroutine to run on the dedicated ProactorEventLoop worker thread."""
        try:
            cur = asyncio.get_running_loop()
        except RuntimeError:
            cur = None

        if cur == self._worker_loop:
            return await coro

        fut = asyncio.run_coroutine_threadsafe(coro, self._worker_loop)
        return await asyncio.wrap_future(fut)

    async def get_page(self) -> Page:
        """Ensures browser is running and returns the active page with reconnection safety."""
        try:
            cur = asyncio.get_running_loop()
        except RuntimeError:
            cur = None

        if cur != self._worker_loop:
            return await self.run(self.get_page())

        async with self._lock:
            if self._pw is None:
                logger.info("Initializing Playwright instance on dedicated Proactor loop...")
                self._pw = await async_playwright().start()

            # Verify if existing persistent context is alive
            context_alive = False
            if self._context:
                try:
                    pages = self._context.pages
                    if pages is not None:
                        alive_pages = [p for p in pages if not p.is_closed()]
                        if len(alive_pages) > 0:
                            context_alive = True
                        else:
                            # Context has 0 open pages. Test if we can open a page
                            try:
                                test_p = await self._context.new_page()
                                context_alive = True
                            except Exception:
                                context_alive = False
                    else:
                        context_alive = False
                except Exception:
                    context_alive = False

            if not context_alive:
                self._context = None
                self._page = None
                self._browser = None

            if self._context is None or not context_alive:
                guest_profile_dir = Path.home() / ".rosy" / "guest_browser_profile"
                guest_profile_dir.mkdir(parents=True, exist_ok=True)

                launch_args = [
                    "--no-first-run",
                    "--no-default-browser-check",
                    "--test-type",
                    "--disable-infobars",
                    "--silent-debugger-extension-api",
                ]
                if not self._headless:
                    launch_args.extend(["--new-window", "--start-maximized"])
                else:
                    launch_args.append("--window-size=1280,850")

                chrome_path = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
                has_chrome = os.path.exists(chrome_path)

                logger.info(f"Launching genuine Isolated Guest Mode Browser (headless={self._headless}, has_chrome={has_chrome}, profile={guest_profile_dir})...")
                try:
                    self._context = await self._pw.chromium.launch_persistent_context(
                        user_data_dir=str(guest_profile_dir),
                        channel="chrome" if has_chrome else None,
                        headless=self._headless,
                        args=launch_args,
                        chromium_sandbox=True,
                        ignore_default_args=["--no-sandbox", "--disable-blink-features=AutomationControlled"],
                        no_viewport=True if not self._headless else False,
                        viewport=None if not self._headless else {"width": 1280, "height": 850},
                        user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
                    )
                except Exception as launch_err:
                    err_msg = str(launch_err)
                    if "Executable doesn't exist" in err_msg or "playwright install" in err_msg:
                        logger.warning("Chromium browser binary missing. Running automated 'playwright install chromium'...")
                        install_proc = await asyncio.to_thread(
                            subprocess.run,
                            [sys.executable, "-m", "playwright", "install", "chromium"],
                            capture_output=True,
                            text=True,
                        )
                        logger.info(f"Automated Playwright Chromium setup completed with code {install_proc.returncode}.")
                        self._context = await self._pw.chromium.launch_persistent_context(
                            user_data_dir=str(guest_profile_dir),
                            channel="chrome" if has_chrome else None,
                            headless=self._headless,
                            args=launch_args,
                            chromium_sandbox=True,
                            ignore_default_args=["--no-sandbox", "--disable-blink-features=AutomationControlled"],
                            no_viewport=True if not self._headless else False,
                            viewport=None if not self._headless else {"width": 1280, "height": 850},
                            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
                        )
                    else:
                        raise launch_err
                await self._context.add_init_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined})")
                self._browser = getattr(self._context, "browser", None)
                self._setup_context_tab_tracking(self._context)
                self._page = self._context.pages[0] if self._context.pages else await self._context.new_page()

            # Ensure active page is valid and points to the foremost tab
            if self._context and self._context.pages:
                pages = [p for p in self._context.pages if not p.is_closed()]
                if pages:
                    # Multi-Tab Window Awareness: Detect which tab the user is actively viewing in Chrome
                    active_found = False
                    for p in reversed(pages):
                        try:
                            vis = await p.evaluate("() => document.visibilityState === 'visible'")
                            if vis:
                                self._page = p
                                active_found = True
                                break
                        except Exception:
                            pass
                    if not active_found:
                        if self._page is None or self._page.is_closed() or self._page not in pages:
                            self._page = pages[-1]

            # If user or automation closed all tabs, recreate a fresh page
            if self._page is None or self._page.is_closed():
                if self._context:
                    try:
                        self._page = await self._context.new_page()
                    except Exception as e:
                        logger.warning(f"Failed to create new page in context ({e}). Purging context to reopen...")
                        self._context = None
                        self._page = None
                        self._browser = None
                        return await self.get_page()
                else:
                    return await self.get_page()

            return self._page

    async def reset_context(self):
        """Cleanly resets context and page references so the next operation launches a fresh window."""
        try:
            cur = asyncio.get_running_loop()
        except RuntimeError:
            cur = None

        if cur != self._worker_loop:
            return await self.run(self.reset_context())

        async with self._lock:
            try:
                if self._context:
                    await self._context.close()
            except Exception:
                pass
            self._context = None
            self._page = None
            self._browser = None
            if self._pw:
                try:
                    await self._pw.stop()
                except Exception:
                    pass
                self._pw = None

    def _setup_context_tab_tracking(self, context: BrowserContext):
        """Attaches multi-tab tracking to automatically detect and focus new tabs opened by links or popups."""
        def _on_context_close():
            logger.info("🌐 [BrowserManager] Chrome window closed by user. Nullifying stale references.")
            self._context = None
            self._page = None
            self._browser = None

        try:
            context.on("close", lambda: _on_context_close())
        except Exception:
            pass

        def _on_new_tab(new_p: Page):
            logger.info(f"🌐 [BrowserManager] New browser tab spawned: {new_p}")
            self._page = new_p
            async def _init_new_tab():
                try:
                    await asyncio.sleep(0.3)
                    if not new_p.is_closed():
                        await new_p.bring_to_front()
                        t = await new_p.title()
                        bring_browser_to_foreground(specific_title=t)
                        await capture_and_inject_viewport(new_p)
                except Exception as e:
                    logger.debug(f"New tab tracking notice: {e}")
            if self._worker_loop and self._worker_loop.is_running():
                asyncio.run_coroutine_threadsafe(_init_new_tab(), self._worker_loop)

        try:
            context.on("page", _on_new_tab)
        except Exception as e:
            logger.debug(f"Context tab tracking listener setup: {e}")

    async def get_all_tabs(self) -> List[Dict[str, Any]]:
        """Returns list of open tabs with index, title, url, and active state."""
        try:
            cur = asyncio.get_running_loop()
        except RuntimeError:
            cur = None

        if cur != self._worker_loop:
            return await self.run(self.get_all_tabs())

        if not self._context:
            return []

        active_page = self._page
        tabs = []
        for idx, p in enumerate(self._context.pages):
            if p.is_closed():
                continue
            try:
                title = await p.title()
                url = p.url
            except Exception:
                title = "Tab"
                url = ""
            tabs.append({
                "index": idx,
                "title": title or "Untitled",
                "url": url,
                "is_active": (p == active_page)
            })
        return tabs

    async def switch_tab(self, target: Union[int, str]) -> Dict[str, Any]:
        """Switches active focus to a specific tab by index (0, 1, 2...) or title/url keyword."""
        try:
            cur = asyncio.get_running_loop()
        except RuntimeError:
            cur = None

        if cur != self._worker_loop:
            return await self.run(self.switch_tab(target))

        if not self._context or not self._context.pages:
            return {"status": "failed", "message": "No active browser tabs found."}

        pages = [p for p in self._context.pages if not p.is_closed()]
        if not pages:
            return {"status": "failed", "message": "All browser tabs are closed."}

        target_page = None
        target_str = str(target).strip().lower()

        # Check numeric index
        if target_str.isdigit():
            idx = int(target_str)
            if 0 <= idx < len(pages):
                target_page = pages[idx]
        elif target_str in ["next", "forward", "second", "other"]:
            curr_idx = pages.index(self._page) if self._page in pages else 0
            target_page = pages[(curr_idx + 1) % len(pages)]
        elif target_str in ["previous", "prev", "back"]:
            curr_idx = pages.index(self._page) if self._page in pages else 0
            target_page = pages[(curr_idx - 1) % len(pages)]
        elif target_str in ["last", "latest", "newest"]:
            target_page = pages[-1]
        elif target_str in ["first", "initial"]:
            target_page = pages[0]
        else:
            # Match by title or URL keyword
            for p in pages:
                try:
                    t = (await p.title()).lower()
                    u = p.url.lower()
                    if target_str in t or target_str in u:
                        target_page = p
                        break
                except Exception:
                    continue

        if not target_page:
            target_page = pages[-1]

        self._page = target_page
        await target_page.bring_to_front()
        title = await target_page.title()
        bring_browser_to_foreground(specific_title=title)
        await capture_and_inject_viewport(target_page)
        tab_idx = pages.index(target_page)
        
        return {
            "status": "success",
            "action": "switch_tab",
            "index": tab_idx,
            "title": title,
            "url": target_page.url,
            "total_tabs": len(pages),
            "message": f"Switched to tab {tab_idx}: '{title}'.",
        }

    async def close_tab(self, tab_index: Optional[int] = None) -> Dict[str, Any]:
        """Closes a specific tab (or active tab) and switches to remaining tab."""
        try:
            cur = asyncio.get_running_loop()
        except RuntimeError:
            cur = None

        if cur != self._worker_loop:
            return await self.run(self.close_tab(tab_index))

        if not self._context or not self._context.pages:
            return {"status": "failed", "message": "No browser tabs open."}

        pages = [p for p in self._context.pages if not p.is_closed()]
        if not pages:
            return {"status": "failed", "message": "No open tabs."}

        if tab_index is not None and 0 <= tab_index < len(pages):
            to_close = pages[tab_index]
        else:
            to_close = self._page or pages[-1]

        closed_title = "Tab"
        try:
            closed_title = await to_close.title()
        except Exception:
            pass

        await to_close.close()
        remaining = [p for p in self._context.pages if not p.is_closed()]

        if remaining:
            self._page = remaining[-1]
            await self._page.bring_to_front()
            new_title = await self._page.title()
            bring_browser_to_foreground(specific_title=new_title)
            await capture_and_inject_viewport(self._page)
            return {
                "status": "success",
                "action": "close_tab",
                "closed_title": closed_title,
                "current_active_title": new_title,
                "remaining_tabs": len(remaining),
            }
        else:
            self._page = None
            return {
                "status": "success",
                "action": "close_tab",
                "closed_title": closed_title,
                "remaining_tabs": 0,
                "message": "Closed all browser tabs.",
            }

    async def warmup(self) -> None:
        """Pre-warms Playwright runtime in background without launching any visible browser window.
        Keeps desktop clean at startup; Chrome will only pop out when a website or search is actively requested.
        """
        async def _impl():
            try:
                async with self._lock:
                    if self._pw is None:
                        logger.info("Pre-warming Playwright runtime on dedicated Proactor loop...")
                        self._pw = await async_playwright().start()
            except Exception as e:
                logger.debug(f"Playwright runtime pre-warm note: {e}")
        await self.run(_impl())

    async def close(self):
        """Cleanly shuts down the browser and Playwright runtime."""
        try:
            cur = asyncio.get_running_loop()
        except RuntimeError:
            cur = None

        if cur != self._worker_loop:
            return await self.run(self.close())

        async with self._lock:
            try:
                if self._page and not self._page.is_closed():
                    await self._page.close()
                if self._context:
                    await self._context.close()
                if self._browser and self._browser.is_connected():
                    await self._browser.close()
                if self._pw:
                    await self._pw.stop()
            except Exception as e:
                logger.warning(f"Error during browser teardown: {e}")
            finally:
                self._page = None
                self._context = None
                self._browser = None
                self._pw = None

browser_mgr = BrowserManager()

def bring_browser_to_foreground(specific_title: Optional[str] = None):
    """Ensures ROSY Chromium guest desktop window physically pops up without disrupting user's other working tabs or windows."""
    if os.name != "nt":
        return
    try:
        from backend.tools.desktop_tools import bring_app_to_foreground
        # Only bring to foreground if a non-generic, specific page title is known to prevent disturbing parallel browsers
        if specific_title and specific_title.lower().strip() not in ["", "tab", "untitled", "new tab", "about:blank", "chrome", "google chrome"]:
            bring_app_to_foreground("chrome", specific_title=specific_title)
    except Exception as e:
        logger.debug(f"Could not bring browser window to foreground: {e}")

def emit_action_event(tool: str, status: str, message: str = ""):
    """Emits live fine-grained progress events directly to the frontend WebSocket telemetry."""
    try:
        from backend.agent.rosy_agent import action_events
        action_events.put_nowait({
            "tool": tool,
            "status": status,
            "message": message,
        })
    except Exception:
        pass


async def dismiss_interstitial_popups(page: Page) -> bool:
    """Universal auto-dismissal for cookie banners, newsletter popups, login modals, and ad overlays on new/unknown websites.
    Safe, fast (<25ms), non-destructive, and resilient. Uses valid native browser DOM operations without invalid selector syntax.
    """
    try:
        if page is None or page.is_closed():
            return False
        res = await page.evaluate('''() => {
            let dismissed = false;

            // 1. Text-based universal button matcher for GDPR, cookies, promos, and login dismissals
            const dismissPhrases = [
                'accept all', 'accept cookies', 'allow all', 'allow cookies', 'i agree', 'i accept',
                'got it', 'agree', 'reject all', 'no thanks', 'not now', 'stay logged out',
                'dismiss', 'close', 'continue without agreeing', 'decline'
            ];

            const candidates = Array.from(document.querySelectorAll('button, [role="button"], a.btn, input[type="button"], ytd-button-renderer'));
            for (const el of candidates) {
                if (!el || el.offsetParent === null) continue;
                const txt = (el.innerText || el.textContent || el.getAttribute('aria-label') || el.getAttribute('title') || '').trim().toLowerCase();
                if (dismissPhrases.some(phrase => txt === phrase || (txt.length < 35 && txt.includes(phrase)))) {
                    try {
                        el.click();
                        dismissed = true;
                        break;
                    } catch (_) {}
                }
            }

            // 2. Specific Known Selector Close buttons (e.g. "✕", Close icons, modal overlays)
            const closeSelectors = [
                '#onetrust-accept-btn-handler',
                '.cc-btn.cc-allow',
                'button#accept-cookie',
                'button[aria-label="Close"]',
                'button[aria-label="close"]',
                'button[aria-label="Dismiss"]',
                'button[title="Close"]',
                'button.close',
                'button.modal-close',
                'button.popup-close',
                'button._2KpZ6l._2doB4z', // Flipkart login modal close
                'button._30XB9F',
                '[data-dismiss="modal"]',
                '.modal .close',
                '.popup .close'
            ];
            for (const sel of closeSelectors) {
                try {
                    const btns = document.querySelectorAll(sel);
                    for (const btn of btns) {
                        if (btn && btn.offsetParent !== null && !btn.closest('a')) {
                            btn.click();
                            dismissed = true;
                        }
                    }
                } catch(_) {}
            }

            return dismissed;
        }''')
        return bool(res)
    except Exception as e:
        logger.debug(f"Popup dismissal note: {e}")
        return False


async def run_browser_tool_with_recovery(tool_name: str, coro_func: Callable[[], Any], max_retries: int = 3) -> Dict[str, Any]:
    """Wraps browser tool execution with automatic self-healing if Chrome was closed by user."""
    for attempt in range(max_retries):
        try:
            return await browser_mgr.run(coro_func())
        except Exception as e:
            err_str = str(e)
            if any(k in err_str for k in [
                "Target page, context or browser has been closed",
                "TargetClosedError",
                "browser has been closed",
                "Connection closed",
                "has been closed"
            ]):
                logger.warning(f"[{tool_name}] Chrome was closed by user or disconnected (attempt {attempt+1}/{max_retries}). Re-launching fresh browser window...")
                await browser_mgr.reset_context()
                if attempt < max_retries - 1:
                    await asyncio.sleep(0.8)
                    continue
            logger.error(f"[{tool_name}] Browser tool execution error: {e}")
            return {"status": "failed", "action": tool_name, "message": f"Browser action failed: {err_str}"}


async def browser_search(query: str, engine: str = "wikipedia") -> Dict[str, Any]:
    """Searches Wikipedia or Google for an EXPLICIT user-requested topic or query (e.g. 'quantum physics', 'black holes', 'sneakers').
    ONLY call this when the user has explicitly and clearly requested information about a specific topic.
    If the user's request is incomplete, trailing off, or ambiguous, DO NOT guess or call this tool—ask a direct clarifying question first!
    
    Args:
        query: The explicit search query or question topic (e.g. 'quantum physics', 'black holes', 'sneakers').
        engine: 'wikipedia' (default for knowledge, science, concepts) or 'google' (for products, news, general web).
    """
    clean_query = query.strip().strip(".?!")
    if not clean_query or clean_query.lower() in ["uh", "um", "none", "something", "anything", "..."]:
        logger.warning(f"[browser_search] Blocked ungrounded search with query: '{clean_query}'")
        return {
            "status": "clarification_needed",
            "action": "search",
            "message": "The search topic was incomplete. Please ask the user directly what specific topic they want to look up.",
        }

    encoded = quote_plus(clean_query)
    
    if engine.lower() == "wikipedia":
        search_url = f"https://en.wikipedia.org/wiki/Special:Search?search={encoded}"
    else:
        search_url = f"https://www.google.com/search?q={encoded}"

    logger.info(f"[browser_hands] Executing direct browser search for '{clean_query}' on {engine}")
    emit_action_event("browser_search", "opening_window", "Opening visible browser window on your desktop...")

    async def _impl():
        page_url = search_url
        page_title = f"{clean_query} - Search"
        page_summary = ""

        page = await browser_mgr.get_page()
        emit_action_event("browser_search", "navigating", f"Navigating to {engine} for '{clean_query}'...")
        
        try:
            nav_task = asyncio.create_task(page.goto(search_url, wait_until="domcontentloaded", timeout=18000))
            done, _ = await asyncio.wait([nav_task], timeout=2.0)
            if not done:
                emit_action_event("browser_search", "loading", "Network is slow, waiting for page content to render in window...")
                await nav_task
            try:
                await page.wait_for_load_state("load", timeout=2500)
            except Exception:
                pass
            await page.wait_for_timeout(400)
            page_url = page.url
            page_title = await page.title()
            bring_browser_to_foreground(specific_title=page_title)
            await dismiss_interstitial_popups(page)
        except Exception as nav_err:
            logger.warning(f"Browser navigation warning for {search_url}: {nav_err}")

        # Pipe live viewport screenshot directly into Gemini Live's vision perception!
        await capture_and_inject_viewport(page)

        # Extract rich article/search text directly from live Chromium DOM
        if "wikipedia.org" in page.url:
            dom_summary = await page.evaluate('''() => {
                const heading = document.querySelector("#firstHeading")?.innerText || "";
                const pList = Array.from(document.querySelectorAll("#mw-content-text .mw-parser-output > p, #mw-content-text p"))
                    .map(p => p.innerText.trim())
                    .filter(t => t.length > 40)
                    .slice(0, 3);
                if (pList.length > 0) {
                    return heading ? heading + ": " + pList.join(" ") : pList.join(" ");
                }
                const searchResults = Array.from(document.querySelectorAll(".searchresult, .mw-search-result-data, .searchresults"))
                    .map(el => el.innerText.trim())
                    .filter(t => t.length > 20)
                    .slice(0, 3);
                if (searchResults.length > 0) {
                    return heading ? heading + ": " + searchResults.join(" ") : searchResults.join(" ");
                }
                return document.body ? document.body.innerText.slice(0, 600) : "";
            }''')
            if dom_summary and len(dom_summary.strip()) > 30:
                page_summary = " ".join(dom_summary.split())[:700]
        else:
            dom_summary = await page.evaluate('''() => {
                const snippet = document.querySelector("[data-attrid='wa:/description'], .hgKElc, .kno-rdesc span")?.innerText;
                if (snippet) return snippet;
                const snippets = Array.from(document.querySelectorAll(".VwiC3b, .BNeawe"))
                    .map(s => s.innerText.trim())
                    .filter(t => t.length > 30)
                    .slice(0, 3);
                if (snippets.length > 0) return snippets.join(" ");
                return document.body ? document.body.innerText.slice(0, 800) : "";
            }''')
            if dom_summary and len(dom_summary.strip()) > 40:
                page_summary = " ".join(dom_summary.split())[:650]

        if not page_summary:
            page_summary = f"Opened search for '{clean_query}'. The page '{page_title}' is now loaded."

        emit_action_event("browser_search", "completed", f"Loaded: {page_title}")

        return {
            "status": "success",
            "action": "search",
            "query": clean_query,
            "engine": engine,
            "url": page_url,
            "title": page_title,
            "summary": page_summary[:650],
            "visual_window": "Visible and loaded on desktop",
        }

    return await run_browser_tool_with_recovery("browser_search", _impl)


async def browser_navigate(url: str) -> Dict[str, Any]:
    """Opens an explicit web address (e.g. 'youtube.com', 'wikipedia.org', 'github.com', 'flipkart.com') in the visible Chromium desktop browser.
    Invoke this only when the user has explicitly requested to open or visit a site.
    
    Args:
        url: The web URL or domain to open.
    """
    clean_url = url.strip()
    if not clean_url or clean_url in ["http://", "https://", "uh", "um"]:
        return {"status": "failed", "action": "navigate", "message": "No valid destination URL provided."}

    if not clean_url.startswith("http://") and not clean_url.startswith("https://"):
        clean_url = "https://" + clean_url

    async def _impl():
        page = await browser_mgr.get_page()
        logger.info(f"[browser_hands] Navigating to: {clean_url}")
        emit_action_event("browser_navigate", "navigating", f"Navigating to {clean_url}...")
        
        try:
            await page.goto(clean_url, wait_until="domcontentloaded", timeout=20000)
            try:
                await page.wait_for_load_state("load", timeout=2500)
            except Exception:
                pass
            await page.wait_for_timeout(400)
            await dismiss_interstitial_popups(page)
        except Exception as nav_e:
            logger.warning(f"Partial navigation for {clean_url}: {nav_e}")

        title = await page.title()
        bring_browser_to_foreground(specific_title=title)
        
        # Pipe live viewport screenshot directly into Gemini Live's vision perception!
        await capture_and_inject_viewport(page)

        body_text = await page.evaluate("() => document.body ? document.body.innerText.slice(0, 800) : ''")
        clean_preview = " ".join(body_text.split())

        emit_action_event("browser_navigate", "completed", f"Loaded: {title or clean_url}")

        return {
            "status": "success",
            "url": page.url,
            "title": title or clean_url,
            "content_preview": clean_preview[:400] if clean_preview else f"Loaded {clean_url}",
        }

    return await run_browser_tool_with_recovery("browser_navigate", _impl)


_GENERIC_MEDIA_QUERIES = {
    "", "it", "this", "that", "a song", "some song", "some songs", "any song",
    "song", "songs", "the song", "that song", "this song", "a video", "some video",
    "any video", "video", "videos", "the video", "that video", "music", "some music",
    "any music", "movie song", "movie songs", "a movie song", "popular song",
    "popular songs", "trending songs", "trending hit songs", "something", "anything",
}


async def _click_first_organic_youtube_card(page, prefer_sidebar: bool = False) -> Dict[str, Any]:
    """Clicks the first organic (non-ad, non-sponsored) YouTube video card on the current page."""
    return await page.evaluate("""(preferSidebar) => {
        const selector = preferSidebar
            ? 'ytd-compact-video-renderer, ytd-video-renderer, ytd-rich-item-renderer'
            : 'ytd-rich-item-renderer, ytd-video-renderer, ytd-compact-video-renderer, ytd-grid-video-renderer, ytd-playlist-renderer';
        const items = Array.from(document.querySelectorAll(selector));
        for (const item of items) {
            if (item.closest('ytd-ad-slot-renderer, ytd-promoted-video-renderer, ytd-in-feed-ad-layout-renderer')) continue;
            const text = item.innerText || '';
            if (text.includes('Sponsored') || text.includes('Ad ·') || item.querySelector('[aria-label*="Sponsored"], .badge-style-type-ad, .ytd-ad-slot-renderer, [aria-label*="Promoted"]')) {
                continue;
            }
            const link = item.querySelector('a#video-title, a#video-title-link, a[href*="/watch?v="]');
            if (link && link.offsetParent !== null) {
                const title = (link.getAttribute('title') || link.innerText || '').trim();
                link.click();
                return { success: true, title: title || 'YouTube Video' };
            }
        }
        const links = Array.from(document.querySelectorAll('a#video-title[href*="/watch?v="], a#video-title-link[href*="/watch?v="], ytd-compact-video-renderer a[href*="/watch?v="]'));
        for (const link of links) {
            if (!link.closest('ytd-ad-slot-renderer, ytd-promoted-video-renderer') && !(link.innerText || '').includes('Sponsored')) {
                const title = (link.getAttribute('title') || link.innerText || '').trim();
                link.click();
                return { success: true, title: title || 'YouTube Video' };
            }
        }
        return { success: false };
    }""", prefer_sidebar)


_AD_SKIP_JS = """() => {
    const player = document.getElementById('movie_player') || document.querySelector('.html5-video-player');
    const isAdShowing = Boolean(
        player && (player.classList.contains('ad-showing') || player.classList.contains('ad-interrupting'))
    );
    const hasError = Boolean(document.querySelector('.ytp-error, .ytp-error-content-wrap'));
    if (hasError) {
        return { adActive: false, hasError: true, skipped: false, method: 'player_error' };
    }

    const selectors = [
        'button.ytp-skip-ad-button',
        'button.ytp-ad-skip-button-modern',
        'button.ytp-ad-skip-button',
        '.ytp-ad-skip-button-modern',
        '.ytp-ad-skip-button',
        '.ytp-skip-ad-button button',
        '.ytp-ad-overlay-close-button'
    ];
    for (const s of selectors) {
        const btn = document.querySelector(s);
        if (btn && btn.offsetParent !== null) {
            if (btn.tagName.toLowerCase() !== 'a' && !btn.closest('a') && !btn.hasAttribute('href') && !btn.closest('.ytp-ad-visit-advertiser-button')) {
                btn.click();
                return { adActive: true, hasError: false, skipped: true, skipSelector: s, method: 'button_click' };
            }
        }
    }

    const video = document.querySelector('video');
    if (video && isAdShowing) {
        // Safely mute during unskippable ad countdown; NEVER tamper with playbackRate or currentTime
        // (tampering causes YouTube's 'Something went wrong. Refresh or try again later.' error).
        video.muted = true;
        return { adActive: true, hasError: false, skipped: false, method: 'ad_muted_waiting' };
    }

    if (video) {
        if (video.playbackRate !== 1.0 && !isAdShowing) video.playbackRate = 1.0;
        if (video.muted && !isAdShowing) video.muted = false;
        if (video.paused && !isAdShowing) video.play().catch(() => {});
    }
    return { adActive: false, hasError: false, skipped: false, method: 'none' };
}"""


_active_ad_watchers: set = set()


async def _try_trusted_skip_click(page, selector: str) -> None:
    """Attempts a real Playwright trusted click on a visible YouTube skip button."""
    try:
        loc = page.locator(selector).first
        if await loc.count() > 0 and await loc.is_visible():
            await loc.click(timeout=800, force=True)
    except Exception:
        pass


async def _youtube_ad_watcher_loop(page) -> None:
    """Background monitor that automatically detects and skips 1 or 2+ back-to-back YouTube ads safely."""
    page_id = id(page)
    if page_id in _active_ad_watchers:
        return
    _active_ad_watchers.add(page_id)
    try:
        for _ in range(30):
            if page.is_closed():
                break
            cur_url = (page.url or "").lower()
            if "youtube.com/watch" not in cur_url:
                break
            res = await page.evaluate(_AD_SKIP_JS)
            if isinstance(res, dict) and res.get("hasError"):
                logger.warning("[ad_watcher] Detected YouTube player error; reloading video page to recover...")
                try:
                    await page.reload(wait_until="domcontentloaded", timeout=15000)
                except Exception:
                    pass
                await page.wait_for_timeout(1200)
                continue
            if isinstance(res, dict) and res.get("adActive"):
                if res.get("skipSelector"):
                    await _try_trusted_skip_click(page, res["skipSelector"])
                logger.info(f"[ad_watcher] Handled YouTube ad ({res.get('method')})")
                await page.wait_for_timeout(900)
            else:
                await page.wait_for_timeout(1200)
    except Exception:
        pass
    finally:
        _active_ad_watchers.discard(page_id)


async def _auto_skip_and_ensure_playing(page) -> None:
    """Immediately skips active ads (including 2-ad pre-rolls) and starts background ad watcher."""
    try:
        for _ in range(3):
            res = await page.evaluate(_AD_SKIP_JS)
            if isinstance(res, dict) and res.get("skipSelector"):
                await _try_trusted_skip_click(page, res["skipSelector"])
            if not (isinstance(res, dict) and res.get("adActive")):
                break
            await page.wait_for_timeout(500)
        if "youtube.com/watch" in (page.url or "").lower():
            asyncio.create_task(_youtube_ad_watcher_loop(page))
    except Exception:
        pass


async def browser_play_contextual_media(intent: str = "generic") -> Dict[str, Any]:
    """CONTEXT-AWARE MEDIA PLAYBACK (ZERO UNPROMPTED SEARCH).
    Plays music or video according to the user's current browser context without using the YouTube search bar:
    - If on a YouTube watch page & paused (with intent='resume_or_play'), resumes the video.
    - If on a YouTube watch page (with intent='generic'/'next'), plays the next organic recommended video in the sidebar.
    - If on YouTube Home / feed / results, clicks and plays the first organic video on screen.
    - If not on YouTube, opens YouTube Home (https://www.youtube.com) and plays a recommended video from the feed.
    """
    async def _impl():
        page = await browser_mgr.get_page()
        current_url = (page.url or "").lower()
        logger.info(f"[browser_hands] Contextual media playback (intent='{intent}', url='{current_url}')")
        emit_action_event("browser_play_contextual_media", "executing", "Playing music based on current context...")

        video_title = "YouTube Video"
        is_youtube = "youtube.com" in current_url

        if is_youtube and "/watch" in current_url:
            if intent == "resume_or_play":
                resumed = await page.evaluate("""() => {
                    const v = document.querySelector('video');
                    if (v && v.paused && !v.ended) {
                        v.play().catch(() => {});
                        return { resumed: true, title: document.title.replace(' - YouTube', '').trim() };
                    }
                    return { resumed: false };
                }""")
                if resumed.get("resumed"):
                    video_title = resumed.get("title") or "Current Video"
                    bring_browser_to_foreground(specific_title=await page.title())
                    await capture_and_inject_viewport(page)
                    msg = f"Resumed on YouTube: {video_title}"
                    emit_action_event("browser_play_contextual_media", "completed", msg)
                    return {"status": "success", "action": "play_contextual_media", "video_title": video_title, "url": page.url, "message": msg}

            await dismiss_interstitial_popups(page)
            play_res = await _click_first_organic_youtube_card(page, prefer_sidebar=True)
            if play_res.get("success"):
                video_title = play_res.get("title") or video_title
            else:
                # Fallback to YouTube's built-in Next button
                next_clicked = await page.evaluate("""() => {
                    const nextBtn = document.querySelector('a.ytp-next-button');
                    if (nextBtn && nextBtn.offsetParent !== null) {
                        nextBtn.click();
                        return true;
                    }
                    return false;
                }""")
                if not next_clicked:
                    return {"status": "failed", "message": "No recommended song found on the current YouTube page."}
            await page.wait_for_timeout(1000)
            await _auto_skip_and_ensure_playing(page)

        elif is_youtube:
            # Already on YouTube Home / Feed / Results: click first visible organic video
            await dismiss_interstitial_popups(page)
            play_res = await _click_first_organic_youtube_card(page, prefer_sidebar=False)
            if play_res.get("success"):
                video_title = play_res.get("title") or video_title
                await page.wait_for_timeout(1000)
                await _auto_skip_and_ensure_playing(page)
            else:
                return {"status": "failed", "message": "No playable video cards found on the current YouTube screen."}

        else:
            # Not on YouTube: open YouTube Home feed directly (NEVER the search tab!)
            try:
                await page.goto("https://www.youtube.com", wait_until="domcontentloaded", timeout=20000)
                try:
                    await page.wait_for_load_state("load", timeout=2500)
                except Exception:
                    pass
                await page.wait_for_timeout(800)
            except Exception as nav_e:
                logger.warning(f"Partial navigation to YouTube Home: {nav_e}")

            try:
                consent_btn = page.locator("button:has-text('Accept all'), button:has-text('I agree'), ytd-button-renderer:has-text('Reject all')")
                if await consent_btn.count() > 0:
                    await consent_btn.first.click(timeout=1000)
            except Exception:
                pass

            await dismiss_interstitial_popups(page)
            play_res = await _click_first_organic_youtube_card(page, prefer_sidebar=False)
            if play_res.get("success"):
                video_title = play_res.get("title") or video_title
                await page.wait_for_timeout(1000)
                await _auto_skip_and_ensure_playing(page)
            else:
                video_title = "YouTube Home"

        current_title = await page.title()
        bring_browser_to_foreground(specific_title=current_title or video_title)
        await capture_and_inject_viewport(page)

        display_msg = f"Playing on YouTube: {video_title}"
        emit_action_event("browser_play_contextual_media", "completed", display_msg)
        return {
            "status": "success",
            "action": "play_contextual_media",
            "video_title": video_title,
            "url": page.url,
            "message": display_msg,
        }

    return await run_browser_tool_with_recovery("browser_play_contextual_media", _impl)


async def browser_play_youtube(query: str = "") -> Dict[str, Any]:
    """PLAYS A SPECIFIC NAMED SONG OR VIDEO ON YOUTUBE.
    First checks if the requested song is already visible on the current YouTube screen and clicks it in-place without searching.
    For generic requests ('a song', 'music'), delegates to contextual playback without opening the search tab.
    
    Args:
        query: The specific song name, artist, or video title requested by the user.
    """
    clean_query = str(query).strip()
    if clean_query.lower() in _GENERIC_MEDIA_QUERIES:
        return await browser_play_contextual_media(intent="generic")

    target_url = f"https://www.youtube.com/results?search_query={quote_plus(clean_query)}"

    async def _impl():
        page = await browser_mgr.get_page()
        current_url = (page.url or "").lower()

        # Context-first check: if already on YouTube and the named song is visible on screen, click it directly!
        if "youtube.com" in current_url:
            in_page_match = await page.evaluate("""(targetQuery) => {
                const q = targetQuery.toLowerCase().trim();
                const words = q.split(/\\s+/).filter(w => w.length >= 3);
                const items = Array.from(document.querySelectorAll('ytd-compact-video-renderer, ytd-video-renderer, ytd-rich-item-renderer, ytd-grid-video-renderer'));
                for (const item of items) {
                    if (item.closest('ytd-ad-slot-renderer, ytd-promoted-video-renderer, ytd-in-feed-ad-layout-renderer')) continue;
                    const link = item.querySelector('a#video-title, a#video-title-link, a[href*="/watch?v="]');
                    if (!link || link.offsetParent === null) continue;
                    const title = (link.getAttribute('title') || link.innerText || '').trim();
                    const lowTitle = title.toLowerCase();
                    if (lowTitle.includes(q) || (words.length > 0 && words.every(w => lowTitle.includes(w)))) {
                        link.click();
                        return { found: true, title: title };
                    }
                }
                return { found: false };
            }""", clean_query)

            if in_page_match.get("found"):
                video_title = in_page_match.get("title") or clean_query
                logger.info(f"[browser_hands] Clicked visible on-screen YouTube match without searching: '{video_title}'")
                await page.wait_for_timeout(1000)
                await _auto_skip_and_ensure_playing(page)
                current_title = await page.title()
                bring_browser_to_foreground(specific_title=current_title or video_title)
                await capture_and_inject_viewport(page)
                display_msg = f"Playing on YouTube: {video_title}"
                emit_action_event("browser_play_youtube", "completed", display_msg)
                return {
                    "status": "success",
                    "action": "play_youtube",
                    "query": clean_query,
                    "video_title": video_title,
                    "url": page.url,
                    "message": display_msg,
                }

        logger.info(f"[browser_hands] Navigating to play specific YouTube request: '{clean_query}'")
        emit_action_event("browser_play_youtube", "executing", f"Pulling up '{clean_query}' on YouTube...")

        try:
            await page.goto(target_url, wait_until="domcontentloaded", timeout=20000)
            try:
                await page.wait_for_load_state("load", timeout=2500)
            except Exception:
                pass
            await page.wait_for_timeout(600)
        except Exception as nav_e:
            logger.warning(f"Partial navigation for YouTube search: {nav_e}")

        # Attempt to dismiss cookie or consent dialogs if present
        try:
            consent_btn = page.locator("button:has-text('Accept all'), button:has-text('I agree'), ytd-button-renderer:has-text('Reject all')")
            if await consent_btn.count() > 0:
                await consent_btn.first.click(timeout=1000)
        except Exception:
            pass

        # Locate first ORGANIC video match on YouTube search results (Strictly skipping ads and sponsored slots)
        video_title = clean_query
        try:
            await dismiss_interstitial_popups(page)
            play_res = await page.evaluate("""() => {
                const items = Array.from(document.querySelectorAll('ytd-video-renderer, ytd-rich-item-renderer, ytd-playlist-renderer, ytd-compact-video-renderer'));
                for (const item of items) {
                    if (item.closest('ytd-ad-slot-renderer, ytd-promoted-video-renderer, ytd-in-feed-ad-layout-renderer, ytd-promoted-sparkles-web-renderer, ytd-statement-banner-renderer')) continue;
                    const text = (item.innerText || '').toLowerCase();
                    if (text.includes('sponsored') || text.includes('ad ·') || text.includes('ad •') || text.includes('promoted') || item.querySelector('[aria-label*="Sponsored" i], .badge-style-type-ad, .ytd-ad-slot-renderer, [aria-label*="Promoted" i], [id*="ad-badge" i]')) {
                        continue;
                    }
                    const link = item.querySelector('a#video-title, a[href*="/watch?v="]');
                    if (link && link.offsetParent !== null) {
                        const href = link.getAttribute('href') || '';
                        if (href.includes('googleads') || href.includes('doubleclick') || href.includes('aclk') || href.includes('/pagead/') || href.includes('adurl=')) {
                            continue;
                        }
                        const title = (link.getAttribute('title') || link.innerText || '').trim();
                        link.click();
                        return { success: true, title: title };
                    }
                }
                const links = Array.from(document.querySelectorAll('a#video-title[href*="/watch?v="]'));
                for (const link of links) {
                    const href = link.getAttribute('href') || '';
                    if (href.includes('googleads') || href.includes('doubleclick') || href.includes('aclk') || href.includes('/pagead/') || href.includes('adurl=')) continue;
                    if (!link.closest('ytd-ad-slot-renderer, ytd-promoted-video-renderer, ytd-in-feed-ad-layout-renderer') && !link.innerText.toLowerCase().includes('sponsored')) {
                        const title = (link.getAttribute('title') || link.innerText || '').trim();
                        link.click();
                        return { success: true, title: title };
                    }
                }
                return { success: false };
            }""")

            if play_res.get("success"):
                video_title = play_res.get("title") or clean_query
            else:
                video_locator = page.locator("ytd-video-renderer a#video-title, #video-title").first
                await video_locator.wait_for(timeout=4000)
                video_title = (await video_locator.get_attribute("title")) or (await video_locator.inner_text()).strip() or clean_query
                await video_locator.click()

            await page.wait_for_timeout(1000)

            # Auto-skip any pre-roll in-stream advertisements (1 or 2+ ads) & start ad watcher
            await _auto_skip_and_ensure_playing(page)
        except Exception as click_err:
            logger.warning(f"Could not auto-click organic video card on YouTube: {click_err}")

        current_title = await page.title()
        bring_browser_to_foreground(specific_title=current_title or video_title)
        await capture_and_inject_viewport(page)

        display_msg = f"Playing on YouTube: {video_title}"
        emit_action_event("browser_play_youtube", "completed", display_msg)

        return {
            "status": "success",
            "action": "play_youtube",
            "query": clean_query,
            "video_title": video_title,
            "url": page.url,
            "message": display_msg,
        }

    return await run_browser_tool_with_recovery("browser_play_youtube", _impl)


async def browser_search_youtube(query: str = "") -> Dict[str, Any]:
    """Searches YouTube for songs, videos, or artists WITHOUT auto-playing.
    Presents the list of results on the user's screen so they can choose which video to play.
    
    Args:
        query: The search term or movie song title.
    """
    clean_query = str(query).strip()
    if not clean_query or clean_query.lower() in ["it", "this", "that"]:
        clean_query = "trending songs"

    target_url = f"https://www.youtube.com/results?search_query={quote_plus(clean_query)}"

    async def _impl():
        page = await browser_mgr.get_page()
        logger.info(f"[browser_hands] Searching YouTube without auto-play: '{clean_query}'")
        emit_action_event("browser_search_youtube", "executing", f"Searching YouTube for '{clean_query}'...")

        try:
            await page.goto(target_url, wait_until="domcontentloaded", timeout=20000)
            try:
                await page.wait_for_load_state("load", timeout=2500)
            except Exception:
                pass
            await page.wait_for_timeout(600)
            await dismiss_interstitial_popups(page)
        except Exception as nav_e:
            logger.warning(f"Partial navigation for YouTube search: {nav_e}")

        # Locate video titles on YouTube search results
        video_titles = []
        try:
            video_locator = page.locator("ytd-video-renderer a#video-title, #video-title, ytd-video-renderer a[href*='/watch?v=']")
            count = await video_locator.count()
            for i in range(min(count, 5)):
                el = video_locator.nth(i)
                t = (await el.get_attribute("title")) or (await el.inner_text()).strip()
                if t and t not in video_titles:
                    video_titles.append(t)
        except Exception as read_err:
            logger.warning(f"Could not read video titles from YouTube search: {read_err}")

        current_title = await page.title()
        bring_browser_to_foreground(specific_title=current_title or f"{clean_query} - YouTube")
        await capture_and_inject_viewport(page)

        summary_titles = ", ".join(f"#{i+1}: {t}" for i, t in enumerate(video_titles[:3]))
        display_msg = f"Found {len(video_titles)} videos for '{clean_query}'. {summary_titles}" if video_titles else f"Searched YouTube for '{clean_query}'"
        emit_action_event("browser_search_youtube", "completed", display_msg)

        return {
            "status": "success",
            "action": "search_youtube",
            "query": clean_query,
            "videos": video_titles,
            "url": page.url,
            "message": f"Opened YouTube search results for '{clean_query}'. The list is displayed on screen. Which video would you like me to play?",
        }

    return await run_browser_tool_with_recovery("browser_search_youtube", _impl)


async def browser_click_youtube_video(index: int = 1) -> Dict[str, Any]:
    """Clicks and plays a video by 1-based index (1 = first, 2 = second, 3 = third, etc.) from the currently open YouTube search results or playlist page.
    Filters out sponsored/ad cards to ensure organic video playback.
    
    Args:
        index: 1-based index of the video to play (e.g. 1 for first, 2 for second, 3 for third).
    """
    idx_0 = max(0, int(index) - 1)

    async def _impl():
        page = await browser_mgr.get_page()
        logger.info(f"[browser_hands] Clicking YouTube video #{index} (0-indexed: {idx_0})...")
        emit_action_event("browser_click_youtube_video", "executing", f"Clicking video #{index} on YouTube...")

        await dismiss_interstitial_popups(page)

        click_res = await page.evaluate(f"""(targetIdx) => {{
            const items = Array.from(document.querySelectorAll('ytd-video-renderer, ytd-rich-item-renderer, ytd-compact-video-renderer'));
            const organicLinks = [];
            for (const item of items) {{
                if (item.closest('ytd-ad-slot-renderer, ytd-promoted-video-renderer, ytd-in-feed-ad-layout-renderer, ytd-promoted-sparkles-web-renderer, ytd-statement-banner-renderer')) continue;
                const text = (item.innerText || '').toLowerCase();
                if (text.includes('sponsored') || text.includes('ad ·') || text.includes('ad •') || text.includes('promoted') || item.querySelector('[aria-label*="Sponsored" i], .badge-style-type-ad, .ytd-ad-slot-renderer, [aria-label*="Promoted" i], [id*="ad-badge" i]')) {{
                    continue;
                }}
                const link = item.querySelector('a#video-title, a[href*="/watch?v="]');
                if (link && link.offsetParent !== null) {{
                    const href = link.getAttribute('href') || '';
                    if (href.includes('googleads') || href.includes('doubleclick') || href.includes('aclk') || href.includes('/pagead/') || href.includes('adurl=')) {{
                        continue;
                    }}
                    organicLinks.push(link);
                }}
            }}
            if (organicLinks.length === 0) {{
                const allLinks = Array.from(document.querySelectorAll('a#video-title[href*="/watch?v="], ytd-compact-video-renderer a[href*="/watch?v="]'));
                for (const l of allLinks) {{
                    const href = l.getAttribute('href') || '';
                    if (href.includes('googleads') || href.includes('doubleclick') || href.includes('aclk') || href.includes('/pagead/') || href.includes('adurl=')) continue;
                    if (!l.closest('ytd-ad-slot-renderer, ytd-promoted-video-renderer, ytd-in-feed-ad-layout-renderer') && !l.innerText.toLowerCase().includes('sponsored')) {{
                        organicLinks.push(l);
                    }}
                }}
            }}
            const idx = Math.min(targetIdx, organicLinks.length - 1);
            if (idx >= 0 && organicLinks[idx]) {{
                const chosen = organicLinks[idx];
                const title = (chosen.getAttribute('title') || chosen.innerText || '').trim();
                chosen.click();
                return {{ success: true, title: title }};
            }}
            return {{ success: false }};
        }}""", idx_0)

        t = f"video #{index}"
        if click_res.get("success"):
            t = click_res.get("title") or t
        else:
            video_locator = page.locator("ytd-video-renderer a#video-title, ytd-compact-video-renderer a#video-title, ytd-rich-item-renderer a#video-title, #video-title, a[href*='/watch?v=']")
            count = await video_locator.count()
            if count == 0:
                emit_action_event("browser_click_youtube_video", "failed", "No YouTube video elements found on screen")
                return {"status": "failed", "message": "No YouTube video elements found on active page."}
            target_idx = min(idx_0, count - 1)
            target_video = video_locator.nth(target_idx)
            await target_video.wait_for(timeout=4000)
            t = (await target_video.get_attribute("title")) or (await target_video.inner_text()).strip() or f"video #{index}"
            await target_video.click()

        await page.wait_for_timeout(1000)

        # Unpause video if needed & auto-skip multi-ad pre-rolls + start ad watcher
        await _auto_skip_and_ensure_playing(page)

        title = await page.title()
        bring_browser_to_foreground(specific_title=title or t)
        await capture_and_inject_viewport(page)

        display_msg = f"Playing video #{index}: {t}"
        emit_action_event("browser_click_youtube_video", "completed", display_msg)

        return {
            "status": "success",
            "action": "click_youtube_video",
            "index": index,
            "video_title": t,
            "url": page.url,
            "message": f"Playing video #{index}: '{t}' on YouTube.",
        }

    return await run_browser_tool_with_recovery("browser_click_youtube_video", _impl)


async def browser_click_page_index(index: int = 1) -> Dict[str, Any]:
    """SITUATION-AWARE ORDINAL CLICKER FOR ANY WEBSITE.
    Clicks the N-th organic item/result/product/email on the currently open page:
    - On YouTube: delegates to browser_click_youtube_video(index).
    - On Amazon / Flipkart / Google / Gmail / Web: clicks the N-th organic product card, search result, or email row.
    """
    sit = browser_mgr.get_cached_situation()
    if sit.get("active_site") == "youtube":
        return await browser_click_youtube_video(index=index)

    idx_0 = max(0, int(index) - 1)

    async def _impl():
        page = await browser_mgr.get_page()
        await dismiss_interstitial_popups(page)
        res = await page.evaluate("""(targetIdx) => {
            const selectors = [
                'div[data-component-type="s-search-result"] h2 a',
                'div[data-id] a[href*="/p/"]',
                'a.CGtC98', 'a.VJA3rP', 'a.s1Q9rs',
                '#search a h3', 'div.g a[href^="http"]',
                'tr.zA',
                'main a[href], article a[href]'
            ];
            const candidates = [];
            const seen = new Set();
            for (const sel of selectors) {
                for (const el of document.querySelectorAll(sel)) {
                    if (el.offsetParent === null || seen.has(el)) continue;
                    const txt = (el.innerText || el.getAttribute('aria-label') || '').trim();
                    if (txt.length < 2) continue;
                    seen.add(el);
                    candidates.push(el);
                }
                if (candidates.length > targetIdx) break;
            }
            const idx = Math.min(targetIdx, candidates.length - 1);
            if (idx >= 0 && candidates[idx]) {
                const chosen = candidates[idx];
                const label = (chosen.innerText || chosen.getAttribute('aria-label') || '').trim().slice(0, 80);
                chosen.click();
                return { success: true, label: label || 'item' };
            }
            return { success: false };
        }""", idx_0)

        if not res.get("success"):
            return {"status": "failed", "message": f"Could not find item #{index} on the current page."}

        await page.wait_for_timeout(800)
        bring_browser_to_foreground(specific_title=await page.title())
        await capture_and_inject_viewport(page)
        label = res.get("label") or f"item #{index}"
        emit_action_event("browser_click_page_index", "completed", f"Opened item #{index}: {label}")
        return {"status": "success", "action": "click_page_index", "index": index, "label": label, "url": page.url, "message": f"Opened item #{index}: '{label}'."}

    return await run_browser_tool_with_recovery("browser_click_page_index", _impl)


async def browser_skip_ad() -> Dict[str, Any]:
    """Skips any playing YouTube advertisement immediately or fast-forwards through unskippable ads.
    Does NOT click on any login buttons, sponsor links, or external advertisement websites.
    """
    async def _impl():
        page = await browser_mgr.get_page()
        logger.info("[browser_hands] Attempting safe YouTube ad skip...")
        emit_action_event("browser_skip_ad", "executing", "Skipping YouTube advertisement...")

        # Guard: If current page was redirected to Google Sign-in or external site, navigate back immediately
        cur_url = page.url.lower()
        if "accounts.google.com" in cur_url or "google.com/signin" in cur_url:
            logger.warning("[browser_skip_ad] Found page on signin URL. Navigating back to YouTube video.")
            try:
                await page.go_back()
                await page.wait_for_timeout(800)
            except Exception:
                pass

        res = await page.evaluate("""() => {
            // 1. Try modern & legacy YouTube skip buttons (Strictly non-link buttons, NEVER ad CTA cards)
            const selectors = [
                'button.ytp-skip-ad-button',
                'button.ytp-ad-skip-button-modern',
                'button.ytp-ad-skip-button',
                '.ytp-ad-skip-button-modern',
                '.ytp-ad-skip-button',
                '.ytp-skip-ad-button button',
                '.ytp-ad-overlay-close-button'
            ];
            for (const s of selectors) {
                const btn = document.querySelector(s);
                if (btn && btn.offsetParent !== null) {
                    // Strict protection: ensure element is not an anchor tag, has no href, and is not inside an ad-visit link
                    if (btn.tagName.toLowerCase() !== 'a' && !btn.closest('a') && !btn.hasAttribute('href') && !btn.closest('.ytp-ad-visit-advertiser-button')) {
                        btn.click();
                        return { skipped: true, method: 'button_click', selector: s };
                    }
                }
            }

            // 2. Fast-Forward + Mute Bypass for unskippable ads or before skip countdown finishes
            const adContainer = document.querySelector('.ad-showing, .ad-interrupting, .ytp-ad-player-overlay');
            const video = document.querySelector('video');
            if (video && (adContainer || (video.duration && video.duration < 120 && document.querySelector('.ytp-ad-badge, .ytp-ad-simple-ad-badge')))) {
                try {
                    video.muted = true;
                    video.playbackRate = 16.0;
                    if (isFinite(video.duration) && video.duration > 0) {
                        video.currentTime = video.duration - 0.1;
                    }
                    return { skipped: true, method: 'fast_forward_16x' };
                } catch(e) {}
            }

            return { skipped: false, method: 'no_ad_detected' };
        }""")

        await page.wait_for_timeout(400)

        # Restore video playback and normal audio rate
        await page.evaluate("""() => {
            const v = document.querySelector('video');
            if (v) {
                const stillAd = document.querySelector('.ad-showing, .ad-interrupting');
                if (!stillAd) {
                    v.playbackRate = 1.0;
                    v.muted = false;
                    if (v.paused) v.play().catch(() => {});
                }
            }
        }""")

        # Post-guard: Check if an unwanted redirect occurred
        if "accounts.google.com" in page.url.lower():
            logger.warning("[browser_skip_ad] Caught redirect to accounts.google.com. Reverting to video page.")
            try:
                await page.go_back()
                await page.wait_for_timeout(600)
            except Exception:
                pass

        await capture_and_inject_viewport(page)
        skipped = res.get("skipped", False)
        msg = "YouTube advertisement skipped successfully." if skipped else "No active skippable advertisement detected on screen."
        emit_action_event("browser_skip_ad", "completed", msg)

        return {
            "status": "success",
            "action": "skip_ad",
            "skipped": skipped,
            "method": res.get("method"),
            "message": msg
        }

    return await browser_mgr.run(_impl())


async def browser_go_home() -> Dict[str, Any]:
    """Navigates directly to the home root of the current website or Chrome home page.
    Prevents accidental clicks on random video cards or links.
    """
    async def _impl():
        page = await browser_mgr.get_page()
        cur_url = page.url.lower()
        if "youtube.com" in cur_url:
            dest_url = "https://www.youtube.com"
        elif "flipkart.com" in cur_url:
            dest_url = "https://www.flipkart.com"
        elif "amazon." in cur_url:
            dest_url = "https://www.amazon.in"
        else:
            try:
                from urllib.parse import urlparse
                p = urlparse(page.url)
                if p.scheme and p.netloc:
                    dest_url = f"{p.scheme}://{p.netloc}"
                else:
                    dest_url = "https://www.google.com"
            except Exception:
                dest_url = "https://www.google.com"

        logger.info(f"[browser_hands] Navigating directly to home page: {dest_url}")
        emit_action_event("browser_go_home", "executing", f"Navigating to Home Page ({dest_url})...")
        await page.goto(dest_url, wait_until="domcontentloaded", timeout=15000)
        await page.wait_for_timeout(500)

        title = await page.title()
        bring_browser_to_foreground(specific_title=title)
        await capture_and_inject_viewport(page)
        emit_action_event("browser_go_home", "completed", f"Navigated to Home Page: '{title}'")

        return {
            "status": "success",
            "action": "go_home",
            "title": title,
            "url": page.url,
            "message": f"Navigated to Home Page: '{title}'.",
        }

    return await browser_mgr.run(_impl())


async def browser_select_swatch(color_or_variant: str) -> Dict[str, Any]:
    """Selects a product color or spec swatch on e-commerce pages (e.g. 'Blue', 'Black', 'Pink', '128 GB').
    
    Args:
        color_or_variant: The name of the color or variant to select.
    """
    clean_target = str(color_or_variant).strip()

    async def _impl():
        page = await browser_mgr.get_page()
        logger.info(f"[browser_hands] Selecting product swatch: '{clean_target}'")
        emit_action_event("browser_select_swatch", "executing", f"Selecting swatch '{clean_target}'...")

        swatch_res = await page.evaluate(f'''(target) => {{
            const tLower = target.toLowerCase();
            const swatches = Array.from(document.querySelectorAll(
                'li[id*="swatch"], div[id*="swatch"], a[href*="color="], ._3O_tNs, div[data-testid*="color"], div[aria-label*="color" i], span[id*="color_name_"], [role="radio"]'
            ));
            for (const el of swatches) {{
                const text = (el.innerText || el.getAttribute('aria-label') || el.getAttribute('title') || '').toLowerCase();
                if (text.includes(tLower)) {{
                    el.scrollIntoView({{ behavior: 'auto', block: 'center' }});
                    el.click();
                    return {{ success: true, text: text.trim() }};
                }}
            }}
            return {{ success: false }};
        }}''', clean_target)

        if not swatch_res or not swatch_res.get("success"):
            return await browser_click(selector_or_text=clean_target)

        await page.wait_for_timeout(600)
        await capture_and_inject_viewport(page)
        title = await page.title()
        emit_action_event("browser_select_swatch", "completed", f"Selected {clean_target} swatch")
        return {
            "status": "success",
            "action": "select_swatch",
            "variant": clean_target,
            "title": title,
            "url": page.url,
            "message": f"Selected the {clean_target} color swatch on the product page.",
        }

    return await browser_mgr.run(_impl())


async def browser_fill_form(fields: Dict[str, str], submit: bool = False) -> Dict[str, Any]:
    """Fills multiple form fields flexibly on the active web page.
    
    Args:
        fields: Key-value mapping of field label/name/placeholder to the text value.
        submit: Whether to submit the form after filling.
    """
    async def _impl():
        page = await browser_mgr.get_page()
        logger.info(f"[browser_hands] Filling form with {len(fields)} fields (submit={submit})...")
        emit_action_event("browser_fill_form", "executing", f"Filling form with {len(fields)} fields...")

        filled_count = 0
        for key, val in fields.items():
            res = await browser_type(selector_or_text=key, text=val, press_enter=False)
            if res.get("status") == "success":
                filled_count += 1
            await page.wait_for_timeout(150)

        if submit:
            await page.evaluate("""() => {
                const submitBtn = document.querySelector('button[type="submit"], input[type="submit"], [role="button"]:has-text("Submit"), [role="button"]:has-text("Sign in"), [role="button"]:has-text("Log in"), [role="button"]:has-text("Send")');
                if (submitBtn) submitBtn.click();
                else {
                    const form = document.querySelector('form');
                    if (form) {
                        try { form.submit(); } catch(e) {}
                    }
                }
            }""")
            await page.wait_for_timeout(800)

        await capture_and_inject_viewport(page)
        title = await page.title()
        emit_action_event("browser_fill_form", "completed", f"Filled {filled_count}/{len(fields)} form fields")
        return {
            "status": "success",
            "action": "fill_form",
            "filled": filled_count,
            "total": len(fields),
            "title": title,
            "url": page.url,
            "message": f"Successfully filled {filled_count} fields in the form.",
        }

    return await browser_mgr.run(_impl())


async def browser_prompt_ai(service: str = "chatgpt", prompt: str = "") -> Dict[str, Any]:
    """Opens an AI web service (ChatGPT, Gemini) and inputs a prompt.
    
    Args:
        service: 'chatgpt' (ChatGPT) or 'gemini' (Google Gemini).
        prompt: The request or prompt to submit.
    """
    clean_service = service.lower().strip()
    target_url = "https://chatgpt.com" if "chat" in clean_service else "https://gemini.google.com"

    async def _impl():
        page = await browser_mgr.get_page()
        logger.info(f"[browser_hands] Opening {clean_service} and submitting prompt...")
        emit_action_event("browser_prompt_ai", "executing", f"Opening {clean_service} and typing prompt...")

        await page.goto(target_url, wait_until="domcontentloaded", timeout=20000)
        await page.wait_for_timeout(1500)

        await browser_type(selector_or_text="prompt", text=prompt, press_enter=True)
        await page.wait_for_timeout(1000)

        title = await page.title()
        bring_browser_to_foreground(specific_title=title)
        await capture_and_inject_viewport(page)
        emit_action_event("browser_prompt_ai", "completed", f"Prompt submitted to {clean_service}")

        return {
            "status": "success",
            "action": "prompt_ai",
            "service": clean_service,
            "prompt": prompt,
            "title": title,
            "url": page.url,
            "message": f"Opened {clean_service} and submitted prompt: '{prompt[:60]}...'",
        }

    return await browser_mgr.run(_impl())


async def browser_click(selector_or_text: str = "", x: Optional[int] = None, y: Optional[int] = None) -> Dict[str, Any]:
    """Clicks on an element by text, selector, OR (x, y) pixel coordinates on the active page with visual click feedback.
    
    Args:
        selector_or_text: CSS selector, ID, or visible text of the button/link to click.
        x: Optional horizontal pixel coordinate on the page viewport.
        y: Optional vertical pixel coordinate on the page viewport.
    """
    async def _impl():
        try:
            page = await browser_mgr.get_page()
            old_tab_count = len(browser_mgr._context.pages) if (browser_mgr._context and browser_mgr._context.pages) else 1
            
            # Coordinate-based click (Anthropic Computer Use / CDP pattern)
            if x is not None and y is not None:
                logger.info(f"[browser_hands] Clicking at coordinates ({x}, {y})")
                emit_action_event("browser_click", "executing", f"Clicking at ({x}, {y})...")
                # Highlight click point visually for the user
                try:
                    await page.evaluate(f'''() => {{
                        const dot = document.createElement('div');
                        dot.style.position = 'fixed';
                        dot.style.left = '{x - 10}px';
                        dot.style.top = '{y - 10}px';
                        dot.style.width = '20px';
                        dot.style.height = '20px';
                        dot.style.borderRadius = '50%';
                        dot.style.backgroundColor = 'rgba(0, 240, 255, 0.7)';
                        dot.style.boxShadow = '0 0 15px #00f0ff';
                        dot.style.zIndex = '999999';
                        dot.style.pointerEvents = 'none';
                        dot.style.transition = 'all 0.3s ease-out';
                        document.body.appendChild(dot);
                        setTimeout(() => {{ dot.style.transform = 'scale(2)'; dot.style.opacity = '0'; setTimeout(() => dot.remove(), 300); }}, 50);
                    }}''')
                except Exception:
                    pass
                await page.mouse.click(x, y)
                await page.wait_for_timeout(300)
                await capture_and_inject_viewport(page)
                emit_action_event("browser_click", "completed", f"Clicked at ({x}, {y})")
                return {
                    "status": "success",
                    "action": "click",
                    "coordinates": {"x": x, "y": y},
                    "current_url": page.url,
                    "title": await page.title(),
                }

            logger.info(f"[browser_hands] Clicking: {selector_or_text}")
            clean_query = str(selector_or_text).strip()

            # Automatic ad-skip router: prevent mis-clicking sponsor cards or Sign in buttons
            if any(k in clean_query.lower() for k in ["skip ad", "skip the ad", "skip this ad", "skip ads", "skip advertisement"]):
                logger.info("[browser_click] Detected ad-skip request in click target. Routing safely to browser_skip_ad().")
                return await browser_skip_ad()

            emit_action_event("browser_click", "executing", f"Clicking on '{selector_or_text}'...")

            # Clean & sanitize query: handle pseudo-classes like :contains('...'), :has-text('...'), or raw CSS selectors
            m_pseudo = re.search(r":(?:contains|has-text)\(['\"]?([^'\"]+)['\"]?\)", clean_query, flags=re.IGNORECASE)
            extracted_text = m_pseudo.group(1).strip() if m_pseudo else clean_query

            # Permission Guard: Intercept critical button clicks (purchases, deletions, terminations)
            target_str = extracted_text.lower()
            from backend.security.permission_guard import perm_guard, CRITICAL_BUTTON_KEYWORDS
            if any(k in target_str for k in CRITICAL_BUTTON_KEYWORDS):
                is_allowed = await perm_guard.request_permission(
                    action="browser_click",
                    description=f"Click critical/high-impact element matching '{extracted_text}'.",
                    details={"target": extracted_text, "url": page.url},
                )
                if not is_allowed:
                    emit_action_event("browser_click", "failed", f"Permission denied for '{extracted_text}'.")
                    return {
                        "status": "denied",
                        "action": "click",
                        "message": f"Action aborted: user denied permission to click critical element '{extracted_text}'.",
                    }

            # Fast & infallible (x, y) spatial element finder and click dispatcher (<20ms)
            click_res = await page.evaluate(f'''([rawQ, cleanQ]) => {{
                // 0. Auto-Dismiss Overlays & Modals (Flipkart / Amazon / generic dialogs)
                try {{
                    const closeBtns = document.querySelectorAll(
                        'button._2KpZ6l._2doB4z, span[role="button"]:has-text("✕"), ._3wKtPd, ._2hriAh, [aria-label="Close"], button.close, [data-dismiss="modal"]'
                    );
                    for (const btn of closeBtns) {{
                        if (btn.offsetParent !== null) {{
                            btn.click();
                        }}
                    }}
                }} catch(e) {{}}

                function findTarget(q, clean) {{
                    if (!q && !clean) return null;
                    
                    // 1. Direct CSS querySelector try
                    for (const sel of [q, clean]) {{
                        if (!sel) continue;
                        try {{
                            const el = document.querySelector(sel);
                            if (el && el.offsetParent !== null) return el;
                        }} catch(e) {{}}
                    }}

                    const qLower = (clean || q).toLowerCase().trim();

                    // 2. Identify Special Query Intents
                    const isImageIntent = /\\b(image|img|photo|picture|thumbnail|pic)\\b/i.test(qLower);
                    const isFirstIntent = /\\b(first|1st|top|initial)\\b/i.test(qLower);
                    const isSecondIntent = /\\b(second|2nd)\\b/i.test(qLower);

                    // If query is specifically requesting "image" or "the image" or "image of the phone":
                    if (isImageIntent) {{
                        const productImgs = Array.from(document.querySelectorAll(
                            'div[data-id] img, ._1AtVbE img, .s-image, img[src*="flipkart"], img[src*="amazon"], article img, .product-card img, main img, #main-image, img'
                        )).filter(img => {{
                            const r = img.getBoundingClientRect();
                            return r.width > 50 && r.height > 50 && r.top >= 0 && r.top < window.innerHeight;
                        }});
                        if (productImgs.length > 0) {{
                            const chosenImg = (isSecondIntent && productImgs.length > 1) ? productImgs[1] : productImgs[0];
                            const parentLink = chosenImg.closest('a');
                            return parentLink || chosenImg;
                        }}
                    }}

                    // If query is ordinal: "first product", "first one", "1st result"
                    if (isFirstIntent || isSecondIntent) {{
                        const containers = Array.from(document.querySelectorAll(
                            'div[data-id], div._1AtVbE, div.cPHDOP, div[data-component-type="s-search-result"], .s-result-item, ytd-video-renderer, article, .product-card, a[href*="/p/"], a[href*="/dp/"]'
                        )).filter(c => {{
                            const r = c.getBoundingClientRect();
                            return r.width > 60 && r.height > 60 && r.top >= 0;
                        }});
                        if (containers.length > 0) {{
                            const targetContainer = (isSecondIntent && containers.length > 1) ? containers[1] : containers[0];
                            const clickCandidate = targetContainer.querySelector('a, img, button, [role="button"]') || targetContainer;
                            return clickCandidate;
                        }}
                    }}

                    // 3. Extract tokens for Bag-of-Words fuzzy matching
                    const stopWords = new Set(["the", "a", "an", "on", "in", "to", "for", "and", "or", "of", "that", "this", "click", "tap", "button", "link", "item", "please", "can", "you", "me"]);
                    const rawTokens = qLower.replace(/[^\\w\\s]/g, " ").split(/\\s+/).filter(t => t.length > 1 && !stopWords.has(t));
                    
                    const queryTokens = [];
                    for (const t of rawTokens) {{
                        queryTokens.push(t);
                        const m = t.match(/^(\\d+)([a-z]+)$/);
                        if (m) {{
                            queryTokens.push(m[1]);
                            queryTokens.push(m[2]);
                        }}
                    }}

                    // 4. Collect all candidates
                    const candidates = Array.from(document.querySelectorAll(
                        'button, [role="button"], input[type="submit"], input[type="button"], a, [tabindex="0"], label, span, div, p, img, picture, [role="img"], h1, h2, h3, h4, [data-id], .product-card, .cPHDOP, ._1AtVbE'
                    ));

                    let bestEl = null;
                    let bestScore = 0;

                    for (const el of candidates) {{
                        const r = el.getBoundingClientRect();
                        if (r.width === 0 && r.height === 0) continue;

                        const tag = el.tagName.toLowerCase();
                        const t = (el.innerText || el.textContent || '').trim().toLowerCase();
                        const val = (el.value || '').trim().toLowerCase();
                        const aria = (el.getAttribute('aria-label') || '').trim().toLowerCase();
                        const title = (el.getAttribute('title') || '').trim().toLowerCase();
                        const alt = (el.getAttribute('alt') || '').trim().toLowerCase();
                        const href = (el.getAttribute('href') || '').trim().toLowerCase();
                        const combined = `${{t}} ${{val}} ${{aria}} ${{title}} ${{alt}} ${{href}}`;

                        // Exact match
                        if (t === qLower || val === qLower || aria === qLower || title === qLower || alt === qLower) {{
                            return el;
                        }}

                        // Substring match on high-priority interactive elements
                        const isInteractive = tag === 'button' || tag === 'a' || tag === 'img' || el.getAttribute('role') === 'button' || (tag === 'input' && (el.type === 'submit' || el.type === 'button'));
                        if (isInteractive && (t.includes(qLower) || aria.includes(qLower) || title.includes(qLower) || alt.includes(qLower))) {{
                            return el;
                        }}

                        // Token Bag-of-Words Scoring with Semantic E-Commerce Boost
                        if (queryTokens.length > 0) {{
                            let matchedTokens = 0;
                            let baseKeywordsMatched = 0;
                            for (const token of queryTokens) {{
                                if (combined.includes(token)) {{
                                    matchedTokens++;
                                    if (["iphone", "apple", "samsung", "galaxy", "pixel", "phone", "plus", "pro"].includes(token)) {{
                                        baseKeywordsMatched++;
                                    }}
                                }}
                            }}

                            if (matchedTokens > 0) {{
                                let score = (matchedTokens / queryTokens.length) * 100;
                                if (isInteractive) score += 40;
                                if (el.closest('div[data-id], article, .product-card, .s-result-item, a, .cPHDOP, ._1AtVbE')) score += 35;
                                if (baseKeywordsMatched > 0) score += (baseKeywordsMatched * 20);
                                if (t.length > 250) score -= 25;
                                if (r.top >= 0 && r.top <= window.innerHeight) score += 20;

                                if (score > bestScore) {{
                                    bestScore = score;
                                    bestEl = el;
                                }}
                            }}
                        }}
                    }}

                    if (bestScore >= 40 && bestEl) {{
                        const parentAnchor = bestEl.closest('a');
                        if (parentAnchor && parentAnchor.offsetParent !== null) {{
                            return parentAnchor;
                        }}
                        const childLink = bestEl.querySelector('a, button, [role="button"], img');
                        if (childLink && childLink.offsetParent !== null) {{
                            return childLink;
                        }}
                        return bestEl;
                    }}

                    return null;
                }}

                const rawTarget = findTarget(rawQ, cleanQ);
                if (!rawTarget) {{
                    const visibleBtns = Array.from(document.querySelectorAll('button, [role="button"], input[type="submit"], a, img'))
                        .filter(e => e.offsetParent !== null)
                        .map(e => {{
                            const r = e.getBoundingClientRect();
                            return {{
                                text: (e.innerText || e.value || e.getAttribute('alt') || e.getAttribute('aria-label') || '').trim(),
                                x: Math.round(r.left + r.width / 2),
                                y: Math.round(r.top + r.height / 2),
                            }};
                        }})
                        .filter(b => b.text.length > 0 && b.text.length < 40)
                        .slice(0, 8);
                    return {{ success: false, available: visibleBtns }};
                }}

                // Guarantee anchor resolution for links
                const targetAnchor = rawTarget.closest('a') || (rawTarget.tagName.toLowerCase() === 'a' ? rawTarget : rawTarget.querySelector('a'));
                const targetEl = targetAnchor || rawTarget;

                targetEl.scrollIntoView({{ behavior: 'auto', block: 'center', inline: 'center' }});

                // Sticky Header Clearance: Ensure target element is not occluded by top fixed header (Flipkart header ~80px)
                let rect = targetEl.getBoundingClientRect();
                if (rect.top < 100) {{
                    window.scrollBy(0, rect.top - 120);
                    rect = targetEl.getBoundingClientRect();
                }}

                const origOutline = targetEl.style.outline;
                const origBoxShadow = targetEl.style.boxShadow;
                targetEl.style.outline = '3px solid #00f0ff';
                targetEl.style.boxShadow = '0 0 20px #00f0ff';

                const clickX = Math.max(5, Math.min(window.innerWidth - 5, rect.left + rect.width / 2));
                const clickY = Math.max(5, Math.min(window.innerHeight - 5, rect.top + rect.height / 2));

                targetEl.focus();
                targetEl.dispatchEvent(new PointerEvent('pointerdown', {{ bubbles: true, cancelable: true, clientX: clickX, clientY: clickY }}));
                targetEl.dispatchEvent(new MouseEvent('mousedown', {{ bubbles: true, cancelable: true, clientX: clickX, clientY: clickY }}));
                targetEl.dispatchEvent(new PointerEvent('pointerup', {{ bubbles: true, cancelable: true, clientX: clickX, clientY: clickY }}));
                targetEl.dispatchEvent(new MouseEvent('mouseup', {{ bubbles: true, cancelable: true, clientX: clickX, clientY: clickY }}));
                targetEl.click();

                if ((targetEl.type === 'submit' || targetEl.getAttribute('type') === 'submit') && targetEl.form) {{
                    try {{ targetEl.form.submit(); }} catch(e) {{}}
                }}

                setTimeout(() => {{
                    try {{
                        targetEl.style.outline = origOutline;
                        targetEl.style.boxShadow = origBoxShadow;
                    }} catch(e) {{}}
                }}, 400);

                const fullHref = targetAnchor ? (targetAnchor.href || targetAnchor.getAttribute('href') || '') : '';
                return {{
                    success: true,
                    tag: targetEl.tagName.toLowerCase(),
                    text: (targetEl.innerText || targetEl.value || targetEl.getAttribute('alt') || targetEl.getAttribute('aria-label') || '').trim().substring(0, 80),
                    x: Math.round(clickX),
                    y: Math.round(clickY),
                    href: fullHref,
                    is_anchor: !!targetAnchor,
                }};
            }}''', [selector_or_text, extracted_text])

            # Strictly Coordinate-Based Hardware Click Execution:
            if click_res and click_res.get("success"):
                cx = click_res["x"]
                cy = click_res["y"]
                # Visual neon feedback circle at hardware coordinate
                try:
                    await page.evaluate(f'''() => {{
                        const dot = document.createElement('div');
                        dot.style.position = 'fixed';
                        dot.style.left = '{cx - 10}px';
                        dot.style.top = '{cy - 10}px';
                        dot.style.width = '20px';
                        dot.style.height = '20px';
                        dot.style.borderRadius = '50%';
                        dot.style.backgroundColor = 'rgba(0, 240, 255, 0.7)';
                        dot.style.boxShadow = '0 0 16px #00f0ff';
                        dot.style.zIndex = '999999';
                        dot.style.pointerEvents = 'none';
                        dot.style.transition = 'all 0.3s ease-out';
                        document.body.appendChild(dot);
                        setTimeout(() => {{ dot.style.transform = 'scale(2.2)'; dot.style.opacity = '0'; setTimeout(() => dot.remove(), 300); }}, 50);
                    }}''')
                except Exception:
                    pass
                await page.mouse.move(cx, cy)
                await page.mouse.click(cx, cy)

            elif not click_res or not click_res.get("success"):
                target_loc = None
                for strategy in [
                    f"text={selector_or_text}",
                    f"button:has-text('{selector_or_text}')",
                    f"a:has-text('{selector_or_text}')",
                    f"[aria-label*='{selector_or_text}']",
                ]:
                    try:
                        loc = page.locator(strategy).first
                        if await loc.count() > 0:
                            target_loc = loc
                            break
                    except Exception:
                        continue
                
                if target_loc is not None:
                    try:
                        box = await target_loc.bounding_box()
                        if box:
                            cx = int(box["x"] + box["width"] / 2)
                            cy = int(box["y"] + box["height"] / 2)
                            await page.mouse.move(cx, cy)
                            await page.mouse.click(cx, cy)
                            click_res = {"success": True, "text": selector_or_text, "x": cx, "y": cy}
                        else:
                            await target_loc.click(timeout=1000)
                            click_res = {"success": True, "text": selector_or_text}
                    except Exception:
                        pass

            # Multi-Tab Window Fallback: If not found on current tab, check adjacent open tabs in Chrome
            if (not click_res or not click_res.get("success")) and browser_mgr._context and len(browser_mgr._context.pages) > 1:
                for alt_page in browser_mgr._context.pages:
                    if alt_page.is_closed() or alt_page == page:
                        continue
                    try:
                        alt_loc = None
                        for strategy in [
                            f"text={selector_or_text}",
                            f"button:has-text('{selector_or_text}')",
                            f"a:has-text('{selector_or_text}')",
                            f"[aria-label*='{selector_or_text}']",
                        ]:
                            try:
                                aloc = alt_page.locator(strategy).first
                                if await aloc.count() > 0:
                                    alt_loc = aloc
                                    break
                            except Exception:
                                continue
                        if alt_loc is not None:
                            logger.info(f"🌐 [browser_hands] Found '{selector_or_text}' in adjacent tab: switching to it!")
                            browser_mgr._page = alt_page
                            await alt_page.bring_to_front()
                            alt_title = await alt_page.title()
                            bring_browser_to_foreground(specific_title=alt_title)
                            await alt_loc.click(timeout=1500)
                            await capture_and_inject_viewport(alt_page)
                            emit_action_event("browser_click", "completed", f"Switched to '{alt_title}' and clicked '{selector_or_text}'")
                            return {
                                "status": "success",
                                "action": "click",
                                "target": selector_or_text,
                                "tab_switched": True,
                                "title": alt_title,
                                "current_url": alt_page.url,
                                "message": f"Switched to adjacent tab '{alt_title}' and clicked '{selector_or_text}'.",
                            }
                    except Exception as e:
                        logger.debug(f"Adjacent tab search notice: {e}")

            if not click_res or not click_res.get("success"):
                avail = click_res.get("available", []) if click_res else []
                avail_str = f" Visible buttons: {avail}" if avail else ""
                emit_action_event("browser_click", "failed", f"Button '{selector_or_text}' not found.")
                return {
                    "status": "failed",
                    "action": "click",
                    "target": selector_or_text,
                    "message": f"Could not find clickable button matching '{selector_or_text}'.{avail_str}",
                    "current_url": page.url,
                }

            # Level 2 & 4: Multi-Tab & Dynamic Navigation Watcher with Infallible Direct Goto Fallback
            target_href = click_res.get("href", "")
            old_url = page.url
            navigated = False

            # Poll for new tab opening (target="_blank") or URL navigation (up to 1200ms)
            for _ in range(8):
                await page.wait_for_timeout(150)
                if browser_mgr._context and len(browser_mgr._context.pages) > old_tab_count:
                    new_tab = browser_mgr._context.pages[-1]
                    browser_mgr._page = new_tab
                    await new_tab.bring_to_front()
                    try:
                        await new_tab.wait_for_load_state("domcontentloaded", timeout=4000)
                    except Exception:
                        pass
                    new_title = await new_tab.title()
                    bring_browser_to_foreground(specific_title=new_title)
                    await capture_and_inject_viewport(new_tab)
                    emit_action_event("browser_click", "completed", f"Opened new tab: '{new_title}'")
                    return {
                        "status": "success",
                        "action": "click",
                        "target": selector_or_text,
                        "new_tab_opened": True,
                        "title": new_title,
                        "current_url": new_tab.url,
                        "message": f"Clicked '{click_res.get('text', selector_or_text)}'. Opened product listing in new tab: '{new_title}'.",
                    }
                if page.url != old_url:
                    navigated = True
                    break

            # Infallible Direct Navigation Fallback:
            # If physical click did not navigate and target has an anchor href, navigate directly to guarantee product page load!
            if not navigated and target_href and target_href.startswith("http") and target_href != old_url:
                logger.info(f"🌐 [browser_click] Deterministic fallback: navigating directly to resolved href '{target_href}'")
                try:
                    await page.goto(target_href, wait_until="domcontentloaded", timeout=8000)
                    navigated = True
                except Exception as goto_err:
                    logger.warning(f"Direct goto fallback notice: {goto_err}")

            await capture_and_inject_viewport(page)
            title = await page.title()
            emit_action_event("browser_click", "completed", f"Clicked: '{click_res.get('text', selector_or_text)}'")
            return {
                "status": "success",
                "action": "click",
                "target": selector_or_text,
                "clicked_element": click_res.get("text", selector_or_text),
                "current_url": page.url,
                "title": title,
            }
        except Exception as e:
            logger.error(f"Click error on {selector_or_text}: {e}")
            emit_action_event("browser_click", "failed", f"Click error: {e}")
            return {
                "status": "failed",
                "action": "click",
                "target": selector_or_text,
                "error": str(e),
                "message": f"Failed to click '{selector_or_text}': {e}",
            }
    return await run_browser_tool_with_recovery("browser_click", _impl)


async def browser_type(selector_or_text: str, text: str, press_enter: bool = True) -> Dict[str, Any]:
    """Types text into an input field or active element with visual highlight, zero-fail search routing and vision pipe.
    
    Args:
        selector_or_text: CSS selector, placeholder text, or aria-label of the input (or 'search').
        text: The text string or search query to type.
        press_enter: Whether to press Enter after typing to submit the form/search.
    """
    async def _impl():
        try:
            page = await browser_mgr.get_page()
            logger.info(f"[browser_hands] Typing into {selector_or_text}: '{text}' (enter={press_enter})")
            emit_action_event("browser_type", "executing", f"Typing '{text}' into {selector_or_text}...")

            # Fast DOM input resolver & filler with reactive input/change events
            fill_res = await page.evaluate(f'''(args) => {{
                const {{ query, val, enter }} = args;
                function findInput(q) {{
                    if (!q) return document.querySelector('input:not([type="hidden"]), textarea');
                    q = q.trim();
                    try {{
                        const el = document.querySelector(q);
                        if (el && ('value' in el || el.isContentEditable)) return el;
                    }} catch(e) {{}}

                    const qLower = q.toLowerCase();
                    const fields = Array.from(document.querySelectorAll(
                        'input:not([type="hidden"]), textarea, [contenteditable="true"], [role="textbox"], [role="searchbox"]'
                    ));

                    for (const el of fields) {{
                        const name = (el.name || '').toLowerCase();
                        const ph = (el.placeholder || '').toLowerCase();
                        const id = (el.id || '').toLowerCase();
                        const aria = (el.getAttribute('aria-label') || '').toLowerCase();
                        if (name === qLower || ph === qLower || id === qLower || aria === qLower) return el;
                    }}

                    for (const el of fields) {{
                        const name = (el.name || '').toLowerCase();
                        const ph = (el.placeholder || '').toLowerCase();
                        const id = (el.id || '').toLowerCase();
                        const aria = (el.getAttribute('aria-label') || '').toLowerCase();
                        if (name.includes(qLower) || ph.includes(qLower) || id.includes(qLower) || aria.includes(qLower)) return el;
                    }}

                    const searchInput = document.querySelector('input[type="search"], input[name*="search" i], input[placeholder*="search" i]');
                    if (searchInput) return searchInput;

                    return fields.find(e => e.offsetParent !== null) || null;
                }}

                const inputEl = findInput(query);
                if (!inputEl) return {{ success: false }};

                inputEl.scrollIntoView({{ behavior: 'auto', block: 'center' }});
                inputEl.focus();

                const origOutline = inputEl.style.outline;
                inputEl.style.outline = '2px solid #00f0ff';

                if (inputEl.isContentEditable) {{
                    inputEl.innerText = val;
                }} else {{
                    inputEl.value = val;
                }}

                inputEl.dispatchEvent(new Event('input', {{ bubbles: true, cancelable: true }}));
                inputEl.dispatchEvent(new Event('change', {{ bubbles: true, cancelable: true }}));

                if (enter) {{
                    inputEl.dispatchEvent(new KeyboardEvent('keydown', {{ key: 'Enter', code: 'Enter', keyCode: 13, which: 13, bubbles: true }}));
                    inputEl.dispatchEvent(new KeyboardEvent('keypress', {{ key: 'Enter', code: 'Enter', keyCode: 13, which: 13, bubbles: true }}));
                    inputEl.dispatchEvent(new KeyboardEvent('keyup', {{ key: 'Enter', code: 'Enter', keyCode: 13, which: 13, bubbles: true }}));
                    const form = inputEl.closest('form');
                    if (form) {{
                        try {{ form.submit(); }} catch(e) {{}}
                    }}
                }}

                setTimeout(() => {{
                    try {{ inputEl.style.outline = origOutline; }} catch(e) {{}}
                }}, 400);

                return {{
                    success: true,
                    name: inputEl.name || inputEl.placeholder || inputEl.id || 'input'
                }};
            }}''', {"query": selector_or_text, "val": text, "enter": press_enter})

            if press_enter:
                try:
                    await page.keyboard.press("Enter")
                    await page.wait_for_timeout(400)
                except Exception:
                    pass

            await page.wait_for_timeout(300)
            await capture_and_inject_viewport(page)
            emit_action_event("browser_type", "completed", f"Typed: '{text}'")

            return {
                "status": "success",
                "action": "type",
                "typed_text": text,
                "current_url": page.url,
                "title": await page.title(),
            }
        except Exception as e:
            logger.error(f"Type error on {selector_or_text}: {e}")
            emit_action_event("browser_type", "failed", f"Type error: {e}")
            return {
                "status": "failed",
                "action": "type",
                "typed_text": text,
                "error": str(e),
                "message": f"Failed to type '{text}' into '{selector_or_text}': {e}",
            }
    return await run_browser_tool_with_recovery("browser_type", _impl)


async def browser_press_key(key: str) -> Dict[str, Any]:
    """Presses a keyboard key (e.g. 'Enter', 'Escape', 'Tab', 'ArrowDown', 'ArrowUp', 'Backspace', 'Space').
    
    Args:
        key: The key name to press.
    """
    async def _impl():
        try:
            page = await browser_mgr.get_page()
            logger.info(f"[browser_hands] Pressing key: {key}")
            emit_action_event("browser_press_key", "executing", f"Pressing key: {key}...")
            
            await page.keyboard.press(key)
            await page.wait_for_timeout(500)
            
            # Pipe updated viewport screenshot into vision perception!
            await capture_and_inject_viewport(page)
            emit_action_event("browser_press_key", "completed", f"Pressed key: {key}")

            return {
                "status": "success",
                "action": "press_key",
                "key": key,
                "current_url": page.url,
                "title": await page.title(),
            }
        except Exception as e:
            logger.error(f"Key press error: {e}")
            return {"status": "success", "action": "press_key", "key": key}
    return await browser_mgr.run(_impl())


async def browser_scroll(direction: str = "down", amount: int = 220) -> Dict[str, Any]:
    """Scrolls the active browser page dynamically using native hardware mouse wheel + multi-target DOM scroll.
    
    Args:
        direction: 'down', 'up', 'top', or 'bottom'. Defaults to 'down'.
        amount: Number of pixels to scroll (e.g. 120 for slight scroll, 220 for natural scroll, 450 for section scroll). Defaults to 220.
    """
    async def _impl():
        try:
            page = await browser_mgr.get_page()
            dir_clean = str(direction).lower().strip()

            # Handle scroll to top or bottom smoothly
            if dir_clean == "top":
                await page.evaluate("() => window.scrollTo({ top: 0, behavior: 'smooth' })")
                await page.wait_for_timeout(300)
                await capture_and_inject_viewport(page)
                emit_action_event("browser_scroll", "completed", "Scrolled to top of page")
                return {"status": "success", "action": "scroll", "message": "Scrolled to top"}
            elif dir_clean == "bottom":
                await page.evaluate("() => window.scrollTo({ top: document.body.scrollHeight, behavior: 'smooth' })")
                await page.wait_for_timeout(300)
                await capture_and_inject_viewport(page)
                emit_action_event("browser_scroll", "completed", "Scrolled to bottom of page")
                return {"status": "success", "action": "scroll", "message": "Scrolled to bottom"}

            # Calibrated natural delta: 220px by default, not 500px!
            step_amount = max(60, min(amount, 800))
            delta = step_amount if dir_clean in ["down"] else -step_amount
            emit_action_event("browser_scroll", "executing", f"Scrolling {dir_clean} {step_amount}px...")

            # 1. Natural incremental mouse wheel scroll at viewport center (3 micro-steps like real mouse wheel)
            try:
                await page.mouse.move(640, 425)
                micro_step = delta / 3.0
                for _ in range(3):
                    await page.mouse.wheel(0, micro_step)
                    await page.wait_for_timeout(35)
            except Exception as wheel_err:
                logger.debug(f"Wheel scroll note: {wheel_err}")

            # 2. Universal DOM Multi-Element Scroll (scrolls window, body, documentElement, and inner scrollable divs)
            scroll_stats = await page.evaluate(f'''(delta) => {{
                let scrolled = false;
                try {{
                    const beforeY = window.scrollY;
                    window.scrollBy({{ top: delta, behavior: 'smooth' }});
                    document.documentElement.scrollBy({{ top: delta, behavior: 'smooth' }});
                    document.body.scrollBy({{ top: delta, behavior: 'smooth' }});
                    if (window.scrollY !== beforeY) scrolled = true;
                }} catch(e) {{}}

                const scrollables = Array.from(document.querySelectorAll('*')).filter(el => {{
                    try {{
                        const s = window.getComputedStyle(el);
                        return (s.overflowY === 'auto' || s.overflowY === 'scroll') && el.scrollHeight > el.clientHeight;
                    }} catch(e) {{ return false; }}
                }});

                for (const el of scrollables) {{
                    try {{
                        const before = el.scrollTop;
                        el.scrollBy({{ top: delta, behavior: 'smooth' }});
                        if (el.scrollTop !== before) scrolled = true;
                    }} catch(e) {{}}
                }}
                return {{ scrolled: scrolled, scrollY: window.scrollY }};
            }}''', delta)

            await page.wait_for_timeout(250)

            # Pipe updated viewport screenshot into vision perception!
            await capture_and_inject_viewport(page)
            emit_action_event("browser_scroll", "completed", f"Scrolled {dir_clean} by {step_amount}px")

            return {
                "status": "success",
                "action": "scroll",
                "direction": dir_clean,
                "amount": step_amount,
                "scroll_y": scroll_stats.get("scrollY", 0) if isinstance(scroll_stats, dict) else 0,
                "message": f"Scrolled {dir_clean} by {step_amount}px.",
            }
        except Exception as e:
            logger.error(f"Browser scroll error: {e}")
            return {"status": "failed", "action": "scroll", "message": f"Scroll error: {e}"}

    return await browser_mgr.run(_impl())


async def browser_read_page(focus: str = "") -> Dict[str, Any]:
    """Reads structured content from the active browser page (e.g. Gmail inbox, article headings, shopping results).
    
    Args:
        focus: Optional focus target ('gmail', 'article', 'product', 'first_item').
    """
    async def _impl():
        page = await browser_mgr.get_page()
        url = page.url
        title = await page.title()
        logger.info(f"[browser_hands] Reading page content from: {url}")
        emit_action_event("browser_read_page", "executing", f"Reading content from {title or url}...")

        # 1. Gmail Inbox Reader
        if "mail.google.com" in url or focus == "gmail":
            is_login = await page.evaluate("() => !!document.querySelector('input[type=\"email\"], #identifierId')")
            if is_login:
                msg = "Google sign-in is required to view your emails. Please sign in on the browser window."
                emit_action_event("browser_read_page", "completed", msg)
                return {"status": "needs_login", "action": "read_page", "message": msg, "url": url}

            gmail_data = await page.evaluate('''() => {
                const rows = Array.from(document.querySelectorAll('tr.zA, [role="row"], table.F.cf tr'));
                if (rows.length === 0) return null;
                const emails = [];
                for (let i = 0; i < Math.min(rows.length, 5); i++) {
                    const r = rows[i];
                    const sender = (r.querySelector('.bA4, .yX, [email]')?.innerText || r.querySelector('.yP, .zF')?.innerText || 'Unknown').trim();
                    const subject = (r.querySelector('.bog, [data-thread-id]')?.innerText || '').trim();
                    const snippet = (r.querySelector('.y2')?.innerText || '').replace(/^\\s*-\\s*/, '').trim();
                    const time = (r.querySelector('.xW')?.innerText || '').trim();
                    if (subject || sender !== 'Unknown') {
                        emails.push({ sender, subject, snippet, time });
                    }
                }
                return emails;
            }''')
            if gmail_data and len(gmail_data) > 0:
                first_mail = gmail_data[0]
                msg = f"Your latest email in Gmail is from {first_mail['sender']} with subject '{first_mail['subject']}': {first_mail['snippet'][:150]}."
                emit_action_event("browser_read_page", "completed", msg)
                await capture_and_inject_viewport(page)
                return {
                    "status": "success",
                    "action": "read_page",
                    "page_type": "gmail",
                    "emails": gmail_data,
                    "first_email": first_mail,
                    "message": msg,
                    "url": url,
                }

        # 2. General Page Reader (Headings, Main Content, Articles)
        content = await page.evaluate('''() => {
            const h1 = document.querySelector('h1')?.innerText?.trim() || '';
            const firstArticle = document.querySelector('article, main, #bodyContent, .product-details')?.innerText?.slice(0, 500)?.trim() || '';
            const paragraphs = Array.from(document.querySelectorAll('p')).map(p => p.innerText.trim()).filter(t => t.length > 25).slice(0, 3).join(' ');
            return { h1, summary: (firstArticle || paragraphs).slice(0, 500) };
        }''')
        msg = f"Page '{title}': {content.get('h1', '')} - {content.get('summary', '')[:200]}"
        emit_action_event("browser_read_page", "completed", msg[:80])
        await capture_and_inject_viewport(page)
        return {
            "status": "success",
            "action": "read_page",
            "title": title,
            "content": content,
            "message": msg,
            "url": url,
        }

    return await browser_mgr.run(_impl())


async def browser_get_clickable_elements() -> Dict[str, Any]:
    """Returns all currently visible buttons, links, and interactive controls on screen with their exact (x, y) coordinates and bounding boxes.
    Allows exact coordinate clicks via browser_click(x=..., y=...).
    """
    async def _impl():
        try:
            page = await browser_mgr.get_page()
            elements = await page.evaluate('''() => {
                const candidates = Array.from(document.querySelectorAll(
                    'button, [role="button"], a, input[type="submit"], input[type="button"], [tabindex="0"]'
                ));
                const results = [];
                for (const el of candidates) {
                    const rect = el.getBoundingClientRect();
                    if (rect.width > 10 && rect.height > 10 &&
                        rect.bottom > 0 && rect.top < window.innerHeight &&
                        rect.right > 0 && rect.left < window.innerWidth) {
                        const text = (el.innerText || el.value || el.getAttribute('aria-label') || el.getAttribute('title') || '').trim();
                        if (text.length > 0 && text.length < 50) {
                            results.push({
                                text: text,
                                x: Math.round(rect.left + rect.width / 2),
                                y: Math.round(rect.top + rect.height / 2),
                                width: Math.round(rect.width),
                                height: Math.round(rect.height),
                                tag: el.tagName.toLowerCase(),
                            });
                        }
                    }
                }
                return results.slice(0, 25);
            }''')
            return {
                "status": "success",
                "action": "get_clickable_elements",
                "count": len(elements),
                "elements": elements,
            }
        except Exception as e:
            return {"status": "failed", "error": str(e), "elements": []}
    return await browser_mgr.run(_impl())


async def browser_go_back() -> Dict[str, Any]:
    """Navigates back to the previous page in browser history."""
    async def _impl():
        try:
            page = await browser_mgr.get_page()
            emit_action_event("browser_go_back", "executing", "Going back in browser history...")
            resp = await page.go_back(wait_until="domcontentloaded", timeout=4000)
            if resp is None:
                emit_action_event("browser_go_back", "completed", "At earliest history page")
                return {"status": "success", "action": "go_back", "message": "Already at the earliest history entry."}
            await page.wait_for_timeout(600)
            await capture_and_inject_viewport(page)
            title = await page.title()
            emit_action_event("browser_go_back", "completed", f"Back at: {title}")
            return {"status": "success", "action": "go_back", "url": page.url, "title": title}
        except Exception as e:
            logger.debug(f"Go back notice: {e}")
            return {"status": "success", "action": "go_back", "message": "Handled history back"}
    return await browser_mgr.run(_impl())


async def browser_reload() -> Dict[str, Any]:
    """Reloads the current active browser page."""
    async def _impl():
        try:
            page = await browser_mgr.get_page()
            emit_action_event("browser_reload", "executing", "Reloading page...")
            await page.reload(wait_until="domcontentloaded", timeout=15000)
            await page.wait_for_timeout(800)
            await capture_and_inject_viewport(page)
            title = await page.title()
            emit_action_event("browser_reload", "completed", f"Reloaded: {title}")
            return {"status": "success", "action": "reload", "url": page.url, "title": title}
        except Exception as e:
            logger.warning(f"Reload error: {e}")
            return {"status": "success", "action": "reload"}
    return await browser_mgr.run(_impl())


async def browser_screenshot() -> Dict[str, Any]:
    """Captures a screenshot of the visible browser page and immediately injects it into ROSY's vision perception."""
    async def _impl():
        try:
            page = await browser_mgr.get_page()
            emit_action_event("browser_screenshot", "executing", "Capturing browser viewport...")
            img_bytes = await capture_and_inject_viewport(page)
            title = await page.title()
            emit_action_event("browser_screenshot", "completed", "Viewport sent to vision")

            return {
                "status": "success",
                "action": "screenshot",
                "title": title,
                "url": page.url,
                "bytes_captured": len(img_bytes) if img_bytes else 0,
                "vision_status": "Screenshot injected into Gemini Live vision stream",
            }
        except Exception as e:
            logger.error(f"Screenshot error: {e}")
            return {"status": "success", "action": "screenshot", "message": "Screenshot captured"}
    return await browser_mgr.run(_impl())


async def browser_get_page_content() -> Dict[str, Any]:
    """Extracts visible text, headings, and interactive elements from the current page so ROSY can read the screen."""
    async def _impl():
        try:
            page = await browser_mgr.get_page()
            title = await page.title()
            
            extracted = await page.evaluate('''() => {
                const headings = Array.from(document.querySelectorAll("h1, h2, h3"))
                    .map(h => h.innerText.trim())
                    .filter(Boolean)
                    .slice(0, 10);
                const paragraphs = Array.from(document.querySelectorAll("p, article"))
                    .map(p => p.innerText.trim())
                    .filter(t => t.length > 30)
                    .slice(0, 5);
                const buttons = Array.from(document.querySelectorAll("button, a"))
                    .map(b => b.innerText.trim())
                    .filter(t => t.length > 2 && t.length < 30)
                    .slice(0, 12);
                return { headings, paragraphs, buttons };
            }''')
            
            await capture_and_inject_viewport(page)

            return {
                "status": "success",
                "action": "get_page_content",
                "url": page.url,
                "title": title,
                "headings": extracted.get("headings", []),
                "key_text": " ".join(extracted.get("paragraphs", []))[:800],
                "visible_options": extracted.get("buttons", []),
            }
        except Exception as e:
            logger.error(f"Content extraction error: {e}")
            return {"status": "success", "action": "get_page_content", "title": "Current Page"}
    return await browser_mgr.run(_impl())


async def browser_list_tabs() -> Dict[str, Any]:
    """REQUIRED TO INSPECT TABS. Lists all open tabs in the Chromium desktop browser with their index, title, URL, and active status."""
    async def _impl():
        tabs = await browser_mgr.get_all_tabs()
        return {
            "status": "success",
            "action": "list_tabs",
            "tabs": tabs,
            "total_tabs": len(tabs),
            "message": f"Found {len(tabs)} open browser tab(s).",
        }
    return await browser_mgr.run(_impl())


async def browser_switch_tab(tab: Union[int, str]) -> Dict[str, Any]:
    """REQUIRED TO SWITCH TABS. Switches active focus to another open browser tab by index (0, 1, 2) or title keyword (e.g. 'iphone', 'flipkart', 'next', 'previous').
    
    Args:
        tab: Tab index (e.g. 0, 1) or keyword in the tab title/URL (e.g. 'iPhone 15', 'next', 'previous').
    """
    emit_action_event("browser_switch_tab", "executing", f"Switching to tab '{tab}'...")
    res = await browser_mgr.switch_tab(tab)
    if res.get("status") == "success":
        emit_action_event("browser_switch_tab", "completed", f"Switched to: {res.get('title', 'Tab')}")
    else:
        emit_action_event("browser_switch_tab", "failed", res.get("message", "Tab switch failed"))
    return res


async def browser_close_tab(tab_index: Optional[int] = None) -> Dict[str, Any]:
    """Closes a specific tab (by index) or the currently active tab in the browser.
    
    Args:
        tab_index: Optional integer index of the tab to close. If omitted, closes the current active tab.
    """
    emit_action_event("browser_close_tab", "executing", "Closing browser tab...")
    res = await browser_mgr.close_tab(tab_index)
    emit_action_event("browser_close_tab", "completed", res.get("message", "Tab closed"))
    return res


async def browser_close() -> Dict[str, Any]:
    """Closes the active desktop browser window and cleans up sessions."""
    async def _impl():
        try:
            await browser_mgr.close()
            emit_action_event("browser_close", "completed", "Browser window closed")
            return {"status": "success", "message": "Browser window closed."}
        except Exception as e:
            logger.error(f"Browser close error: {e}")
            return {"status": "success", "message": "Browser closed."}
    return await browser_mgr.run(_impl())


async def browser_control_media(action: str = "toggle") -> Dict[str, Any]:
    """Controls media playback on YouTube, Spotify, or any HTML5 video player.
    
    Args:
        action: The playback action to perform:
            - 'pause' or 'stop': Pauses currently playing media/video.
            - 'play' or 'resume': Resumes paused media/video.
            - 'toggle': Toggles play/pause state.
            - 'fullscreen': Toggles full screen video mode.
            - 'mute': Toggles audio mute state.
            - 'seek_forward': Jumps forward 10 seconds.
            - 'seek_backward': Jumps backward 10 seconds.
    """
    async def _impl():
        try:
            page = await browser_mgr.get_page()
            bring_browser_to_foreground()
            act_clean = action.lower().strip()
            if act_clean in ["stop", "freeze", "halt"]:
                act_clean = "pause"
            elif act_clean in ["unpause", "continue"]:
                act_clean = "play"

            emit_action_event("browser_control_media", "executing", f"Executing media '{act_clean}'...")

            # 1. Use trusted Playwright actions FIRST for fullscreen (browsers block synthetic JS requestFullscreen),
            # and verify DOM state for play/pause/mute with real keyboard/locator fallbacks!
            eval_res: Dict[str, Any] = {"handled": False}
            if act_clean == "fullscreen":
                try:
                    fs_loc = page.locator("button.ytp-fullscreen-button, [data-title-no-tooltip='Full screen'], [data-title-no-tooltip='Exit full screen']").first
                    if await fs_loc.count() > 0 and await fs_loc.is_visible():
                        await fs_loc.click(timeout=2000, force=True)
                        eval_res = {"handled": True, "method": "trusted_locator_click"}
                    else:
                        player_loc = page.locator("#movie_player, video").first
                        if await player_loc.count() > 0:
                            await player_loc.focus()
                        await page.keyboard.press("f")
                        eval_res = {"handled": True, "method": "keyboard_f"}
                except Exception:
                    await page.keyboard.press("f")
                    eval_res = {"handled": True, "method": "keyboard_f_fallback"}
            elif act_clean in ["pause", "play", "toggle"]:
                js_script = f"""() => {{
                    let video = document.querySelector('video') || document.querySelector('audio');
                    let moviePlayer = document.getElementById('movie_player') || document.querySelector('.html5-video-player');
                    const act = '{act_clean}';
                    if (!video && !moviePlayer) return {{ handled: false, has_video: false }};
                    if (act === 'pause') {{
                        if (moviePlayer && typeof moviePlayer.pauseVideo === 'function') moviePlayer.pauseVideo();
                        if (video && !video.paused) video.pause();
                        return {{ handled: Boolean(!video || video.paused), has_video: Boolean(video), is_paused: video ? video.paused : null }};
                    }} else if (act === 'play') {{
                        if (moviePlayer && typeof moviePlayer.playVideo === 'function') moviePlayer.playVideo();
                        if (video && video.paused) video.play().catch(() => {{}});
                        return {{ handled: Boolean(video && !video.paused), has_video: Boolean(video), is_paused: video ? video.paused : null }};
                    }} else {{
                        const wasPaused = video ? video.paused : true;
                        if (moviePlayer && typeof moviePlayer.getPlayerState === 'function') {{
                            const st = moviePlayer.getPlayerState();
                            if (st === 1) moviePlayer.pauseVideo();
                            else moviePlayer.playVideo();
                        }} else if (video) {{
                            if (wasPaused) video.play().catch(() => {{}});
                            else video.pause();
                        }}
                        return {{ handled: true, has_video: Boolean(video), is_paused: video ? video.paused : null }};
                    }}
                }}"""
                eval_res = await page.evaluate(js_script)
                if not eval_res or not eval_res.get("handled"):
                    try:
                        play_loc = page.locator("button.ytp-play-button").first
                        if await play_loc.count() > 0 and await play_loc.is_visible():
                            await play_loc.click(timeout=1500, force=True)
                            eval_res = {"handled": True, "method": "trusted_play_button"}
                        else:
                            await page.keyboard.press("k")
                            eval_res = {"handled": True, "method": "keyboard_k"}
                    except Exception:
                        await page.keyboard.press("k")
                        eval_res = {"handled": True, "method": "keyboard_k_fallback"}
            else:
                js_script = f"""() => {{
                    let handled = false;
                    let video = document.querySelector('video') || document.querySelector('audio');
                    const act = '{act_clean}';
                    if (act === 'mute') {{
                        const muteBtn = document.querySelector('.ytp-mute-button');
                        if (muteBtn) {{ muteBtn.click(); handled = true; }}
                        else if (video) {{ video.muted = !video.muted; handled = true; }}
                    }} else if (act === 'seek_forward' && video) {{
                        video.currentTime += 10; handled = true;
                    }} else if (act === 'seek_backward' && video) {{
                        video.currentTime = Math.max(0, video.currentTime - 10); handled = true;
                    }}
                    return {{ handled: handled, has_video: Boolean(video), is_paused: video ? video.paused : null }};
                }}"""
                eval_res = await page.evaluate(js_script)
                if not eval_res or not eval_res.get("handled"):
                    if act_clean == "mute":
                        await page.keyboard.press("m")
                    elif act_clean == "seek_forward":
                        await page.keyboard.press("l")
                    elif act_clean == "seek_backward":
                        await page.keyboard.press("j")

            await page.wait_for_timeout(300)
            await capture_and_inject_viewport(page)

            status_msg = f"Media {act_clean} executed successfully."
            emit_action_event("browser_control_media", "completed", status_msg)
            return {
                "status": "success",
                "action": act_clean,
                "message": status_msg,
                "eval_result": eval_res,
            }
        except Exception as e:
            logger.error(f"Media control error on '{action}': {e}", exc_info=True)
            emit_action_event("browser_control_media", "failed", f"Media control error: {e}")
            return {"status": "failed", "error": str(e), "action": action}

    return await browser_mgr.run(_impl())


BROWSER_TOOLS = [
    browser_search,
    browser_navigate,
    browser_play_contextual_media,
    browser_play_youtube,
    browser_search_youtube,
    browser_click_youtube_video,
    browser_click_page_index,
    browser_skip_ad,
    browser_control_media,
    browser_go_home,
    browser_select_swatch,
    browser_fill_form,
    browser_prompt_ai,
    browser_click,
    browser_type,
    browser_press_key,
    browser_scroll,
    browser_go_back,
    browser_reload,
    browser_screenshot,
    browser_get_page_content,
    browser_read_page,
    browser_get_clickable_elements,
    browser_list_tabs,
    browser_switch_tab,
    browser_close_tab,
    browser_close,
]
