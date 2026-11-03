"""
Voice Activity Detection (VAD) & Audio Energy Meter for Kally.
Monitors microphone stream energy levels and detects speech vs silence.
"""

import math
import numpy as np


class AudioEnergyVAD:
    def __init__(self, energy_threshold: float = 300.0, silence_duration_sec: float = 1.2):
        self.energy_threshold = energy_threshold
        self.silence_duration_sec = silence_duration_sec

    @staticmethod
    def calculate_rms(audio_chunk: np.ndarray) -> float:
        """Calculates Root-Mean-Square energy of an audio buffer."""
        if len(audio_chunk) == 0:
            return 0.0
        # Convert to float to avoid overflow
        chunk_float = audio_chunk.astype(np.float64)
        mean_sq = np.mean(chunk_float ** 2)
        if mean_sq <= 0:
            return 0.0
        return math.sqrt(mean_sq)

    def is_speech(self, audio_chunk: np.ndarray) -> bool:
        """Returns True if chunk RMS exceeds energy threshold."""
        rms = self.calculate_rms(audio_chunk)
        return rms > self.energy_threshold
