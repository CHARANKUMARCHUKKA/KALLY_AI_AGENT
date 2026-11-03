"""
Voice Agent for Kally.
Coordinates microphone audio input, language recognition, wake-word activation,
and dynamic bilingual speech synthesis.
"""

from typing import Dict, Any, Optional
from kally.config import Config
from services.speech.stt import BilingualSTT
from services.speech.tts import BilingualTTS
from services.speech.wake_word import WakeWordDetector
from core.orchestrator import KallyOrchestrator
from core.event_bus import bus
from kally.voice.sfx import SoundEffects


class VoiceAgent:
    def __init__(self, orchestrator: KallyOrchestrator = None):
        self.orchestrator = orchestrator or KallyOrchestrator()
        self.stt = BilingualSTT()
        self.tts = BilingualTTS()
        self.wake_detector = WakeWordDetector(activation_callback=self.on_wake_word)

    def on_wake_word(self):
        """Triggered when user says 'Hey Kally'."""
        bus.publish("state_change", {"state": "LISTENING"})
        bus.publish("voice_wake", {"phrase": Config.WAKE_WORD})
        # Listen for the actual command right after wake word
        self.listen_and_respond()

    def listen_and_respond(self, language: str = "en-IN") -> Optional[Dict[str, Any]]:
        """Listens to user's spoken command and executes through orchestrator."""
        SoundEffects.listening()
        bus.publish("state_change", {"state": "LISTENING"})

        # 1. Record phrase with VAD silence cutoff
        wav_file = self.stt.record_phrase(max_seconds=8.0)
        if not wav_file:
            bus.publish("state_change", {"state": "READY"})
            return None

        # 2. Transcribe
        bus.publish("state_change", {"state": "PROCESSING"})
        SoundEffects.processing()
        text, detected_lang = self.stt.transcribe_file(wav_file, language=language)

        if not text:
            bus.publish("state_change", {"state": "READY"})
            return None

        # 3. Process with Master Orchestrator
        result = self.orchestrator.process(text)
        reply = result.get("response", "")
        reply_lang = result.get("language", "en")

        # 4. Speak response back
        if Config.ENABLE_VOICE_OUT and reply:
            bus.publish("state_change", {"state": "SPEAKING"})
            self.tts.speak(reply, language=reply_lang, blocking=True)

        bus.publish("state_change", {"state": "READY"})
        return {"input_text": text, "response": reply, "language": reply_lang}

    def start_wake_word_daemon(self):
        """Starts background listener for 'Hey Kally'."""
        self.wake_detector.start_listening()

    def stop_wake_word_daemon(self):
        self.wake_detector.stop_listening()
