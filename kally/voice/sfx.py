"""
Sci-Fi audio feedback generator for Kally.
Generates futuristic JARVIS-style chimes and beeps using Windows winsound.
"""

import threading
import sys

try:
    import winsound
    HAS_WINSOUND = True
except ImportError:
    HAS_WINSOUND = False


class SoundEffects:
    @staticmethod
    def _play_tone(frequency: int, duration_ms: int):
        if HAS_WINSOUND:
            try:
                winsound.Beep(frequency, duration_ms)
            except Exception:
                pass

    @classmethod
    def startup(cls):
        """Futuristic ascending chime when Kally comes online."""
        def run():
            if HAS_WINSOUND:
                tones = [(440, 60), (554, 60), (659, 80), (880, 150)]
                for freq, dur in tones:
                    cls._play_tone(freq, dur)
        threading.Thread(target=run, daemon=True).start()

    @classmethod
    def listening(cls):
        """Quick subtle pulse when Kally starts listening."""
        def run():
            cls._play_tone(900, 70)
        threading.Thread(target=run, daemon=True).start()

    @classmethod
    def processing(cls):
        """Double chime when processing query."""
        def run():
            cls._play_tone(600, 50)
            cls._play_tone(800, 60)
        threading.Thread(target=run, daemon=True).start()

    @classmethod
    def acknowledgment(cls):
        """Smooth low-to-high confirmation."""
        def run():
            cls._play_tone(700, 60)
            cls._play_tone(1050, 90)
        threading.Thread(target=run, daemon=True).start()

