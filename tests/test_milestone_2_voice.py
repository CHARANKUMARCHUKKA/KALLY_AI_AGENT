"""
Verification tests for Milestone 2: Bilingual Voice Engine (English + Telugu).
"""

import sys
import asyncio
from pathlib import Path
import numpy as np

# Add project root to path
BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

# Ensure UTF-8 output on Windows terminal
if sys.stdout.encoding and sys.stdout.encoding.lower() != 'utf-8':
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except Exception:
        pass

from services.speech.vad import AudioEnergyVAD
from services.speech.tts import BilingualTTS
from agents.voice_agent.agent import VoiceAgent


def test_vad_energy():
    print("[TEST M2] Voice Activity Detection (VAD)...")
    vad = AudioEnergyVAD(energy_threshold=300.0)

    # 1. Test complete silence
    silence = np.zeros(1600, dtype=np.int16)
    assert vad.calculate_rms(silence) == 0.0
    assert vad.is_speech(silence) is False
    print(" -> Silence buffer correctly recognized as inactive.")

    # 2. Test speech level energy
    speech_signal = np.random.randint(-1500, 1500, size=1600, dtype=np.int16)
    rms = vad.calculate_rms(speech_signal)
    assert rms > 300.0
    assert vad.is_speech(speech_signal) is True
    print(f" -> Active speech buffer detected (RMS: {rms:.1f} > threshold).")


async def test_bilingual_tts():
    print("\n[TEST M2] Neural Bilingual Speech Synthesis...")
    tts = BilingualTTS()

    # 1. English synthesis (RyanNeural JARVIS style)
    en_text = "Good day, Sir. All local systems on Drive D are functional."
    en_file = await tts.generate_audio_file(en_text, language="en")
    assert en_file.exists()
    assert en_file.stat().st_size > 500
    print(f" -> English neural speech generated: {en_file.name} ({en_file.stat().st_size} bytes)")

    # 2. Telugu synthesis (MohanNeural)
    te_text = "నమస్కారం సార్! సిస్టమ్స్ అన్నీ సిద్ధంగా ఉన్నాయి."
    te_file = await tts.generate_audio_file(te_text, language="te")
    assert te_file.exists()
    assert te_file.stat().st_size > 500
    print(f" -> Telugu neural speech generated: {te_file.name} ({te_file.stat().st_size} bytes)")


def test_voice_agent():
    print("\n[TEST M2] Voice Agent Initialization...")
    agent = VoiceAgent()
    assert agent.stt is not None
    assert agent.tts is not None
    assert agent.wake_detector is not None
    print(" -> Voice Agent correctly initialized with STT, TTS, and Wake-word modules.")


if __name__ == "__main__":
    test_vad_energy()
    asyncio.run(test_bilingual_tts())
    test_voice_agent()
    print("\n[+] Milestone 2 Voice Engine test suite PASSED successfully!")
