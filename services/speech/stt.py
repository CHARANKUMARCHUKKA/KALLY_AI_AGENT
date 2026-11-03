"""
Bilingual Speech-to-Text (STT) for Kally.
Captures microphone audio and transcribes in English or Telugu.
"""

import time
import wave
from pathlib import Path
from typing import Optional, Tuple
import numpy as np
import sounddevice as sd
import speech_recognition as sr
from kally.config import DATA_DIR
from .vad import AudioEnergyVAD

RECORDINGS_DIR = DATA_DIR / "audio_cache"
RECORDINGS_DIR.mkdir(parents=True, exist_ok=True)


class BilingualSTT:
    SAMPLE_RATE = 16000
    CHANNELS = 1

    def __init__(self, energy_threshold: float = 350.0):
        self.recognizer = sr.Recognizer()
        self.vad = AudioEnergyVAD(energy_threshold=energy_threshold, silence_duration_sec=1.2)

    def record_phrase(self, max_seconds: float = 10.0, output_wav: Path = None) -> Optional[Path]:
        """
        Records from default microphone with dynamic silence detection.
        Stops automatically after 1.2s of continuous silence following speech.
        """
        if not output_wav:
            output_wav = RECORDINGS_DIR / "temp_input.wav"

        chunk_duration = 0.1  # 100ms chunks
        chunk_size = int(self.SAMPLE_RATE * chunk_duration)
        recorded_frames = []

        has_spoken = False
        silence_start_time = None
        start_time = time.time()

        try:
            with sd.InputStream(samplerate=self.SAMPLE_RATE, channels=self.CHANNELS, dtype="int16") as stream:
                while time.time() - start_time < max_seconds:
                    chunk, _ = stream.read(chunk_size)
                    recorded_frames.append(chunk)

                    # VAD analysis
                    is_active = self.vad.is_speech(chunk)

                    if is_active:
                        has_spoken = True
                        silence_start_time = None
                    elif has_spoken:
                        if silence_start_time is None:
                            silence_start_time = time.time()
                        elif time.time() - silence_start_time >= self.vad.silence_duration_sec:
                            # Silence timeout reached after speaking
                            break

            if not has_spoken or len(recorded_frames) == 0:
                return None

            # Concatenate and save to WAV
            full_audio = np.concatenate(recorded_frames, axis=0)
            with wave.open(str(output_wav), "wb") as wf:
                wf.setnchannels(self.CHANNELS)
                wf.setsampwidth(2)  # 16-bit
                wf.setframerate(self.SAMPLE_RATE)
                wf.writeframes(full_audio.tobytes())

            return output_wav
        except Exception as e:
            print(f"[Mic Recording Error] {e}")
            return None

    def transcribe_file(self, wav_path: Path, language: str = "en-IN") -> Tuple[Optional[str], str]:
        """
        Transcribes a WAV file using SpeechRecognition.
        Returns: (transcribed_text, detected_language)
        """
        if not wav_path or not wav_path.exists():
            return None, "en"

        try:
            with sr.AudioFile(str(wav_path)) as source:
                audio_data = self.recognizer.record(source)

            # Try primary language (e.g. en-IN or te-IN)
            try:
                text = self.recognizer.recognize_google(audio_data, language=language)
                return text, language
            except sr.UnknownValueError:
                # If primary was Telugu and failed, fallback to English
                if language.startswith("te"):
                    try:
                        text = self.recognizer.recognize_google(audio_data, language="en-IN")
                        return text, "en-IN"
                    except Exception:
                        pass
                return None, language
        except Exception as e:
            print(f"[STT Transcription Error] {e}")
            return None, language
