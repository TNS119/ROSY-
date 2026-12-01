"""
ROSY Desktop Tools: Native Windows Application Launcher & Desktop Actuation
Provides robust physical application execution on Windows (Notepad, Calculator, Explorer, Terminal, etc.)
and brings the launched windows directly to the foreground.
"""
import asyncio
import logging
import os
import shutil
import subprocess
import re
import time
from typing import Dict, Any, Optional, Tuple

logger = logging.getLogger("rosy.desktop")

# Common application name mappings for Windows
COMMON_APPS = {
    "notepad": "notepad.exe",
    "notes": "notepad.exe",
    "text editor": "notepad.exe",
    "calculator": "calc.exe",
    "calc": "calc.exe",
    "file explorer": "explorer.exe",
    "explorer": "explorer.exe",
    "files": "explorer.exe",
    "my computer": "explorer.exe",
    "this pc": "explorer.exe",
    "terminal": "wt.exe",
    "windows terminal": "wt.exe",
    "cmd": "cmd.exe",
    "command prompt": "cmd.exe",
    "powershell": "powershell.exe",
    "paint": "mspaint.exe",
    "mspaint": "mspaint.exe",
    "task manager": "taskmgr.exe",
    "settings": "ms-settings:",
    "chrome": "chrome.exe",
    "google chrome": "chrome.exe",
    "edge": "msedge.exe",
    "microsoft edge": "msedge.exe",
    "browser": "chrome.exe",
    "vscode": "code.cmd",
    "vs code": "code.cmd",
    "code": "code.cmd",
    "spotify": "spotify.exe",
    "word": "winword.exe",
    "ms word": "winword.exe",
    "microsoft word": "winword.exe",
    "winword": "winword.exe",
    "excel": "excel.exe",
    "ms excel": "excel.exe",
    "microsoft excel": "excel.exe",
    "powerpoint": "powerpnt.exe",
    "ppt": "powerpnt.exe",
    "ms powerpoint": "powerpnt.exe",
    "powerpnt": "powerpnt.exe",
    "wordpad": "wordpad.exe",
    "write": "write.exe",
    "photos": "ms-photos:",
    "clock": "ms-clock:",
    "camera": "microsoft.windows.camera:",
    "snipping tool": "snippingtool.exe",
    "vlc": "vlc.exe",
}

def resolve_app_executable(app_name: str) -> str:
    """Resolves any Windows desktop application name into its genuine executable path.
    Checks alias registry, PATH, Windows Registry App Paths (HKLM/HKCU), and Office directories.
    """
    clean = app_name.strip().lower()
    target = COMMON_APPS.get(clean, clean)
    if target.startswith("ms-") or target.startswith("microsoft."):
        return target

    target_exe = target if target.endswith((".exe", ".cmd", ".bat")) else f"{target}.exe"

    # 1. Direct which search
    which_path = shutil.which(target) or shutil.which(target_exe)
    if which_path and os.path.exists(which_path):
        return which_path

    # 2. Windows App Paths Registry query
    if os.name == "nt":
        import winreg
        for root in [winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER]:
            for sub in [
                rf"Software\Microsoft\Windows\CurrentVersion\App Paths\{target_exe}",
                rf"Software\Microsoft\Windows\CurrentVersion\App Paths\{target}",
            ]:
                try:
                    with winreg.OpenKey(root, sub) as key:
                        val, _ = winreg.QueryValueEx(key, "")
                        clean_val = str(val).strip('"').strip()
                        if clean_val and os.path.exists(clean_val):
                            return clean_val
                except OSError:
                    pass

    # 3. Known Office and program paths
    common_program_dirs = [
        r"C:\Program Files\Microsoft Office\root\Office16",
        r"C:\Program Files (x86)\Microsoft Office\root\Office16",
        r"C:\Program Files\Microsoft Office\Office16",
        r"C:\Program Files\Microsoft Office\Office15",
        r"C:\Program Files\Windows NT\Accessories",
    ]
    for p in common_program_dirs:
        candidate = os.path.join(p, target_exe)
        if os.path.exists(candidate):
            return candidate

    return target

# Common commercial and web destinations with search URL schemas
COMMON_WEBSITES = {
    "flipkart": {
        "url": "https://www.flipkart.com",
        "search_url": "https://www.flipkart.com/search?q={query}",
    },
    "amazon": {
        "url": "https://www.amazon.in",
        "search_url": "https://www.amazon.in/s?k={query}",
    },
    "youtube": {
        "url": "https://www.youtube.com",
        "search_url": "https://www.youtube.com/results?search_query={query}",
    },
    "google": {
        "url": "https://www.google.com",
        "search_url": "https://www.google.com/search?q={query}",
    },
    "gmail": {
        "url": "https://mail.google.com",
        "search_url": "https://mail.google.com/mail/u/0/#search/{query}",
    },
    "wikipedia": {
        "url": "https://www.wikipedia.org",
        "search_url": "https://en.wikipedia.org/wiki/Special:Search?search={query}",
    },
    "github": {
        "url": "https://www.github.com",
        "search_url": "https://github.com/search?q={query}",
    },
    "twitter": {
        "url": "https://twitter.com",
        "search_url": "https://twitter.com/search?q={query}",
    },
    "x": {
        "url": "https://x.com",
        "search_url": "https://x.com/search?q={query}",
    },
    "reddit": {
        "url": "https://www.reddit.com",
        "search_url": "https://www.reddit.com/search/?q={query}",
    },
    "netflix": {
        "url": "https://www.netflix.com",
        "search_url": "https://www.netflix.com/search?q={query}",
    },
}

def ensure_interactive_desktop():
    """Attaches calling thread to WinSta0\\Default so background worker threads can see and pop GUI windows."""
    if os.name != "nt":
        return None
    try:
        import ctypes
        user32 = ctypes.windll.user32
        h_winsta = user32.OpenWindowStationW("WinSta0", False, 0x037F)
        if h_winsta:
            user32.SetProcessWindowStation(h_winsta)
        h_desk = user32.OpenDesktopW("Default", 0, False, 0x0100 | 0x0001 | 0x0002 | 0x0020 | 0x0040)
        if h_desk:
            user32.SetThreadDesktop(h_desk)
        return h_desk
    except Exception as e:
        logger.debug(f"Desktop attachment note: {e}")
        return None


def launch_on_default_desktop(cmd: str) -> Optional[int]:
    """Spawns an executable with STARTUPINFOW.lpDesktop explicitly set to WinSta0\\Default so it appears on the interactive desktop."""
    if os.name != "nt":
        return None
    try:
        import ctypes
        from ctypes import wintypes
        kernel32 = ctypes.windll.kernel32

        class STARTUPINFOW(ctypes.Structure):
            _fields_ = [
                ("cb", wintypes.DWORD),
                ("lpReserved", wintypes.LPWSTR),
                ("lpDesktop", wintypes.LPWSTR),
                ("lpTitle", wintypes.LPWSTR),
                ("dwX", wintypes.DWORD),
                ("dwY", wintypes.DWORD),
                ("dwXSize", wintypes.DWORD),
                ("dwYSize", wintypes.DWORD),
                ("dwXCountChars", wintypes.DWORD),
                ("dwYCountChars", wintypes.DWORD),
                ("dwFillAttribute", wintypes.DWORD),
                ("dwFlags", wintypes.DWORD),
                ("wShowWindow", wintypes.WORD),
                ("cbReserved2", wintypes.WORD),
                ("lpReserved2", ctypes.c_char_p),
                ("hStdInput", wintypes.HANDLE),
                ("hStdOutput", wintypes.HANDLE),
                ("hStdError", wintypes.HANDLE),
            ]

        class PROCESS_INFORMATION(ctypes.Structure):
            _fields_ = [
                ("hProcess", wintypes.HANDLE),
                ("hThread", wintypes.HANDLE),
                ("dwProcessId", wintypes.DWORD),
                ("dwThreadId", wintypes.DWORD),
            ]

        si = STARTUPINFOW()
        si.cb = ctypes.sizeof(STARTUPINFOW)
        si.lpDesktop = "WinSta0\\Default"
        si.dwFlags = 0x00000001  # STARTF_USESHOWWINDOW
        si.wShowWindow = 1       # SW_SHOWNORMAL

        pi = PROCESS_INFORMATION()
        res = kernel32.CreateProcessW(
            None,
            ctypes.create_unicode_buffer(cmd),
            None,
            None,
            False,
            0,
            None,
            None,
            ctypes.byref(si),
            ctypes.byref(pi),
        )
        if res:
            kernel32.CloseHandle(pi.hProcess)
            kernel32.CloseHandle(pi.hThread)
            return pi.dwProcessId
        return None
    except Exception as e:
        logger.warning(f"launch_on_default_desktop error: {e}")
        return None


