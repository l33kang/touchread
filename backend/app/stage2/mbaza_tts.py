from __future__ import annotations

import io
import time
import wave
from dataclasses import dataclass

import requests


@dataclass
class MbazaAudioResult:
    audio_bytes: bytes
    duration_seconds: float
    sample_rate: int
    generation_seconds: float


class MbazaTTS:
    """
    Adapter for the Mbaza Kinyarwanda TTS REST API.

    The Mbaza service must already be running, e.g.:
        http://localhost:6903
    """

    def __init__(
        self,
        base_url: str = "http://localhost:6903",
        username: str = "mbaza",
        password: str = "ttssecret",
        timeout: int = 480,
    ):
        self.base_url = base_url.rstrip("/")
        self.username = username
        self.password = password
        self.timeout = timeout

    def synthesize(self, text: str, lang: str = "kin") -> MbazaAudioResult:
        if not text or not text.strip():
            raise ValueError("Text must not be empty.")
        if lang != "kin":
            raise ValueError("Mbaza TTS supports only lang='kin'.")

        token_response = requests.post(
            f"{self.base_url}/token",
            data={"username": self.username, "password": self.password},
            timeout=self.timeout,
        )
        token_response.raise_for_status()
        token_data = token_response.json()
        access_token = token_data.get("access_token")
        token_type = token_data.get("token_type")
        if not isinstance(access_token, str) or not access_token:
            raise ValueError("Mbaza token response did not contain an access_token.")
        if not isinstance(token_type, str) or not token_type:
            raise ValueError("Mbaza token response did not contain a token_type.")

        generation_start = time.perf_counter()
        audio_response = requests.post(
            f"{self.base_url}/speak",
            headers={"Authorization": f"{token_type} {access_token}"},
            json={"text": text},
            timeout=self.timeout,
        )
        audio_response.raise_for_status()
        audio_bytes = audio_response.content
        generation_seconds = time.perf_counter() - generation_start

        try:
            with wave.open(io.BytesIO(audio_bytes), "rb") as audio_file:
                sample_rate = audio_file.getframerate()
                frame_count = audio_file.getnframes()
        except (EOFError, wave.Error) as exc:
            raise ValueError("Mbaza returned invalid WAV audio.") from exc

        if sample_rate <= 0 or frame_count <= 0:
            raise ValueError("Mbaza returned an empty WAV audio stream.")

        return MbazaAudioResult(
            audio_bytes=audio_bytes,
            duration_seconds=frame_count / sample_rate,
            sample_rate=sample_rate,
            generation_seconds=generation_seconds,
        )
