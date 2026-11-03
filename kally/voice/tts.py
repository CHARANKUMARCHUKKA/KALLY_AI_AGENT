"""
Text-to-Speech engine for Kally using edge-tts.
Produces natural, studio-quality neural voices (JARVIS style) with zero API keys.
"""

import asyncio
from pathlib import Path
import subprocess
import edge_tts
from ..config import Config, DATA_DIR

AUDIO_CACHE_DIR = DATA_DIR / "audio_cache"
AUDIO_CACHE_DIR.mkdir(parents=True, exist_ok=True)


class TextToSpeech:
    def __init__(self, voice: str = None, rate: str = None, pitch: str = None):
        self.voice = voice or Config.TTS_VOICE
        self.rate = rate or Config.TTS_RATE
        self.pitch = pitch or Config.TTS_PITCH

    async def generate_speech_file(self, text: str, output_path: Path = None) -> Path:
        """Synthesizes text into an MP3 file."""
        if not output_path:
            output_path = AUDIO_CACHE_DIR / "latest_speech.mp3"

        communicate = edge_tts.Communicate(text=text, voice=self.voice, rate=self.rate, pitch=self.pitch)
        await communicate.save(str(output_path))
        return output_path

    def speak(self, text: str, blocking: bool = False):
        """Asynchronously or synchronously generates and speaks the text."""
        if not Config.ENABLE_VOICE_OUT:
            return

        async def _speak_task():
            try:
                audio_file = await self.generate_speech_file(text)
                self._play_audio(audio_file)
            except Exception as e:
                print(f"[TTS Error] {e}")

        if blocking:
            asyncio.run(_speak_task())
        else:
            try:
                loop = asyncio.get_running_loop()
                loop.create_task(_speak_task())
            except RuntimeError:
                # No running event loop in thread
                asyncio.run(_speak_task())

    def _play_audio(self, file_path: Path):
        """Plays audio natively on Windows without external GUI window."""
        try:
            # Using PowerShell background media player for clean silent playback
            cmd = (
                f"$player = New-Object System.Media.SoundPlayer; "
                f"$wmp = New-Object -ComObject wmplayer.ocx; "
                f"$media = $wmp.newMedia('{file_path.resolve()}'); "
                f"$wmp.currentPlaylist.appendItem($media); "
                f"$wmp.controls.play(); "
                f"while ($wmp.playState -ne 1) {{ Start-Sleep -Milliseconds 100 }}; "
                f"[System.Runtime.Interopservices.Marshal]::ReleaseComObject($wmp) | Out-Null"
            )
            subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", cmd],
                           creationflags=subprocess.CREATE_NO_WINDOW if hasattr(subprocess, "CREATE_NO_WINDOW") else 0,
                           check=False)
        except Exception as e:
            print(f"[Audio Playback Error] {e}")