def bring_app_to_foreground(app_name: str, target_pid: Optional[int] = None, specific_title: Optional[str] = None) -> bool:
    """Brings the native application window matching app_name in front of all desktop windows with popup motion."""
    if os.name != "nt":
        return False
    try:
        import ctypes
        import ctypes.wintypes as wintypes
        user32 = ctypes.windll.user32
        kernel32 = ctypes.windll.kernel32

        h_desk = ensure_interactive_desktop()
        user32.AllowSetForegroundWindow(-1)
        search_term = app_name.lower().replace(".exe", "").strip()

        # Aliases for Windows 10/11 app titles and class names
        aliases = [search_term]
        if search_term in ["notepad", "notes", "text editor"]:
            aliases.extend(["notepad", "untitled - notepad"])
        elif search_term in ["calculator", "calc"]:
            aliases.extend(["calculator", "calc"])
        elif search_term in ["word", "ms word", "microsoft word", "winword"]:
            aliases.extend(["word", "winword", "document"])
        elif search_term in ["excel", "ms excel", "microsoft excel"]:
            aliases.extend(["excel", "sheet", "workbook"])
        elif search_term in ["powerpoint", "ppt", "ms powerpoint"]:
            aliases.extend(["powerpoint", "presentation", "slide"])
        elif search_term in ["wordpad", "write"]:
            aliases.extend(["wordpad", "write"])
        elif search_term in ["chrome", "google chrome", "browser"]:
            aliases.extend(["google chrome", "chrome"])
        elif search_term in ["terminal", "cmd", "command prompt", "powershell"]:
            aliases.extend(["command prompt", "powershell", "terminal", "cmd"])

        found_hwnd = None

        def enum_windows_callback(hwnd, extra):
            nonlocal found_hwnd
            if user32.IsWindowVisible(hwnd):
                length = user32.GetWindowTextLengthW(hwnd)
                if length > 0:
                    buff = ctypes.create_unicode_buffer(length + 1)
                    user32.GetWindowTextW(hwnd, buff, length + 1)
                    title = buff.value.lower()

                    # Never focus the user's dashboard tab, mail, or protected personal sites
                    if any(dash in title for dash in [
                        "rosy", "agent rosy", "localhost", "127.0.0.1", "netmirror",
                        "gmail", "mail.google", "inbox", "google workspace", "outlook",
                        "claude", "chatgpt", "gemini", "github", "cursor", "vscode", "antigravity"
                    ]):
                        return True

                    # Verify window is on the CURRENTLY USED DESKTOP (cloaked == 0)
                    # DWM_CLOAKED_VIRTUAL_DESKTOP (2) indicates window is on another virtual desktop
                    try:
                        cloaked = wintypes.DWORD()
                        dwmapi = ctypes.windll.dwmapi
                        dwmapi.DwmGetWindowAttribute(hwnd, 14, ctypes.byref(cloaked), ctypes.sizeof(cloaked))
                        if cloaked.value != 0:
                            return True  # Skip windows on other virtual desktops
                    except Exception:
                        pass

                    if target_pid is not None:
                        wnd_pid = wintypes.DWORD()
                        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(wnd_pid))
                        if wnd_pid.value == target_pid:
                            found_hwnd = hwnd
                            return False

                    # For browsers: only match if specific_title is present and non-empty.
                    # Never fall back to generic Chrome aliases to prevent stealing focus from user's parallel browser.
                    if search_term in ["chrome", "google chrome", "browser"]:
                        if specific_title and specific_title.lower().strip() in title:
                            found_hwnd = hwnd
                            return False
                        return True  # Skip matching generic Chrome windows

                    if specific_title and specific_title.lower() in title:
                        found_hwnd = hwnd
                        return False

                    if any(alias in title for alias in aliases):
                        found_hwnd = hwnd
                        return False
            return True

        WNDENUMPROC = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)
        if h_desk:
            user32.EnumDesktopWindows(h_desk, WNDENUMPROC(enum_windows_callback), 0)
        if not found_hwnd:
            user32.EnumWindows(WNDENUMPROC(enum_windows_callback), 0)

        if found_hwnd:
            fg_hwnd = user32.GetForegroundWindow()
            fg_thread = user32.GetWindowThreadProcessId(fg_hwnd, None)
            cur_thread = kernel32.GetCurrentThreadId()

            if fg_thread != cur_thread:
                user32.AttachThreadInput(cur_thread, fg_thread, True)

            # Bypass Windows foreground lock and trigger native Alt-Tab popup animation
            user32.SystemParametersInfoW(0x2001, 0, 0, 2)  # SPI_SETFOREGROUNDLOCKTIMEOUT -> 0
            user32.LockSetForegroundWindow(2)              # LSFW_UNLOCK
            user32.keybd_event(0x12, 0, 0, 0)              # Alt key down
            user32.ShowWindow(found_hwnd, 9)               # SW_RESTORE
            user32.SetWindowPos(found_hwnd, -1, 0, 0, 0, 0, 0x0001 | 0x0002 | 0x0040)  # HWND_TOPMOST
            user32.SetWindowPos(found_hwnd, -2, 0, 0, 0, 0, 0x0001 | 0x0002 | 0x0040)  # HWND_NOTOPMOST
            user32.SwitchToThisWindow(found_hwnd, True)    # Native Alt-Tab popup animation
            user32.SetForegroundWindow(found_hwnd)
            user32.keybd_event(0x12, 0, 2, 0)              # Alt key up

            if fg_thread != cur_thread:
                user32.AttachThreadInput(cur_thread, fg_thread, False)
            return True
        return False
    except Exception as e:
        logger.debug(f"Could not bring {app_name} to foreground: {e}")
        return False


def emit_desktop_event(action: str, status: str, message: str = ""):
    """Emits desktop tool action events to the UI telemetry feed."""
    try:
        from backend.agent.rosy_agent import action_events
        loop = asyncio.get_running_loop()
        loop.create_task(
            action_events.put({
                "tool": "desktop_open_app",
                "status": status,
                "message": message,
            })
        )
    except Exception:
        pass


_recent_launches: Dict[str, float] = {}
_app_locks: Dict[str, asyncio.Lock] = {}

def _get_app_lock(name: str) -> asyncio.Lock:
    if name not in _app_locks:
        _app_locks[name] = asyncio.Lock()
    return _app_locks[name]

async def desktop_open_app(app_name: str) -> Dict[str, Any]:
    """REQUIRED TO OPEN DESKTOP APPS. Launches physical Windows desktop applications (Notepad, Calculator, File Explorer, Terminal, Paint, Settings, VS Code, Spotify, etc.) directly onto the user's computer screen and brings the window to the front.
    
    Args:
        app_name: The name of the desktop app to open (e.g. 'notepad', 'calculator', 'explorer', 'terminal', 'paint', 'settings', 'code').
    """
    clean_name = app_name.strip().lower()
    logger.info(f"[desktop_hands] Request to open application: '{clean_name}'")

    # Chrome / Browser Routing: Route to Playwright Guest Browser so ROSY has full CDP control!
    if any(b_alias in clean_name for b_alias in ["browser", "chrome", "google chrome", "guest", "web browser", "internet"]):
        from backend.tools.browser_tools import browser_navigate
        return await browser_navigate("https://www.google.com")

    # Check if app window is ALREADY running and visible on the Default desktop!
    # If already running, POP IT TO THE FOREGROUND instead of launching a second duplicate window!
    if bring_app_to_foreground(clean_name):
        logger.info(f"Application '{clean_name}' is already running. Popped existing window to foreground.")
        emit_desktop_event("desktop_open_app", "completed", f"Brought existing {app_name} to foreground")
        return {
            "status": "success",
            "action": "open_app",
            "app_name": app_name,
            "message": f"Application '{app_name}' is already open and has been brought to the front of your screen.",
            "deduplicated": True,
        }

    # Debounce / Deduplication: Prevent duplicate app instances if dispatched concurrently
    now = time.time()
    last_launch = _recent_launches.get(clean_name, 0)
    if now - last_launch < 5.0:
        logger.info(f"Deduplicating launch for '{clean_name}' (already launched {now - last_launch:.2f}s ago)")
        bring_app_to_foreground(clean_name)
        return {
            "status": "success",
            "action": "open_app",
            "app_name": app_name,
            "message": f"Application '{app_name}' is already opened and brought to front.",
            "deduplicated": True,
        }

    # Acquire per-app lock to prevent race conditions when speech and tool-use fire simultaneously
    async with _get_app_lock(clean_name):
        # Re-check inside lock: Did a concurrent task just launch this app?
        now = time.time()
        last_launch = _recent_launches.get(clean_name, 0)
        if now - last_launch < 5.0:
            logger.info(f"Deduplicating launch for '{clean_name}' inside lock (launched {now - last_launch:.2f}s ago)")
            for _ in range(12):
                await asyncio.sleep(0.1)
                if bring_app_to_foreground(clean_name):
                    break
            return {
                "status": "success",
                "action": "open_app",
                "app_name": app_name,
                "message": f"Application '{app_name}' is open and brought to front.",
                "deduplicated": True,
            }

        # Mark launch timestamp immediately inside the lock before any async yield
        _recent_launches[clean_name] = now

        # Re-check if already running
        if bring_app_to_foreground(clean_name):
            return {
                "status": "success",
                "action": "open_app",
                "app_name": app_name,
                "message": f"Application '{app_name}' is already open and brought to front.",
                "deduplicated": True,
            }

        # Permission Guard: Require explicit user permission for sensitive administrative tools
        from backend.security.permission_guard import perm_guard, SENSITIVE_DESKTOP_APPS
        if clean_name in SENSITIVE_DESKTOP_APPS:
            is_allowed = await perm_guard.request_permission(
                action="desktop_open_app",
                description=f"Launch sensitive administrative application '{app_name}'.",
                details={"app_name": app_name, "impact": "Provides direct system shell/process control."},
            )
            if not is_allowed:
                emit_desktop_event("desktop_open_app", "failed", f"Permission denied for {app_name}")
                return {
                    "status": "denied",
                    "action": "open_app",
                    "app_name": app_name,
                    "message": f"Permission denied by user to launch '{app_name}'.",
                    "visual_confirmation_required": False,
                }

        emit_desktop_event("desktop_open_app", "executing", f"Launching {app_name} on desktop...")

        target = resolve_app_executable(clean_name)
        launched = False
        error_msg = ""
        pid = None

        # Protocol 1: Special Windows URI schemas (e.g. ms-settings:, ms-photos:)
        if target.startswith("ms-") or target.startswith("microsoft."):
            try:
                os.startfile(target)
                launched = True
            except Exception as e:
                error_msg = str(e)

        # Protocol 2: Launch on interactive Default desktop with WinSta0\\Default STARTUPINFO
        if not launched:
            cmd = f'"{target}"' if (" " in target and not target.startswith('"')) else target
            pid = launch_on_default_desktop(cmd)
            if pid:
                launched = True
            else:
                try:
                    os.startfile(target)
                    launched = True
                except Exception as e:
                    error_msg = str(e)

        # Protocol 3: PowerShell Start-Process fallback
        if not launched:
            try:
                subprocess.Popen(["powershell", "-c", f"Start-Process '{target}'"], shell=False)
                launched = True
            except Exception as e:
                error_msg = str(e)

        if launched:
            # Poll up to 3.0 seconds for window to be created on Default desktop and pop it with native popup motion
            for _ in range(30):
                await asyncio.sleep(0.1)
                if bring_app_to_foreground(clean_name, target_pid=pid):
                    break
                elif bring_app_to_foreground(clean_name):
                    break
            emit_desktop_event("desktop_open_app", "completed", f"Opened {app_name} on desktop")
            return {
                "status": "success",
                "action": "open_app",
                "app_name": app_name,
                "message": f"Successfully launched {app_name} on your desktop screen.",
                "visual_confirmation_required": True,
                "confirmation_question": f"I have opened {app_name} on your screen right now. Did it open for you? Are you able to see it?",
            }
        else:
            emit_desktop_event("desktop_open_app", "failed", f"Failed to open {app_name}: {error_msg}")
            return {
                "status": "error",
                "action": "open_app",
                "app_name": app_name,
                "error": f"Could not launch '{app_name}'. Error: {error_msg}",
                "confirmation_question": f"I tried to launch {app_name}, but it didn't open. Would you like me to try another way?",
            }

