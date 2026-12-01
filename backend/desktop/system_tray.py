"""
ROSY Windows System Tray Resident (Pystray)
Provides taskbar background presence with clean professional typography (strictly zero emojis per User Rule 4).
"""

import logging
import threading
from typing import Callable, Optional
from PIL import Image, ImageDraw

logger = logging.getLogger("rosy.tray")


def create_tray_icon_image() -> Image.Image:
    """Loads the official ROSY icon from assets/rosy_icon.png or generates high-res fallback."""
    from pathlib import Path
    root_dir = Path(__file__).resolve().parents[2]
    icon_png = root_dir / "assets" / "rosy_icon.png"
    if icon_png.exists():
        try:
            img = Image.open(str(icon_png)).convert("RGBA")
            return img.resize((64, 64), Image.Resampling.LANCZOS)
        except Exception as e:
            logger.debug(f"Failed to load custom tray icon: {e}")

    size = 64
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    # Draw sky-cyan glow & high-gloss core (#38BDF8)
    draw.ellipse([8, 8, 56, 56], fill=(56, 189, 248, 255), outline=(224, 242, 254, 220), width=3)
    # Highlight dot
    draw.ellipse([18, 16, 30, 28], fill=(255, 255, 255, 220))
    return img


class SystemTrayService:
    """Runs the Windows system tray icon on a dedicated daemon thread."""

    def __init__(
        self,
        on_show_widget: Optional[Callable] = None,
        on_open_settings: Optional[Callable] = None,
        on_toggle_mute: Optional[Callable] = None,
        on_toggle_standby: Optional[Callable] = None,
        on_exit: Optional[Callable] = None,
    ):
        self.on_show_widget = on_show_widget
        self.on_open_settings = on_open_settings
        self.on_toggle_mute = on_toggle_mute
        self.on_toggle_standby = on_toggle_standby
        self.on_exit = on_exit

        self._tray = None
        self._thread = None
        self._is_muted = False
        self._is_standby = False

    def _build_menu(self):
        import pystray

        # Strictly clean professional typography: ZERO emojis per User Rule 4
        return pystray.Menu(
            pystray.MenuItem("Show Widget", self._action_show_widget, default=True),
            pystray.MenuItem("Open Settings", self._action_open_settings),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem(
                lambda text: "Unmute Microphone" if self._is_muted else "Mute Microphone",
                self._action_toggle_mute,
            ),
            pystray.MenuItem(
                lambda text: "Wake ROSY" if self._is_standby else "Standby Mode",
                self._action_toggle_standby,
            ),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("Exit ROSY", self._action_exit),
        )

    def _action_show_widget(self, icon, item):
        logger.info("[Tray] Action: Show Widget")
        if self.on_show_widget:
            self.on_show_widget()

    def _action_open_settings(self, icon, item):
        logger.info("[Tray] Action: Open Settings")
        if self.on_open_settings:
            self.on_open_settings()

    def _action_toggle_mute(self, icon, item):
        self._is_muted = not self._is_muted
        logger.info(f"[Tray] Action: Toggle Mute (now {self._is_muted})")
        if self.on_toggle_mute:
            self.on_toggle_mute()

    def _action_toggle_standby(self, icon, item):
        self._is_standby = not self._is_standby
        logger.info(f"[Tray] Action: Toggle Standby (now {self._is_standby})")
        if self.on_toggle_standby:
            self.on_toggle_standby()

    def _action_exit(self, icon, item):
        logger.info("[Tray] Action: Exit ROSY")
        if self._tray:
            self._tray.stop()
        if self.on_exit:
            self.on_exit()

    def start(self) -> None:
        """Starts tray icon in a background thread."""
        import pystray

        img = create_tray_icon_image()
        self._tray = pystray.Icon("ROSY", img, "ROSY: Multimodal AI", self._build_menu())

        def _run():
            logger.info("Windows System Tray resident started.")
            self._tray.run()

        self._thread = threading.Thread(target=_run, name="rosy_system_tray", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        """Stops tray icon."""
        if self._tray:
            try:
                self._tray.stop()
            except Exception:
                pass
