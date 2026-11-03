"""
Wake Word Listener for Kally.
Monitors microphone for the activation phrase "Hey Kally" or "Kally".
"""

import threading
import time
from typing import Callable, Optional
from kally.config import Config
from .stt import BilingualSTT
from kally.voice.sfx import SoundEffects


class WakeWordDetector:
    def __init__(self, activation_callback: Callable[[], None] = None):
        self.wake_phrase = Config.WAKE_WORD.lower().strip()
        self.callback = activation_callback
        self.stt = BilingualSTT(energy_threshold=400.0)
        self.is_running = False
        self._thread: Optional[threading.Thread] = None

    def start_listening(self):
        """Starts background wake-word listener thread."""
        if self.is_running:
            return
        self.is_running = True
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()

    def stop_listening(self):
        self.is_running = False

    def _loop(self):
        while self.is_running:
            try:
                # Record a quick phrase
                wav = self.stt.record_phrase(max_seconds=3.0)
                if not wav:
                    time.sleep(0.1)
                    continue

                # Transcribe quickly
                text, _ = self.stt.transcribe_file(wav, language="en-IN")
                if text:
                    t_lower = text.lower()
                    if "kally" in t_lower or "hey kally" in t_lower or "cali" in t_lower:
                        SoundEffects.listening()
                        if self.callback:
                            self.callback()
            except Exception as e:
                time.sleep(0.5)
