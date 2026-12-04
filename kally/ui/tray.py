"""
Windows System Tray Launcher for Kally.
Runs Kally HUD server and Autonomous Daemon silently in the background
with one-click tray controls (Open HUD, Daily Briefing, Health Check, Exit).
"""

import threading
import time
from typing import Callable, Optional
from PIL import Image, ImageDraw
import pystray
from pystray import MenuItem as item

from kally.config import Config
from kally.ui.app_window import launch_hud_window
from core.autonomous_engine import autonomous_daemon
from services.scheduler.proactive_jobs import proactive_manager


def create_kally_icon(size: int = 64) -> Image.Image:
    """Draws a futuristic neon-cyan Kally arc-reactor icon."""
    img = Image.new("RGBA", (size, size), (5, 10, 16, 255))
    draw = ImageDraw.Draw(img)

    # Outer cyan ring
    pad = 4
    draw.ellipse([pad, pad, size - pad, size - pad], outline=(0, 243, 255, 255), width=4)

    # Middle ring
    pad2 = 14
    draw.ellipse([pad2, pad2, size - pad2, size - pad2], outline=(0, 162, 255, 255), width=3)

    # Inner glowing core
    pad3 = 23
    draw.ellipse([pad3, pad3, size - pad3, size - pad3], fill=(0, 243, 255, 255))
    return img


class KallyTrayApp:
    def __init__(self, port: int, server_runner: Optional[Callable[[int], None]] = None):
        self.port = port
        self.server_runner = server_runner
        self.icon: Optional[pystray.Icon] = None

    def _on_open_hud(self, icon, menu_item):
        launch_hud_window(self.port)

    def _on_daily_briefing(self, icon, menu_item):
        proactive_manager.run_morning_briefing()

    def _on_health_check(self, icon, menu_item):
        proactive_manager.run_health_monitor()

    def _on_exit(self, icon, menu_item):
        autonomous_daemon.stop()
        icon.stop()

    def build_menu(self) -> pystray.Menu:
        return pystray.Menu(
            item(f"Kally OS (Port {self.port})", None, enabled=False),
            pystray.Menu.SEPARATOR,
            item("Open Desktop HUD", self._on_open_hud, default=True),
            item("Run Daily Briefing", self._on_daily_briefing),
            item("Run Health Check", self._on_health_check),
            pystray.Menu.SEPARATOR,
            item("Exit Kally", self._on_exit)
        )

    def run(self):
        """Starts background server + autonomous daemon and enters the tray event loop."""
        if self.server_runner:
            t = threading.Thread(target=self.server_runner, args=(self.port,), daemon=True)
            t.start()
            time.sleep(1.0)

        autonomous_daemon.start()

        self.icon = pystray.Icon(
            name="KallyAI",
            icon=create_kally_icon(),
            title=f"{Config.ASSISTANT_NAME} AI OS ({Config.AI_MODE.upper()})",
            menu=self.build_menu()
        )
        self.icon.run()
