"""
ROSY Win32 Global Hotkey Service (Alt + Space)
Native Windows RegisterHotKey integration via ctypes (zero driver dependencies, zero elevated privileges required).
"""

import ctypes
from ctypes import wintypes
import logging
import threading
from typing import Callable, Optional

logger = logging.getLogger("rosy.hotkeys")

# Win32 Constants
MOD_ALT = 0x0001
MOD_CONTROL = 0x0002
MOD_SHIFT = 0x0004
MOD_WIN = 0x0008
MOD_NOREPEAT = 0x4000

VK_SPACE = 0x20
WM_HOTKEY = 0x0312
WM_QUIT = 0x0012


class GlobalHotkeyService:
    """Listens for global Alt + Space hotkey to toggle ROSY presence on Windows."""

    def __init__(self, callback: Optional[Callable] = None, hotkey_id: int = 101):
        self.callback = callback
        self.hotkey_id = hotkey_id
        self._thread = None
        self._thread_id = None
        self._running = False

    def start(self) -> None:
        """Starts Win32 message loop on a dedicated thread."""
        if self._running:
            return

        self._running = True

        def _hotkey_loop():
            user32 = ctypes.windll.user32
            kernel32 = ctypes.windll.kernel32
            self._thread_id = kernel32.GetCurrentThreadId()

            # Register Alt + Space
            modifiers = MOD_ALT | MOD_NOREPEAT
            registered = user32.RegisterHotKey(None, self.hotkey_id, modifiers, VK_SPACE)
            if not registered:
                logger.warning("⚠️ Could not register global Alt + Space hotkey (might be occupied by another app).")
            else:
                logger.info("🔑 Registered Win32 Global Hotkey: [Alt + Space]")

            msg = wintypes.MSG()
            try:
                while self._running and user32.GetMessageW(ctypes.byref(msg), None, 0, 0) != 0:
                    if msg.message == WM_HOTKEY and msg.wParam == self.hotkey_id:
                        logger.info("⚡ [Alt + Space] Global hotkey pressed!")
                        if self.callback:
                            try:
                                self.callback()
                            except Exception as ce:
                                logger.error(f"Hotkey callback error: {ce}")
                    user32.TranslateMessage(ctypes.byref(msg))
                    user32.DispatchMessageW(ctypes.byref(msg))
            finally:
                user32.UnregisterHotKey(None, self.hotkey_id)
                logger.info("Global hotkey unregistered.")

        self._thread = threading.Thread(target=_hotkey_loop, name="rosy_hotkey_listener", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        """Stops hotkey listener thread."""
        self._running = False
        if self._thread_id:
            try:
                ctypes.windll.user32.PostThreadMessageW(self._thread_id, WM_QUIT, 0, 0)
            except Exception:
                pass