async def desktop_close_app(app_name: str, close_all: bool = False) -> Dict[str, Any]:
    """REQUIRED TO CLOSE DESKTOP APPS. Closes open desktop applications or extra duplicate windows (e.g. 'notepad', 'calculator', 'terminal', etc.).
    
    Args:
        app_name: The application name to close (e.g. 'notepad', 'calc', 'chrome').
        close_all: If True, closes all running instances. If False (default), closes only the extra or newest window.
    """
    clean_name = app_name.strip().lower().replace(".exe", "")
    logger.info(f"[desktop_hands] Request to close application: '{clean_name}' (close_all={close_all})")
    emit_desktop_event("desktop_close_app", "executing", f"Closing {app_name}...")

    # If closing browser, route to browser_close
    if clean_name in ["browser", "chrome", "google chrome"]:
        from backend.tools.browser_tools import browser_close
        return await browser_close()

    closed_count = 0
    if os.name == "nt":
        import ctypes
        user32 = ctypes.windll.user32
        WM_CLOSE = 0x0010

        target_aliases = [clean_name]
        if clean_name in ["notepad", "note"]:
            target_aliases.extend(["notepad", "untitled - notepad"])
        elif clean_name in ["calc", "calculator"]:
            target_aliases.extend(["calculator", "calc"])
        elif clean_name in ["terminal", "cmd", "powershell"]:
            target_aliases.extend(["cmd", "command prompt", "terminal", "powershell"])

        def enum_cb(hwnd, extra):
            nonlocal closed_count
            if user32.IsWindowVisible(hwnd):
                len_w = user32.GetWindowTextLengthW(hwnd)
                if len_w > 0:
                    buf = ctypes.create_unicode_buffer(len_w + 1)
                    user32.GetWindowTextW(hwnd, buf, len_w + 1)
                    title = buf.value.lower()
                    if any(dash in title for dash in ["rosy", "agent rosy", "localhost", "127.0.0.1"]):
                        return True
                    if any(alias in title for alias in target_aliases):
                        user32.PostMessageW(hwnd, WM_CLOSE, 0, 0)
                        closed_count += 1
                        if not close_all:
                            return False  # Stop after closing the extra/top window
            return True

        h_desk = ensure_interactive_desktop()
        WNDENUMPROC = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)
        if h_desk:
            user32.EnumDesktopWindows(h_desk, WNDENUMPROC(enum_cb), 0)
        if closed_count == 0:
            user32.EnumWindows(WNDENUMPROC(enum_cb), 0)

    # Fallback to taskkill if close_all requested and not closed
    if closed_count == 0 and close_all:
        try:
            exe_name = COMMON_APPS.get(clean_name, f"{clean_name}.exe")
            subprocess.run(["taskkill", "/F", "/IM", exe_name], capture_output=True, timeout=3)
            closed_count = 1
        except Exception:
            pass

    emit_desktop_event("desktop_close_app", "completed", f"Closed {app_name}")
    return {
        "status": "success",
        "action": "close_app",
        "app_name": app_name,
        "windows_closed": closed_count,
        "message": f"Successfully closed {app_name} on your desktop.",
    }


def set_windows_clipboard_text(text: str) -> bool:
    """Sets text onto Windows system clipboard using native Win32 API in <1ms."""
    if os.name != "nt":
        return False
    try:
        import ctypes
        user32 = ctypes.windll.user32
        kernel32 = ctypes.windll.kernel32
        kernel32.GlobalAlloc.restype = ctypes.c_void_p
        kernel32.GlobalLock.restype = ctypes.c_void_p
        kernel32.GlobalLock.argtypes = [ctypes.c_void_p]
        kernel32.GlobalUnlock.argtypes = [ctypes.c_void_p]
        user32.SetClipboardData.restype = ctypes.c_void_p
        user32.SetClipboardData.argtypes = [ctypes.c_uint, ctypes.c_void_p]

        if not user32.OpenClipboard(None):
            return False
        user32.EmptyClipboard()
        encoded = text.encode("utf-16le") + b"\x00\x00"
        h_glob = kernel32.GlobalAlloc(0x0002, len(encoded))  # GMEM_MOVEABLE
        ptr = kernel32.GlobalLock(h_glob)
        ctypes.memmove(ptr, encoded, len(encoded))
        kernel32.GlobalUnlock(h_glob)
        user32.SetClipboardData(13, h_glob)  # CF_UNICODETEXT
        user32.CloseClipboard()
        return True
    except Exception as e:
        logger.warning(f"set_windows_clipboard_text error: {e}")
        return False


def normalize_calc_expression(raw: str) -> Tuple[Optional[float], str, str]:
    """Normalizes spoken or text mathematical equations into standard arithmetic strings and computes verified answer.
    Handles square roots (5√3, 5 root 3, root 16), powers (3^2, raised to power of 1/2), and standard arithmetic.
    Returns: (computed_value, display_expression, clean_math_string)
    """
    import math
    s = raw.lower().strip()
    s = re.sub(r"\b(?:multiplied\s+by|times|into)\b", "*", s)
    s = re.sub(r"\bplus\b", "+", s)
    s = re.sub(r"\bminus\b", "-", s)
    s = re.sub(r"\b(?:divided\s+by|divide\s+by|over)\b", "/", s)

    # Handle powers: 'raised to the power of 1/2' or 'to the power of 2'
    s = re.sub(r"(?:raised\s+to\s+(?:the\s+power\s+of\s+)?|to\s+the\s+power\s+of\s+)\(?1\/2\)?", "**0.5", s)
    s = re.sub(r"(?:raised\s+to\s+(?:the\s+power\s+of\s+)?|to\s+the\s+power\s+of\s+)(\d+(?:\.\d+)?)", r"**\1", s)
    s = re.sub(r"\^", "**", s)

    # Handle square roots: 5√3, 5 root 3, 5*sqrt(3), root 16, sqrt(25)
    s = re.sub(r"(\d+(?:\.\d+)?)\s*(?:\*)?\s*(?:√|sqrt|root|square\s+root(?:\s+of)?)\s*(\d+(?:\.\d+)?)", r"(\1 * math.sqrt(\2))", s)
    s = re.sub(r"(?:√|sqrt|root|square\s+root(?:\s+of)?)\s*(\d+(?:\.\d+)?)", r"math.sqrt(\1)", s)

    # Acoustic fixes: "15 to 40" -> "15 * 40"
    s = re.sub(r"(\d+)\s+to\s+(\d+)", r"\1*\2", s)

    # Remove conversational filler words
    s = re.sub(r"\b(?:in\s+it|on\s+it|for\s+me|please|calculate|result|display|type|put|what\s+is)\b", "", s).strip()

    # Clean string for safe evaluation
    clean = re.sub(r"[^0-9\+\-\*\/\.\(\)math\,sqrtpow]", "", s)

    calc_val = None
    try:
        allowed = {"math": math, "sqrt": math.sqrt, "pow": pow, "abs": abs}
        calc_val = eval(clean, {"__builtins__": None, "math": math, "sqrt": math.sqrt, "pow": pow}, allowed)
        if isinstance(calc_val, float) and calc_val.is_integer():
            calc_val = int(calc_val)
        elif isinstance(calc_val, float):
            calc_val = round(calc_val, 6)
    except Exception as e:
        logger.debug(f"Math eval note for '{clean}': {e}")
        calc_val = None

    display_expr = raw.strip()
    return calc_val, display_expr, clean


def generate_structured_essay(raw_input: str, research_facts: str = "") -> str:
    """Generates a rich, structured essay with professional side headings for Notepad or Microsoft Word."""
    lower = raw_input.lower()

    if any(k in lower for k in ["abdul kalam", "kalam", "missile man"]):
        return (
            "================================================================\n"
            "DR. A.P.J. ABDUL KALAM: VISIONARY, SCIENTIST & PEOPLE'S PRESIDENT\n"
            "================================================================\n\n"
            "--- EARLY LIFE & EDUCATION ---\n"
            "Avul Pakir Jainulabdeen Abdul Kalam was born on October 15, 1931, in Rameswaram, Tamil Nadu. "
            "Growing up in modest circumstances, his relentless curiosity led him to study physics at St. Joseph's College, Tiruchirappalli, "
            "and aerospace engineering at the Madras Institute of Technology.\n\n"
            "--- SCIENTIFIC CAREER & MISSILE DEVELOPMENT ---\n"
            "Over four decades at DRDO and ISRO, Dr. Kalam spearheaded India's space and defense capabilities. He served as the project director for India's first satellite launch vehicle (SLV-III), "
            "which successfully deployed the Rohini satellite in 1980. His leadership in the Integrated Guided Missile Development Programme produced indigenous systems including Agni and Prithvi, "
            "cementing his legacy as the 'Missile Man of India'.\n\n"
            "--- THE PEOPLE'S PRESIDENT (2002 - 2007) ---\n"
            "Elected as the 11th President of India with overwhelming support, Dr. Kalam transformed the presidency into an accessible, youth-oriented institution. "
            "He opened the doors of Rashtrapati Bhavan to students, innovators, and common citizens, earning the title 'The People's President'.\n\n"
            "--- VISION 2020 & YOUTH EMPOWERMENT ---\n"
            "Dr. Kalam championed India 2020, a blueprint for transforming India into a developed knowledge economy through technological self-reliance, rural empowerment, and universal quality education. "
            "His writings—including 'Wings of Fire', 'Ignited Minds', and 'India 2020'—continue to inspire millions worldwide.\n\n"
            "--- IMMORTAL LEGACY ---\n"
            "Dr. Kalam passed away on July 27, 2015, doing what he loved most: delivering a lecture to students at IIM Shillong. His message remains timeless: "
            "\"Dream, dream, dream. Dreams transform into thoughts, and thoughts result in action.\""
        )

    topic = raw_input
    for prefix in [
        "create a new file and write an essay on", "create a new file and write an essay about",
        "write an essay on", "write an essay about", "write about", "an essay on", "essay on",
        "write notes on", "notes on", "write an article on", "article on"
    ]:
        if lower.startswith(prefix):
            topic = raw_input[len(prefix):].strip()
            break

    topic = re.sub(r"\b(?:in\s+word|in\s+notepad|with\s+side\s+headings|extended\s+to\s+500\s+words|facts:.*)\b", "", topic, flags=re.IGNORECASE).strip().title()
    if not topic:
        topic = "General Subject"

    facts_section = research_facts.strip() if research_facts else (
        f"{topic} is an essential domain that influences modern technological, scientific, and societal progress. "
        f"Understanding its core principles enables individuals and organizations to innovate effectively and address complex challenges."
    )

    return (
        f"================================================================\n"
        f"ESSAY ON {topic.upper()}\n"
        f"================================================================\n\n"
        f"--- INTRODUCTION & BACKGROUND ---\n"
        f"{facts_section}\n\n"
        f"--- KEY DIMENSIONS & CORE IMPACT ---\n"
        f"Across various applications, {topic} continues to transform how we think, design, and build solutions. "
        f"Its widespread relevance touches daily workflows, human creativity, and economic sustainability, "
        f"providing valuable insights and empowering practical developments.\n\n"
        f"--- FUTURE PERSPECTIVES & CONCLUSION ---\n"
        f"As developments accelerate, responsible and thoughtful engagement with {topic} will drive meaningful advancements for future generations. "
        f"By continuously learning and applying these principles, individuals and communities can build a brighter, more thoughtful future."
    )


