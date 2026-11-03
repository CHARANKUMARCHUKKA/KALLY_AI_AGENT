"""
Bilingual Neural Text-to-Speech (TTS) for Kally.
Supports natural English (JARVIS RyanNeural) and Telugu (MohanNeural).
Strictly caches audio files on Drive D: to protect C: drive.
"""

import asyncio
import subprocess
from pathlib import Path
from typing import Optional
import edge_tts
from kally.config import Config, DATA_DIR

AUDIO_CACHE_DIR = DATA_DIR / "audio_cache"
AUDIO_CACHE_DIR.mkdir(parents=True, exist_ok=True)


class BilingualTTS:
    def __init__(self):
        self.english_voice = Config.TTS_VOICE
        self.telugu_voice = Config.TTS_VOICE_TELUGU
        self.rate = Config.TTS_RATE
        self.pitch = Config.TTS_PITCH

    def select_voice(self, language: str = "en") -> str:
        """Picks optimal voice depending on detected language."""
        if language in ("te", "telugu", "tanglish"):
            return self.telugu_voice
        return self.english_voice

    async def generate_audio_file(self, text: str, language: str = "en", output_path: Path = None) -> Path:
        """Synthesizes text into MP3 file on Drive D:."""
        target_voice = self.select_voice(language)
        if not output_path:
            output_path = AUDIO_CACHE_DIR / "speech_latest.mp3"

        communicate = edge_tts.Communicate(
            text=text,
            voice=target_voice,
            rate=self.rate,
            pitch=self.pitch
        )
        await communicate.save(str(output_path))
        return output_path

    def speak(self, text: str, language: str = "en", blocking: bool = False):
        """Asynchronously synthesizes and plays audio on Windows."""
        if not Config.ENABLE_VOICE_OUT or not text.strip():
            return

        async def _run():
            try:
                audio_file = await self.generate_audio_file(text, language)
                self._play_file(audio_file)
            except Exception as e:
                print(f"[TTS Error] {e}")

        if blocking:
            asyncio.run(_run())
        else:
            try:
                loop = asyncio.get_running_loop()
                loop.create_task(_run())
            except RuntimeError:
                asyncio.run(_run())

    def _play_file(self, file_path: Path):
        """Plays audio in Windows background silently without popup window."""
        try:
            ps_script = (
                f"$wmp = New-Object -ComObject wmplayer.ocx; "
                f"$media = $wmp.newMedia('{str(file_path.resolve())}'); "
                f"$wmp.currentPlaylist.appendItem($media); "
                f"$wmp.controls.play(); "
                f"while ($wmp.playState -ne 1) {{ Start-Sleep -Milliseconds 80 }}; "
                f"[System.Runtime.Interopservices.Marshal]::ReleaseComObject($wmp) | Out-Null"
            )
            subprocess.run(
                ["powershell", "-NoProfile", "-NonInteractive", "-Command", ps_script],
                creationflags=subprocess.CREATE_NO_WINDOW if hasattr(subprocess, "CREATE_NO_WINDOW") else 0,
                check=False
            )
        except Exception as e:
            print(f"[Audio Player Error] {e}")