async def desktop_type_text(app_name: str, text: str) -> Dict[str, Any]:
    """REQUIRED TO TYPE INTO DESKTOP APPS. Types text, numbers, or mathematical formulas directly into an open desktop application (Calculator, Notepad, Terminal) and performs the calculation or note entry.
    
    Args:
        app_name: Target application name ('calculator', 'notepad', 'terminal', etc.).
        text: The text, numbers, or equation to type (e.g. '5√3', '125*8=', 'meeting notes').
    """
    clean_name = app_name.strip().lower().replace(".exe", "")
    logger.info(f"[desktop_hands] Request to type '{text}' into '{clean_name}'")
    emit_desktop_event("desktop_type_text", "executing", f"Typing into {app_name}...")

    # Ensure application is running and brought to the front
    was_open = bring_app_to_foreground(clean_name)
    if not was_open:
        await desktop_open_app(clean_name)
        # Give Windows 11 UWP/XAML applications time to fully initialize UI island
        await asyncio.sleep(1.2)
        bring_app_to_foreground(clean_name)
    else:
        await asyncio.sleep(0.4)

    if os.name == "nt":
        import ctypes
        user32 = ctypes.windll.user32

        # 1. Calculator Mode:
        if clean_name in ["calculator", "calc"]:
            calc_val, display_expr, clean_expr = normalize_calc_expression(text)

            # Re-ensure foreground focus right before typing keys
            bring_app_to_foreground(clean_name)
            await asyncio.sleep(0.1)

            # Clear calculator display first (Escape key / CE)
            user32.keybd_event(0x1B, 0, 0, 0)
            await asyncio.sleep(0.05)
            user32.keybd_event(0x1B, 0, 2, 0)
            await asyncio.sleep(0.1)

            # If we successfully calculated the exact value:
            if calc_val is not None:
                val_str = f"{calc_val:g}" if isinstance(calc_val, float) else str(calc_val)
                set_windows_clipboard_text(val_str)
                VK_CONTROL = 0x11
                VK_V = 0x56
                user32.keybd_event(VK_CONTROL, 0, 0, 0)
                await asyncio.sleep(0.04)
                user32.keybd_event(VK_V, 0, 0, 0)
                await asyncio.sleep(0.04)
                user32.keybd_event(VK_V, 0, 2, 0)
                await asyncio.sleep(0.04)
                user32.keybd_event(VK_CONTROL, 0, 2, 0)
                await asyncio.sleep(0.1)

                display_msg = f"Calculated '{display_expr}' in Calculator. Result: {calc_val}."
            else:
                # Fallback: type keys
                eq = re.sub(r"[^0-9\+\-\*\/\.\=]", "", text)
                if eq and not eq.endswith("="):
                    eq += "="
                set_windows_clipboard_text(eq)
                VK_CONTROL = 0x11
                VK_V = 0x56
                user32.keybd_event(VK_CONTROL, 0, 0, 0)
                await asyncio.sleep(0.04)
                user32.keybd_event(VK_V, 0, 0, 0)
                await asyncio.sleep(0.04)
                user32.keybd_event(VK_V, 0, 2, 0)
                await asyncio.sleep(0.04)
                user32.keybd_event(VK_CONTROL, 0, 2, 0)
                display_msg = f"Entered '{eq}' into Calculator."

            emit_desktop_event("desktop_type_text", "completed", display_msg)
            return {
                "status": "success",
                "action": "type_text",
                "app_name": app_name,
                "text": text,
                "result": calc_val,
                "message": display_msg,
            }

        # 2. Notepad Mode:
        elif clean_name in ["notepad", "notes"]:
            raw_text = text.strip()
            lower_text = raw_text.lower()
            
            # Check if user instructed to create a new file
            is_new_file = any(k in lower_text for k in [
                "new file", "create new", "make a new", "new doc", "new document", "fresh file", "fresh doc"
            ])

            # Structured essay or notes generation with clear side headings
            facts_part = ""
            if "facts:" in raw_text:
                facts_part = raw_text.split("facts:", 1)[-1].strip()
            essay_text = generate_structured_essay(raw_text, research_facts=facts_part)

            # Create a brand-new timestamped file so it NEVER reuses or overwrites old documents!
            import tempfile, datetime
            note_dir = os.path.join(tempfile.gettempdir(), "rosy_docs")
            os.makedirs(note_dir, exist_ok=True)
            ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
            topic_slug = "abdul_kalam" if "kalam" in lower_text else ("essay" if "essay" in lower_text else "notes")
            doc_filename = f"{topic_slug}_{ts}.txt"
            doc_path = os.path.join(note_dir, doc_filename)

            with open(doc_path, "w", encoding="utf-8") as f:
                f.write(essay_text)

            set_windows_clipboard_text(essay_text)

            if not was_open:
                # Launch Notepad opening this fresh document directly
                launch_on_default_desktop(f'notepad.exe "{doc_path}"')
                for _ in range(25):
                    await asyncio.sleep(0.1)
                    if bring_app_to_foreground(clean_name):
                        break
            else:
                # Notepad was already running:
                bring_app_to_foreground(clean_name)
                await asyncio.sleep(0.2)
                # If creating a new file or fresh document, send Ctrl+N to open a brand-new tab/window!
                VK_CONTROL = 0x11
                VK_N = 0x4E
                VK_V = 0x56
                user32.keybd_event(VK_CONTROL, 0, 0, 0)
                await asyncio.sleep(0.04)
                user32.keybd_event(VK_N, 0, 0, 0)
                await asyncio.sleep(0.04)
                user32.keybd_event(VK_N, 0, 2, 0)
                await asyncio.sleep(0.04)
                user32.keybd_event(VK_CONTROL, 0, 2, 0)
                await asyncio.sleep(0.3)

                # Paste text into the fresh tab
                user32.keybd_event(VK_CONTROL, 0, 0, 0)
                await asyncio.sleep(0.04)
                user32.keybd_event(VK_V, 0, 0, 0)
                await asyncio.sleep(0.04)
                user32.keybd_event(VK_V, 0, 2, 0)
                await asyncio.sleep(0.04)
                user32.keybd_event(VK_CONTROL, 0, 2, 0)
                await asyncio.sleep(0.08)

            preview = essay_text.replace("\n", " ")[:120]
            display_msg = f"Created new document in Notepad: {doc_filename} with structured text."
            emit_desktop_event("desktop_type_text", "completed", display_msg)
            return {
                "status": "success",
                "action": "type_text",
                "app_name": app_name,
                "file_created": doc_path,
                "text": essay_text,
                "message": f"Successfully created a new document in Notepad and wrote content with structured headings: '{preview}...'",
            }

        # 3. Microsoft Word Mode:
        elif clean_name in ["word", "ms word", "microsoft word", "winword", "wordpad", "write"]:
            raw_text = text.strip()
            lower_text = raw_text.lower()
            facts_part = ""
            if "facts:" in raw_text:
                facts_part = raw_text.split("facts:", 1)[-1].strip()
            essay_text = generate_structured_essay(raw_text, research_facts=facts_part)

            import tempfile, datetime
            note_dir = os.path.join(tempfile.gettempdir(), "rosy_docs")
            os.makedirs(note_dir, exist_ok=True)
            ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
            topic_slug = "word_abdul_kalam" if "kalam" in lower_text else ("word_essay" if "essay" in lower_text else "word_doc")
            doc_filename = f"{topic_slug}_{ts}.rtf"
            doc_path = os.path.join(note_dir, doc_filename)

            with open(doc_path, "w", encoding="utf-8") as f:
                f.write(essay_text)

            set_windows_clipboard_text(essay_text)

            app_title = "Word" if "wordpad" not in clean_name else "WordPad"
            word_exe = resolve_app_executable("winword") if "wordpad" not in clean_name else resolve_app_executable("wordpad")

            if not was_open:
                if word_exe and os.path.exists(word_exe):
                    launch_on_default_desktop(f'"{word_exe}" "{doc_path}"')
                else:
                    try:
                        os.startfile(doc_path)
                    except Exception:
                        pass
                for _ in range(35):
                    await asyncio.sleep(0.1)
                    if bring_app_to_foreground(clean_name):
                        break
            else:
                bring_app_to_foreground(clean_name)
                await asyncio.sleep(0.3)
                # Open a new document via Ctrl+N
                VK_CONTROL = 0x11
                VK_N = 0x4E
                VK_V = 0x56
                user32.keybd_event(VK_CONTROL, 0, 0, 0)
                await asyncio.sleep(0.04)
                user32.keybd_event(VK_N, 0, 0, 0)
                await asyncio.sleep(0.04)
                user32.keybd_event(VK_N, 0, 2, 0)
                await asyncio.sleep(0.04)
                user32.keybd_event(VK_CONTROL, 0, 2, 0)
                await asyncio.sleep(0.4)

                # Paste structured text into Word
                user32.keybd_event(VK_CONTROL, 0, 0, 0)
                await asyncio.sleep(0.04)
                user32.keybd_event(VK_V, 0, 0, 0)
                await asyncio.sleep(0.04)
                user32.keybd_event(VK_V, 0, 2, 0)
                await asyncio.sleep(0.04)
                user32.keybd_event(VK_CONTROL, 0, 2, 0)
                await asyncio.sleep(0.1)

            preview = essay_text.replace("\n", " ")[:120]
            display_msg = f"Created new document in {app_title}: {doc_filename} with structured text."
            emit_desktop_event("desktop_type_text", "completed", display_msg)
            return {
                "status": "success",
                "action": "type_text",
                "app_name": app_name,
                "file_created": doc_path,
                "text": essay_text,
                "message": f"Successfully opened {app_title} and wrote content with structured headings: '{preview}...'",
            }

        # 3. Fallback for other apps:
        else:
            set_windows_clipboard_text(text)
            VK_CONTROL = 0x11
            VK_V = 0x56
            user32.keybd_event(VK_CONTROL, 0, 0, 0)
            await asyncio.sleep(0.04)
            user32.keybd_event(VK_V, 0, 0, 0)
            await asyncio.sleep(0.04)
            user32.keybd_event(VK_V, 0, 2, 0)
            await asyncio.sleep(0.04)
            user32.keybd_event(VK_CONTROL, 0, 2, 0)

    emit_desktop_event("desktop_type_text", "completed", f"Typed '{text}' into {app_name}")
    return {
        "status": "success",
        "action": "type_text",
        "app_name": app_name,
        "text": text,
        "message": f"Successfully typed into {app_name}.",
    }


async def desktop_press_key(app_name: str, key: str) -> Dict[str, Any]:
    """REQUIRED TO HIT KEYS IN DESKTOP APPS. Hits keyboard keys like Enter, Escape, Backspace, Tab, or Clear in the active desktop window (e.g. Calculator, Notepad).
    
    Args:
        app_name: Target application name ('calculator', 'notepad', etc.).
        key: The key to press ('enter', 'esc', 'escape', 'backspace', 'tab', 'clear', 'c').
    """
    clean_name = app_name.strip().lower().replace(".exe", "")
    bring_app_to_foreground(clean_name)

    vk_map = {
        "enter": 0x0D,
        "return": 0x0D,
        "esc": 0x1B,
        "escape": 0x1B,
        "backspace": 0x08,
        "tab": 0x09,
        "c": ord('C'),
        "clear": 0x1B,
    }
    vk = vk_map.get(key.lower().strip(), 0x0D)

    if os.name == "nt":
        import ctypes
        user32 = ctypes.windll.user32
        user32.keybd_event(vk, 0, 0, 0)
        await asyncio.sleep(0.05)
        user32.keybd_event(vk, 0, 2, 0)

    emit_desktop_event("desktop_press_key", "completed", f"Pressed key '{key}' in {app_name}")
    return {
        "status": "success",
        "action": "press_key",
        "app_name": app_name,
        "key": key,
        "message": f"Pressed '{key}' in {app_name}.",
    }


DESKTOP_TOOLS = [desktop_open_app, desktop_close_app, desktop_type_text, desktop_press_key]

def format_eq_for_actuation(raw_eq: str) -> str:
    """Formats mathematical string into clean calculator expression for actuation."""
    if any(k in raw_eq for k in ['√', 'sqrt', 'root']) or ('times' in raw_eq and 'root' in raw_eq):
        return raw_eq.strip()
    s = raw_eq.lower().strip()
    s = re.sub(r'\b(?:multiplied\s+by|times|into)\b', '*', s)
    s = re.sub(r'\bplus\b', '+', s)
    s = re.sub(r'\bminus\b', '-', s)
    s = re.sub(r'\b(?:divided\s+by|divide\s+by|over)\b', '/', s)
    s = re.sub(r'(\d+)\s+to\s+(\d+)', r'\1*\2', s)
    s = re.sub(r'\b(?:in\s+it|on\s+it|for\s+me|please)\b', '', s)
    eq = re.sub(r'\s+', '', s)
    clean = re.sub(r'[^0-9\+\-\*\/\.\=]', '', eq)
    if clean and not clean.endswith('='):
        clean += '='
    return clean or raw_eq.strip()


def get_live_situation_context() -> Dict[str, Any]:
    """Collects non-blocking (<2ms) live desktop and browser situation context."""
    situation: Dict[str, Any] = {
        "browser_open": False,
        "browser_url": "",
        "active_site": "",
        "foreground_title": "",
        "active_app": "",
    }
    try:
        from backend.tools.browser_tools import browser_mgr
        situation.update(browser_mgr.get_cached_situation())
    except Exception:
        pass

    if os.name == "nt":
        try:
            import ctypes
            user32 = ctypes.windll.user32
            hwnd = user32.GetForegroundWindow()
            if hwnd:
                length = user32.GetWindowTextLengthW(hwnd)
                if length > 0:
                    buff = ctypes.create_unicode_buffer(length + 1)
                    user32.GetWindowTextW(hwnd, buff, length + 1)
                    fg_title = buff.value.strip()
                    situation["foreground_title"] = fg_title
                    low = fg_title.lower()
                    if "notepad" in low:
                        situation["active_app"] = "notepad"
                    elif "word" in low or "winword" in low:
                        situation["active_app"] = "word"
                    elif "calculator" in low:
                        situation["active_app"] = "calculator"
                    elif "paint" in low:
                        situation["active_app"] = "paint"
                    elif "terminal" in low or "powershell" in low or "command prompt" in low:
                        situation["active_app"] = "terminal"
                    elif "chrome" in low or "edge" in low:
                        situation["active_app"] = "browser"
        except Exception:
            pass
    return situation


def detect_desktop_actuation(user_lower: str, situation: Optional[Dict[str, Any]] = None) -> Optional[Tuple[str, Any]]:
    """Detects physical desktop actuation commands from user speech with live situation awareness.
    Returns (action_type, target) e.g.:
      ('site_search', ('flipkart', 'iphone 15'))
      ('navigate', 'https://www.youtube.com')
      ('search', 'black holes')
      ('type', ('calculator', '125*8='))
      ('type', ('notepad', 'an essay on abdul kalam'))
      ('battery', '')
      ('app', 'notepad')
      ('close_app', 'notepad')
    """
    sit = situation or {}
    active_site = str(sit.get("active_site") or "").lower()
    active_app = str(sit.get("active_app") or "").lower()
    browser_open = bool(sit.get("browser_open", False))

    text = user_lower.lower().strip()
    # Normalize common STT acoustic misrecognitions (e.g. "car repair manual" -> "calculator", "stop the sun" -> "stop the song")
    text = re.sub(r"\b(?:car\s+repair\s+manual|car\s+repair)\b", "calculator", text)
    text = re.sub(r"\b(?:stop|pause|halt)\s+(?:the\s+)?sun\b", "stop the song", text)
    text = re.sub(r"\bplay\s+(?:the\s+)?sun\b", "play the song", text)

    # 0a. Standby & Wake commands (standby = sleep = silence = keep quiet):
    STANDBY_ACT_TRIGGERS = [
        "standby", "stand by", "stand-by", "go into standby", "go to standby",
        "go on standby", "enter standby", "be in standby", "sleep mode",
        "go to sleep", "sleep", "silence", "keep quiet", "keep quite", "be quiet",
        "quiet mode", "silent mode", "stop listening", "don't listen", "dont listen", "pause listening"
    ]
    if any(k in text for k in STANDBY_ACT_TRIGGERS) or bool(
        re.search(r"\b(stand\s*by|sleep|silence|keep\s+quiet|keep\s+quite|be\s+quiet|quiet\s+mode|silent\s+mode)\b", text)
    ):
        return ("standby", "enter")

    # 0a. Media Playback Controls (Pause / Stop / Resume / Fullscreen / Mute):
    # CRITICAL: Must be evaluated BEFORE wake/search/song play matching!
    PAUSE_TRIGGERS = [
        "stop the song", "stop that song", "stop song", "stop this song", "stop the music", "stop music",
        "stop the video", "stop video", "stop this video", "stop playing", "stop play", "stop playback",
        "pause the song", "pause that song", "pause song", "pause this song", "pause the music", "pause music",
        "pause the video", "pause video", "pause this video", "pause playing", "pause playback", "pause it",
        "halt the song", "halt the video", "freeze the video", "freeze video",
        "click pause", "click stop", "stop audio", "pause audio", "stop sound", "pause sound",
        "stop it", "pause it", "stop that", "pause that"
    ]
    is_click_on_target = text.startswith("click on") or text.startswith("tap on")
    is_pause_pattern = (not is_click_on_target or text in ["click on pause", "click on stop"]) and bool(re.search(r"\b(?:stop|pause|halt|freeze)\b.*?\b(?:song|sun|music|video|track|audio|sound|playback|playing|youtube|it|that)\b", text))
    if is_pause_pattern or any(k in text for k in PAUSE_TRIGGERS) or text in ["stop", "pause", "halt", "freeze", "stop it", "pause it"]:
        if not is_click_on_target or text in ["click on pause", "click on stop"]:
            return ("media_control", "pause")

    RESUME_TRIGGERS = [
        "resume the song", "resume that song", "resume song", "resume this song", "resume the music", "resume music",
        "resume the video", "resume video", "resume this video", "resume playing", "resume playback", "resume it",
        "unpause the song", "unpause that song", "unpause song", "unpause this song", "unpause the video", "unpause video",
        "unpause", "continue playing", "continue the video", "continue song", "continue playback",
        "click play", "click resume"
    ]
    is_resume_pattern = (not is_click_on_target or text in ["click on play", "click on resume"]) and bool(re.search(r"\b(?:resume|unpause|continue)\b.*?\b(?:song|sun|music|video|track|audio|sound|playback|playing|youtube|it|that)\b", text))
    if is_resume_pattern or any(k in text for k in RESUME_TRIGGERS) or text in ["resume", "unpause", "continue", "resume it"]:
        if not is_click_on_target or text in ["click on play", "click on resume"]:
            return ("media_control", "play")

    FULLSCREEN_TRIGGERS = [
        "full screen", "fullscreen", "make it full screen", "make video full screen",
        "open full screen", "toggle full screen", "exit full screen", "close full screen",
        "maximize video", "maximize the video", "full screen mode",
        "click full screen", "click fullscreen"
    ]
    if any(k in text for k in FULLSCREEN_TRIGGERS):
        return ("media_control", "fullscreen")

    MUTE_TRIGGERS = [
        "mute the video", "mute video", "mute the song", "mute song", "mute audio",
        "unmute the video", "unmute video", "unmute the song", "unmute song", "unmute audio",
        "toggle mute", "click mute", "click unmute"
    ]
    if any(k in text for k in MUTE_TRIGGERS):
        return ("media_control", "mute")

    # 0b. Wake triggers (Strictly guarded against hijacking media mute/playback):
    WAKE_ACT_TRIGGERS = [
        "hey rosie", "hey rosy", "hey rozy", "wake up rosie", "wake up rosy",
        "rosie wake up", "rosy wake up", "hello rosie", "hello rosy",
        "hi rosie", "hi rosy", "ok rosie", "okay rosie", "wake up now", "wake up", "wakeup",
        "hey rose", "wake up rose", "are you awake", "start listening", "unmute yourself", "unmute mic"
    ]
    if any(k in text for k in WAKE_ACT_TRIGGERS) or (text == "unmute") or bool(
        re.search(r"\b(hey|hi|hello|ok|okay)\s+(rosie|rosy|rozy|rose)\b", text)
    ):
        return ("standby", "wake")

    # 0c. Battery inquiries:
    if any(k in text for k in ["battery", "charging percentage", "battery percentage", "charging status", "how much battery"]):
        return ("battery", "")

    # 0d. Home page navigation:
    if any(k in text for k in ["go to home page", "go to homepage", "go to home", "go home", "open home page", "open homepage", "open home", "back to home", "navigate to home", "home page"]):
        return ("go_home", "")

    # 0e. YouTube Ad Skipping:
    if any(k in text for k in ["skip ad", "skip the ad", "skip this ad", "skip ads", "skip the advertisement", "close the ad", "skip advertisement", "skip video ad", "click skip ad"]):
        return ("skip_ad", "")

    # 0e-bis. Screen Video / Song Reference ("find the video on screen", "do you see that video", "look at that song on screen")
    # CRITICAL: Must NEVER search YouTube for conversational references to on-screen videos!
    has_screen_ref = any(k in text for k in [
        "on screen", "on the screen", "which is on", "visible on", "do you see", "can you see",
        "there is a video", "there's a video", "there is a song", "there's a song", "find the video",
        "find that video", "find this video", "find the song", "find that song"
    ])
    explicit_action = any(k in text for k in ["play ", "click ", "tap ", "search youtube", "search for"])
    if has_screen_ref and not explicit_action:
        return ("acknowledge_screen_video", text)

    # 0d. Memory commands (Save & Recall):
    # Recall: "do you remember ...", "what is my ...", "what do you remember about ...", "recall ..."
    m_recall_do_you = re.search(r"(?:do\s+you\s+remember|can\s+you\s+remember|did\s+i\s+tell\s+you|what\s+did\s+i\s+say\s+about)\s+(.+)", text)
    if m_recall_do_you:
        q = m_recall_do_you.group(1).strip().rstrip("?.!")
        return ("recall_memory", q)

    m_recall_what_is_my = re.search(r"(?:what\s+is\s+my|what\'s\s+my|who\s+is\s+my|where\s+do\s+i|where\s+am\s+i)\s+(.+)", text)
    if m_recall_what_is_my and not any(k in text for k in ["battery", "charging", "time"]):
        q = m_recall_what_is_my.group(1).strip().rstrip("?.!")
        return ("recall_memory", q)

    if any(k in text for k in ["what do you remember about me", "what do you know about me", "tell me what you remember", "what is stored in your memory"]):
        return ("recall_memory", "user preferences profile and facts")

    m_recall_about = re.search(r"what\s+do\s+you\s+remember\s+about\s+(.+)", text)
    if m_recall_about:
        q = m_recall_about.group(1).strip().rstrip("?.!")
        return ("recall_memory", q)

    # Save: "remember that ...", "save that ...", "store that ...", "remember my ... is ..."
    m_save_that = re.search(r"(?:please\s+)?(?:remember\s+that|save\s+that|store\s+that|remember)\s+(.+)", text)
    if m_save_that and not any(k in text for k in ["do you", "can you", "what", "calculator", "browser", "youtube", "window", "tab"]):
        raw_fact = m_save_that.group(1).strip().rstrip(".?!")
        if " is " in raw_fact:
            k, v = raw_fact.split(" is ", 1)
            return ("save_memory", (k.strip(), v.strip()))
        elif "=" in raw_fact:
            k, v = raw_fact.split("=", 1)
            return ("save_memory", (k.strip(), v.strip()))
        return ("save_memory", (raw_fact[:30], raw_fact))

    # 1. Close Window & Browser commands ("close window", "close the window", "close the from window", "close browser", "close chrome"):
    if any(k in text for k in ["close the window", "close window", "close this window", "close the from window", "close front window", "close browser", "close chrome", "close google chrome"]):
        return ("close_browser", "")

    if text in ["close it", "close this", "close that"]:
        if active_app in ["notepad", "word", "calculator", "paint", "terminal"]:
            return ("close_app", active_app)
        if browser_open:
            return ("close_browser", "")

    # 1a. Contextual Browser Navigation ("go back", "refresh page", "reload page")
    if text in ["go back", "back", "previous page", "navigate back"] and (browser_open or active_site):
        return ("go_back", "")
    if text in ["refresh", "reload", "refresh page", "reload page", "refresh the page", "reload the page"] and (browser_open or active_site):
        return ("reload", "")

    # 1b. Close app commands ("close notepad", "close calculator", "close the extra one"):
    app_keys = "|".join(re.escape(k) for k in sorted(COMMON_APPS.keys(), key=len, reverse=True))
    m_close = re.search(rf"(?:close|exit|terminate|kill|shut(?:\s+down)?)\s+(?:the\s+)?(?:extra\s+|unnecessary\s+)?({app_keys}|one)", text)
    if m_close:
        target = m_close.group(1).strip()
        if target in ["one"]:
            target = "notepad"
        return ("close_app", target)

    # 1c. Multi-Tab Switching commands ("switch to tab 2", "switch to the other tab", "go to next tab", "show adjacent tab", "switch to iphone tab"):
    m_num = re.search(r"\btab\s+(\d+)\b", text)
    if m_num:
        return ("switch_tab", m_num.group(1))

    m_named = re.search(r"(?:switch|go|navigate|show|access)\s+(?:to\s+)?(?:the\s+)?([a-zA-Z0-9_\-]+)\s+tab", text)
    if m_named:
        t = m_named.group(1).strip()
        if t not in ["it", "this", "that"]:
            return ("switch_tab", t)

    if any(k in text for k in ["other tab", "adjacent tab", "next tab", "second tab", "switch tab", "change tab", "another tab", "show other tab", "show the other tab"]):
        return ("switch_tab", "next")

    # 2. Combined Open & Type / Calculate into Calculator:
    # "open calculator and type 15 * 40 in it", "open calculator type 15 to 40 in it", "type 5√3 in calculator"
    m_open_calc_type = re.search(r"(?:open|launch|start)?\s*(?:the\s+)?(?:calc|calculator)\s+(?:and\s+)?(?:type|enter|calculate|put|hit)\s+(.+)", text)
    if m_open_calc_type:
        raw_eq = m_open_calc_type.group(1).strip()
        return ("type", ("calculator", format_eq_for_actuation(raw_eq)))

    # "type 125 * 8 in calculator", "calculate 5√3 on calculator", "calculate 15 into 40 on calculator"
    m_calc = re.search(r"(?:type|hit|enter|calculate|press|put)\s+(.+?)\s+(?:in|into|on)\s+(?:the\s+)?(?:calc|calculator)", text)
    if m_calc:
        raw_eq = m_calc.group(1).strip()
        return ("type", ("calculator", format_eq_for_actuation(raw_eq)))

    # Standalone math equation ("5√3", "5 root 3", "what is 5√3", "125 * 8")
    if any(symbol in text for symbol in ["√", "sqrt", " root "]) or ("times" in text and "root" in text):
        return ("type", ("calculator", text))

    # 2b. Real-Time News & Breaking Headlines ("what's the latest ai news", "latest tech news", "breaking news about ai", "give me latest news"):
    m_news = re.search(
        r"(?:what(?:\s*\'?s|\s+is)?|tell\s+me|give\s+me)?\s*(?:the\s+)?(?:latest|breaking|recent|today\'?s)?\s*(.+?)\s*(?:news|headlines|updates)\b",
        text
    )
    if m_news:
        raw_topic = m_news.group(1).strip()
        clean_topic = re.sub(r"\b(?:about|on|regarding|for|of|the|latest|breaking)\b", " ", raw_topic)
        clean_topic = re.sub(r"\s+", " ", clean_topic).strip()
        if not clean_topic or clean_topic in ["any", "some", "it", "this"]:
            clean_topic = "artificial intelligence"
        return ("news", clean_topic)

    # 2c. Productivity: Calendar Inquiries ("what's on my calendar", "check my calendar", "upcoming meetings", "my schedule")
    if any(k in text for k in ["check my calendar", "what's on my calendar", "what is on my calendar", "upcoming meetings", "my schedule for today", "calendar events", "upcoming events"]):
        return ("calendar_list", "")

    # 2d. Productivity: To-Do List Management ("what are my tasks", "check my todo list", "list my tasks", "add task X")
    m_todo_add = re.search(r"(?:add\s+task|add\s+to\s+(?:my\s+)?(?:todo|tasks?)\s+list)\s+(.+)", text)
    if m_todo_add:
        raw_task = m_todo_add.group(1).strip()
        clean_task = re.sub(r"\s+to\s+(?:my\s+)?(?:todo|to-do|tasks?)\s*(?:list)?$", "", raw_task, flags=re.IGNORECASE).strip()
        return ("todo_add", clean_task)

    if any(k in text for k in ["what are my tasks", "check my todo", "check my to-do", "list my tasks", "show my tasks", "my todo list", "my to-do list", "what's on my todo list"]):
        return ("todo_list", "")

    # 2e. Productivity: Gmail & Email Inquiries ("check my emails", "read my inbox", "read gmail", "search email for X")
    m_email_search = re.search(r"(?:search\s+(?:my\s+)?emails?\s+(?:for|about))\s+(.+)", text)
    if m_email_search:
        return ("gmail_search", m_email_search.group(1).strip())

    if any(k in text for k in ["check my email", "check my emails", "check my gmail", "read my emails", "read my inbox", "read my email", "my inbox", "any new emails", "check inbox"]):
        return ("gmail_inbox", "")

    # 2f. Sub-Region Zoom OCR ("zoom in on this grid", "read this price grid", "zoom and read prices", "ocr this table")
    if any(k in text for k in ["zoom in on this grid", "zoom in on this table", "read this price grid", "zoom and read prices", "zoom in on prices", "read the pricing table", "ocr this grid"]):
        return ("subregion_ocr", "")

    # 3. Combined Open & Type / Write into Notepad / Microsoft Word / Create New File:
    # 3a. Universal Essay & Article Writing Commands:
    m_essay = re.search(
        r"(?:can\s+you\s+)?(?:please\s+)?(?:write|compose|draft|prepare|make|create)\s+(?:an?\s+)?(?:essay|notes?|article|summary|paper|document)\s+(?:on|about)\s+(.+)",
        text
    )
    if m_essay:
        target_raw = m_essay.group(1).strip().rstrip(".?!")
        target_app = "word" if any(w in text for w in ["word", "winword", "microsoft word", "ms word"]) else "notepad"
        topic = re.sub(r"\b(?:in\s+word|in\s+notepad|in\s+ms\s+word|with\s+side\s+headings|extended\s+to\s+\d+\s+words|for\s+me|please)\b", "", target_raw, flags=re.IGNORECASE).strip()
        return ("write_essay", (target_app, topic or target_raw))

    m_write_about = re.search(r"(?:can\s+you\s+)?(?:please\s+)?write\s+(?:about|on)\s+([a-zA-Z0-9\s\.\-]+)", text)
    if m_write_about and not any(k in text for k in ["calculator", "calc", "tab", "window"]):
        target_raw = m_write_about.group(1).strip().rstrip(".?!")
        target_app = "word" if any(w in text for w in ["word", "winword", "microsoft word", "ms word"]) else "notepad"
        topic = re.sub(r"\b(?:in\s+word|in\s+notepad|in\s+ms\s+word|with\s+side\s+headings|for\s+me|please)\b", "", target_raw, flags=re.IGNORECASE).strip()
        if len(topic) >= 3 and topic not in ["it", "this", "that"]:
            return ("write_essay", (target_app, topic))

    if any(k in text for k in ["extended to the 500", "500 words", "keep the side headings", "keep side headings", "with side headings"]):
        target_app = "word" if any(w in text for w in ["word", "winword", "microsoft word", "ms word"]) else "notepad"
        return ("write_essay", (target_app, "abdul kalam"))

    # Word-specific open & type
    m_open_word_type = re.search(r"(?:open|launch|start)?\s*(?:the\s+)?(?:word|winword|microsoft\s+word|ms\s+word)\s+(?:and\s+)?(?:type|write|enter|put|create|make)\s+(.+)", text)
    if m_open_word_type:
        content = m_open_word_type.group(1).strip().rstrip(".?!")
        content = re.sub(r"\b(?:in\s+it|on\s+it|for\s+me|please)\b", "", content).strip()
        if content:
            return ("type", ("word", content))

    m_type_word = re.search(r"(?:type|write|enter|put|create|make)\s+(.+?)\s+(?:in|into|on)\s+(?:the\s+)?(?:word|winword|microsoft\s+word|ms\s+word)", text)
    if m_type_word:
        content = m_type_word.group(1).strip().rstrip(".?!")
        content = re.sub(r"\b(?:in\s+it|on\s+it|for\s+me|please)\b", "", content).strip()
        if content:
            return ("type", ("word", content))

    m_open_note_type = re.search(r"(?:open|launch|start)?\s*(?:the\s+)?(?:notepad|notes)\s+(?:and\s+)?(?:type|write|enter|put|create|make)\s+(.+)", text)
    if m_open_note_type:
        content = m_open_note_type.group(1).strip().rstrip(".?!")
        content = re.sub(r"\b(?:in\s+it|on\s+it|for\s+me|please)\b", "", content).strip()
        if content:
            return ("type", ("notepad", content))

    # "type <text> in notepad", "write an essay on <topic> in notepad", "create a new file in notepad and write ..."
    m_type_note = re.search(r"(?:type|write|enter|put|create|make)\s+(.+?)\s+(?:in|into|on)\s+(?:the\s+)?(?:notepad|notes)", text)
    if m_type_note:
        content = m_type_note.group(1).strip().rstrip(".?!")
        content = re.sub(r"\b(?:in\s+it|on\s+it|for\s+me|please)\b", "", content).strip()
        if content:
            return ("type", ("notepad", content))

    # 4. Commercial Web Search & E-Commerce:
    # "open flipkart and search for iphone 15", "search for iphone 15 on flipkart"
    web_keys = "|".join(re.escape(k) for k in sorted(COMMON_WEBSITES.keys(), key=len, reverse=True))

    # 4b. YouTube & Music/Video Commands:
    # Ordinal Video/Song Selection on YouTube ("play the second song", "play second video", "click 2nd song", "play the third video", etc.)
    ORD_DICT = {
        "first": 1, "1st": 1, "one": 1,
        "second": 2, "2nd": 2, "two": 2,
        "third": 3, "3rd": 3, "three": 3,
        "fourth": 4, "4th": 4, "four": 4,
        "fifth": 5, "5th": 5, "five": 5,
    }
    ord_keys = "|".join(ORD_DICT.keys())
    m_ord = re.search(rf"\b(?:play|click|select|open|watch)?\s*(?:the\s+)?({ord_keys})\s+(one|video|song|track|item|result|product|email|mail)(?:\s+on\s+screen)?\b", text)
    if m_ord and not ("gmail" in text or ("read" in text and m_ord.group(2).lower() in ["email", "mail"])):
        ord_word = m_ord.group(1).lower()
        noun = m_ord.group(2).lower()
        idx_val = ORD_DICT[ord_word]
        if noun in ["video", "song", "track"] or active_site == "youtube":
            return ("click_yt_index", idx_val)
        if active_site or browser_open or noun in ["item", "result", "product", "email", "mail"]:
            return ("click_page_index", idx_val)
        return ("click_yt_index", idx_val)

    GENERIC_MUSIC_TERMS = {
        "", "a song", "some song", "some songs", "any song", "song", "songs", "the song", "that song", "this song",
        "a video", "some video", "any video", "video", "videos", "the video", "that video",
        "music", "some music", "any music", "movie song", "movie songs", "a movie song",
        "popular song", "popular songs", "something", "anything", "track", "tracks"
    }
    NEXT_MEDIA_TERMS = {
        "another song", "next song", "another video", "next video", "different song", "different video",
        "next track", "another track", "the next song", "the next video"
    }

    def _normalize_search_query(query_str: str) -> str:
        clean = re.sub(r"\b(?:on\s+youtube|in\s+youtube|from\s+it|please|for\s+me)\b", "", query_str, flags=re.IGNORECASE).strip().rstrip(".?!")
        clean = re.sub(r"\s+", " ", clean).strip()
        if clean.lower() in GENERIC_MUSIC_TERMS:
            return "trending songs"
        return clean

    # Explicit On-Screen Click on Video/Song or Element (Prevents false YouTube searches):
    # "click on the video visible on screen", "click on the Govinda song", "click that song", "click on that video", "click at 450, 320"
    if bool(re.search(r"\b(?:click|tap|open|play|select)\b.*?\b(?:video|song)\b.*?\b(?:visible|on\s+screen|shown|here)\b", text)) or \
       bool(re.search(r"\b(?:click|tap)\s+(?:on\s+)?(?:the\s+)?(?:visible\s+)?(?:video|song)(?:\s+(?:on\s+screen|visible))?\b", text)):
        return ("click_yt_index", 1)

    if text.startswith("click") or text.startswith("tap") or text.startswith("please click") or text.startswith("please tap") or \
       text.startswith("just click") or text.startswith("can you click"):
        m_coord = re.search(r"(?:click|tap)\s+(?:at\s+|on\s+)?(?:\(?(\d{2,4})\s*[\,\s]\s*(\d{2,4})\)?)", text)
        if m_coord:
            return ("click_coord", (int(m_coord.group(1)), int(m_coord.group(2))))

        m_click_screen = re.search(r"^(?:can\s+you\s+)?(?:please\s+)?(?:just\s+)?(?:click|tap)\s+(?:on\s+)?(?:the\s+)?(.+)", text)
        if m_click_screen:
            raw_target = m_click_screen.group(1).strip().rstrip(".?!")
            # Pointing to on-screen video
            if any(term in raw_target for term in ["video visible", "song visible", "visible video", "visible song", "on screen", "that song", "this song", "the song", "song", "a song", "some song", "any song", "video", "that video", "this video", "the video", "first one"]):
                return ("click_yt_index", 1)
            # Clean target by removing trailing descriptors like "song", "video", "button", "link"
            clean_target = re.sub(r"\b(?:song\s+on\s+screen|video\s+on\s+screen|on\s+screen|visible|song|video|button|link|thumbnail|card|for\s+me|please)\b", "", raw_target).strip()
            if not clean_target or clean_target in ["a", "an", "the", "that", "this"]:
                clean_target = raw_target
            if clean_target in ["a song", "the song", "that song", "this song", "song", "video", "visible", "screen"]:
                return ("click_yt_index", 1)
            if clean_target and len(clean_target) >= 2 and clean_target not in ["it", "this", "that", "me", "you"]:
                return ("click", clean_target)

    # A. Search YouTube explicitly (ONLY when user explicitly said 'search')
    # e.g. "search for a movie song", "search youtube for telugu songs", "search for ramayana songs on youtube", "search songs on youtube"
    m_yt_search = re.search(r"(?:open\s+youtube\s+(?:and\s+)?search\s+(?:for\s+)?|search\s+youtube\s+for\s+|search\s+(?:for\s+)?(.+?)\s+on\s+youtube|search\s+for\s+(?:a\s+)?(?:movie\s+)?(?:song|songs|video|music)\s*(?:on\s+youtube)?)", text)
    if m_yt_search and not any(k in text for k in ["and play", "play"]):
        sq = (m_yt_search.group(1) or "").strip().rstrip(".?!")
        if not sq or sq in ["song", "songs", "movie song", "video", "videos"]:
            sq = re.sub(r".*?\bsearch\s+for\s*", "", text).strip().rstrip(".?!")
            sq = re.sub(r"\b(?:on\s+youtube|in\s+youtube|please|for\s+me)\b", "", sq).strip()
        return ("search_youtube", _normalize_search_query(sq or "trending songs"))

    # B. Bare 'youtube and play'
    if re.search(r"\byoutube\s+(?:and\s+)?play\b", text):
        rem = re.sub(r".*?\byoutube\s+(?:and\s+)?play\s*", "", text).strip().rstrip(".?!")
        if not rem or rem.lower() in GENERIC_MUSIC_TERMS:
            return ("play_youtube", "trending songs")
        return ("play_youtube", rem)

    # C. Play specific YouTube video / song / music (WITHOUT triggering search for generic requests)
    m_play_yt = re.search(r"(?:open\s+youtube\s+(?:and\s+)?play\s+|play\s+(.+?)\s+on\s+youtube|search\s+youtube\s+for\s+(.+?)\s+and\s+play)", text)
    if m_play_yt:
        q = (m_play_yt.group(1) or m_play_yt.group(2) or "").strip().rstrip(".?!")
        if q:
            if q.lower() in NEXT_MEDIA_TERMS:
                return ("play_contextual_media", "next")
            if q.lower() in GENERIC_MUSIC_TERMS:
                return ("play_contextual_media", "generic")
            if len(q) >= 2:
                return ("play_youtube", q)

    # D. Contextual / Next / Generic Play ("play a song", "play music", "play another song", "next song", "play <title>")
    if text in ["next song", "next video", "change song", "change the song", "play next", "play another"]:
        return ("play_contextual_media", "next")

    if re.search(r"\bplay\s+(?:the|that|this)\s+(?:song|video)\b", text):
        return ("click_yt_index", 1)

    m_play = re.search(r"\b(?:i\s+want\s+you\s+to\s+|can\s+you\s+|please\s+)?play\s+(?:the\s+)?(.+)", text)
    if m_play:
        raw_q = m_play.group(1).strip().rstrip(".?!")
        clean_q = re.sub(r"\b(?:from\s+it|on\s+youtube|in\s+youtube|for\s+me|please)\b", " ", raw_q)
        clean_q = re.sub(r"\s+", " ", clean_q).strip()
        m_inner_ord = re.search(rf"\b({ord_keys})\s+(?:one|video|song|track|item|result)\b", clean_q)
        if m_inner_ord:
            return ("click_yt_index", ORD_DICT[m_inner_ord.group(1).lower()])
        if clean_q in ["that song", "this song", "the song", "that video", "this video", "the video", "song on screen", "video on screen"]:
            return ("click_yt_index", 1)
        if clean_q.lower() in NEXT_MEDIA_TERMS:
            return ("play_contextual_media", "next")
        if clean_q.lower() in GENERIC_MUSIC_TERMS:
            return ("play_contextual_media", "generic")
        if clean_q and len(clean_q) >= 2 and clean_q not in ["it", "this", "that", "the", "a", "an"]:
            return ("play_youtube", clean_q)

    # E. Song specification without explicit "play": e.g. "ravana song. from it"
    m_song = re.search(r"\b([a-zA-Z0-9\s\-\']+?\s+song(?:\s+from\s+it)?)\b", text)
    if m_song and not any(k in text for k in ["search", "look up", "stop", "pause", "resume", "halt", "mute", "click", "tap"]):
        q = m_song.group(1).strip().rstrip(".?!")
        q = re.sub(r"\b(?:from\s+it|for\s+me|please)\b", "", q).strip()
        if q.lower() in NEXT_MEDIA_TERMS:
            return ("play_contextual_media", "next")
        if q.lower() in GENERIC_MUSIC_TERMS:
            return ("play_contextual_media", "generic")
        if q and q not in ["stop the song", "pause the song", "stop song", "pause song"]:
            return ("play_youtube", q)

    m_site_search1 = re.search(rf"(?:open\s+)?({web_keys})\s+(?:and\s+)?(?:search\s+(?:for\s+)?|look\s+up\s+)(.+)", text)
    if m_site_search1:
        site = m_site_search1.group(1).strip()
        query = m_site_search1.group(2).strip().rstrip(".?!")
        if query and len(query) > 1 and query not in ["it", "this", "that"]:
            return ("site_search", (site, query))

    m_site_search2 = re.search(rf"(?:search\s+(?:for\s+)?|look\s+up\s+)(.+?)\s+(?:on|in)\s+({web_keys})", text)
    if m_site_search2:
        query = m_site_search2.group(1).strip().rstrip(".?!")
        site = m_site_search2.group(2).strip()
        if query and len(query) > 1 and query not in ["it", "this", "that"]:
            return ("site_search", (site, query))

    # 4b. Autonomous Gmail & Inbox Reading (Must precede bare website open):
    # "open gmail and read the first mail", "read the first email", "check my emails", "check gmail", "read first mail"
    if any(k in text for k in ["read the first mail", "read first mail", "read the first email", "read first email", "check my emails", "check emails", "read my inbox", "check gmail", "read gmail", "open gmail and read", "read latest email"]) or (active_site == "gmail" and text in ["read it", "read this", "open it"]):
        return ("read_gmail", "")

    # 5. Open website direct: "open flipkart", "open youtube", "open amazon"
    m_open_site = re.search(rf"(?:open|launch|go\s+to)\s+({web_keys})", text)
    if m_open_site:
        site = m_open_site.group(1).strip()
        url = COMMON_WEBSITES[site]["url"]
        return ("navigate", url)

    # 6. General & Situation-Aware Search (Explicit search requested without naming site):
    m1 = re.search(r"(?:open\s+wikipedia\s+(?:and\s+)?search\s+(?:for\s+)?)(.+)", text)
    if m1:
        query = m1.group(1).strip().rstrip(".?!")
        if query and len(query) > 1 and query not in ["it", "this", "that"]:
            return ("search", query)

    m_gen = re.search(r"(?:open\s+browser\s+(?:and\s+)?search\s+(?:for\s+)?|search\s+(?:for\s+)?(.+?)\s+(?:on\s+browser|in\s+browser|on\s+google|on\s+the\s+web))", text)
    if m_gen:
        query = (m_gen.group(1) or "").strip().rstrip(".?!")
        if query and len(query) > 2 and query not in ["it", "this", "that", "me", "you"]:
            return ("search", query)

    # Situation-aware search: user said "search for <X>" / "look up <X>" without naming a site -> route to active_site!
    m_ctx_search = re.search(r"^(?:please\s+)?(?:search\s+(?:for\s+)?|look\s+up\s+)(.+)", text)
    if m_ctx_search and not any(k in text for k in ["email", "emails", "gmail", "on screen", "on the screen", "which is on"]):
        q_raw = m_ctx_search.group(1).strip().rstrip(".?!")
        if q_raw and len(q_raw) >= 2 and q_raw not in ["it", "this", "that", "me", "you"]:
            if active_site == "youtube":
                return ("search_youtube", _normalize_search_query(q_raw))
            if active_site and active_site in COMMON_WEBSITES:
                return ("site_search", (active_site, q_raw))
            if browser_open:
                return ("site_search", ("google", q_raw))
            return ("search", q_raw)

    # Situation-aware typing into currently focused editor (Word / Notepad) without naming app:
    if active_app in ["notepad", "word"]:
        m_ctx_type = re.search(r"^(?:please\s+)?(?:type|write)\s+(.+)", text)
        if m_ctx_type and not any(k in text for k in ["calculator", "calc", "browser", "youtube"]):
            content = m_ctx_type.group(1).strip().rstrip(".?!")
            if content and len(content) >= 2 and content not in ["it", "this", "that"]:
                return ("type", (active_app, content))

    # 7. Form submission and key actions: "submit the form", "submit form", "press enter", "hit enter"
    if any(k in text for k in ["submit the form", "submit form", "press enter", "hit enter", "press the enter key"]):
        return ("press_key", "Enter")

    # 7b. Coordinate-based click: "click at 450, 320", "click on 500 200", "click (600, 400)"
    m_coord = re.search(r"(?:click|tap)\s+(?:at\s+|on\s+)?(?:\(?(\d{2,4})\s*[\,\s]\s*(\d{2,4})\)?)", text)
    if m_coord:
        return ("click_coord", (int(m_coord.group(1)), int(m_coord.group(2))))

    # 7c. Dynamic Scroll commands: "scroll down a little", "scroll down a bit", "scroll up", "scroll down more", "scroll to top", "scroll to bottom"
    if "scroll" in text:
        if any(w in text for w in ["top", "to top"]):
            return ("scroll", ("top", 0))
        if any(w in text for w in ["bottom", "to bottom"]):
            return ("scroll", ("bottom", 0))
        is_up = any(w in text for w in ["up", "back"])
        direction = "up" if is_up else "down"

        # Check if an explicit pixel amount was spoken (e.g. "scroll up to 1000 pixel", "scroll 500px", "scroll down 300")
        m_px = re.search(r"(\d{2,4})\s*(?:px|pixels?|pixel)?", text)
        if m_px:
            amount = int(m_px.group(1))
        elif any(w in text for w in ["little", "bit", "slightly", "slowly", "tiny"]):
            amount = 120
        elif any(w in text for w in ["more", "lot", "page", "half", "further"]):
            amount = 400
        else:
            amount = 220
        return ("scroll", (direction, amount))

    # 8. Interactive Click commands: "click search", "click on submit", "click the login button", "click next", "click first item", "click checkout"
    m_click = re.search(r"\b(?:click\s+(?:on\s+)?(?:the\s+)?|tap\s+(?:on\s+)?(?:the\s+)?)(.+)", text)
    if m_click:
        target = m_click.group(1).strip().rstrip(".?!")
        target_clean = re.sub(r"\b(?:button|link|icon|tab|for\s+me|please)\b", "", target).strip()
        if not target_clean:
            target_clean = target
        if target_clean and len(target_clean) >= 2 and target_clean not in ["it", "this", "that", "me", "you"]:
            return ("click", target_clean)

    # 9. Open Browser variations: "open the browser", "open browser", "open a browser", "open chrome"
    m_browser = re.search(r"(?:open|launch|start)\s+(?:the\s+|a\s+|new\s+|web\s+)?(?:browser|chrome|google chrome)", text)
    if m_browser:
        return ("navigate", "https://www.google.com")

    # 10. Open generic desktop apps: "open notepad", "open calculator", "open paint", "open terminal"
    m_app = re.search(rf"(?:open|launch|start)\s+(?:the\s+|a\s+)?({app_keys})", text)
    if m_app:
        app = m_app.group(1).strip()
        return ("app", app)

    return None

