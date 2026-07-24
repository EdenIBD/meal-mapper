"""Small, provider-boundary helpers for certified FoodGraph voice output."""

from __future__ import annotations

import json
import uuid
from collections.abc import Iterator, Mapping
from dataclasses import dataclass
from urllib.parse import urlencode
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


class VoiceProviderError(RuntimeError):
    """A safe public failure from the optional voice provider."""


@dataclass(frozen=True, slots=True)
class VoiceSettings:
    provider: str
    api_key: str | None
    agent_id: str | None
    voice_id: str | None
    language: str
    save_transcripts: bool
    save_audio: bool
    max_session_seconds: int
    vad_silence_threshold_secs: float

    @property
    def tts_configured(self) -> bool:
        return self.provider == "elevenlabs" and bool(self.api_key and self.voice_id)

    @property
    def realtime_stt_configured(self) -> bool:
        return self.provider == "elevenlabs" and bool(self.api_key)

    @property
    def agent_configured(self) -> bool:
        return self.provider == "elevenlabs" and bool(self.api_key and self.agent_id)


def voice_settings(environ: Mapping[str, str]) -> VoiceSettings:
    def enabled(name: str, default: str) -> bool:
        return (environ.get(name) or default).casefold() in {
            "1",
            "true",
            "yes",
        }

    max_session_seconds = min(
        1_800,
        max(60, int(environ.get("FOODGRAPH_VOICE_MAX_SESSION_SECONDS") or "600")),
    )
    vad_silence_threshold_secs = min(
        3.0,
        max(
            0.3,
            float(
                environ.get("FOODGRAPH_VOICE_VAD_SILENCE_SECONDS") or "1.2"
            ),
        ),
    )
    return VoiceSettings(
        provider=(environ.get("FOODGRAPH_VOICE_PROVIDER") or "elevenlabs").strip().lower(),
        api_key=environ.get("ELEVENLABS_API_KEY") or None,
        agent_id=environ.get("ELEVENLABS_AGENT_ID") or None,
        voice_id=environ.get("ELEVENLABS_VOICE_ID") or None,
        language=(environ.get("FOODGRAPH_VOICE_DEFAULT_LANGUAGE") or "ro").strip()[:16],
        save_transcripts=enabled("FOODGRAPH_VOICE_SAVE_TRANSCRIPTS", "true"),
        save_audio=enabled("FOODGRAPH_VOICE_SAVE_AUDIO", "false"),
        max_session_seconds=max_session_seconds,
        vad_silence_threshold_secs=vad_silence_threshold_secs,
    )


class VoiceAnswerFormatter:
    """Render a short spoken answer from the already-certified payload only."""

    @staticmethod
    def format(response: Mapping[str, object]) -> str:
        certificate = response.get("certificate")
        if not isinstance(certificate, Mapping) or certificate.get("grounding_check") != "passed":
            raise VoiceProviderError("FoodGraph could not certify this answer for voice playback.")
        content = " ".join(str(response.get("content") or "").split())
        if not content:
            raise VoiceProviderError("FoodGraph returned no certified answer to speak.")
        # First two sentences keep audio scannable without letting another model paraphrase facts.
        sentences = content.replace("?", ".").replace("!", ".").split(".")
        spoken = ". ".join(part.strip() for part in sentences if part.strip())[:520].rstrip(".")
        sources = certificate.get("sources")
        if isinstance(sources, (list, tuple)) and sources and "source" not in spoken.casefold():
            spoken += ". I displayed the verified source"
        return spoken + "."


class ElevenLabsVoiceProvider:
    """The only ElevenLabs call site; credentials stay on the FastAPI process."""

    def __init__(self, settings: VoiceSettings) -> None:
        self.settings = settings

    def realtime_token(self) -> str:
        if not self.settings.realtime_stt_configured:
            raise VoiceProviderError(
                "Live voice transcription is not configured on this FoodGraph server."
            )
        request = Request(
            "https://api.elevenlabs.io/v1/single-use-token/realtime_scribe",
            data=b"",
            headers={
                "xi-api-key": self.settings.api_key or "",
                "Accept": "application/json",
            },
            method="POST",
        )
        try:
            with urlopen(request, timeout=10) as response:  # nosec B310: fixed HTTPS provider URL
                payload = json.loads(response.read().decode())
        except (HTTPError, URLError, TimeoutError, ValueError) as error:
            raise VoiceProviderError(
                "FoodGraph could not start live transcription."
            ) from error
        token = payload.get("token") if isinstance(payload, dict) else None
        if not isinstance(token, str) or not token.startswith("sutkn_"):
            raise VoiceProviderError(
                "FoodGraph received an invalid live-transcription token."
            )
        return token

    def conversation_signed_url(self) -> str:
        """Mint a short-lived URL for the configured private ElevenLabs agent."""

        if not self.settings.agent_configured:
            raise VoiceProviderError(
                "The ElevenLabs conversational agent is not configured."
            )
        query = urlencode({"agent_id": self.settings.agent_id or ""})
        request = Request(
            "https://api.elevenlabs.io/v1/convai/conversation/get-signed-url?"
            + query,
            headers={
                "xi-api-key": self.settings.api_key or "",
                "Accept": "application/json",
            },
        )
        try:
            with urlopen(request, timeout=10) as response:  # nosec B310: fixed HTTPS provider URL
                payload = json.loads(response.read().decode())
        except (HTTPError, URLError, TimeoutError, ValueError) as error:
            raise VoiceProviderError(
                "FoodGraph could not connect to the ElevenLabs voice agent."
            ) from error
        signed_url = payload.get("signed_url") if isinstance(payload, dict) else None
        if not isinstance(signed_url, str) or not signed_url.startswith("wss://"):
            raise VoiceProviderError(
                "FoodGraph received an invalid ElevenLabs conversation URL."
            )
        return signed_url

    def stream_speech(self, text: str) -> bytes:
        if not self.settings.tts_configured:
            raise VoiceProviderError("Voice playback is unavailable; your certified text answer is still shown.")
        payload = json.dumps({"text": text, "model_id": "eleven_multilingual_v2"}).encode()
        request = Request(
            f"https://api.elevenlabs.io/v1/text-to-speech/{self.settings.voice_id}/stream",
            data=payload,
            headers={"xi-api-key": self.settings.api_key or "", "Content-Type": "application/json", "Accept": "audio/mpeg"},
            method="POST",
        )
        try:
            with urlopen(request, timeout=20) as response:  # nosec B310: fixed HTTPS provider URL
                return response.read()
        except (HTTPError, URLError, TimeoutError) as error:
            raise VoiceProviderError("Voice playback failed. You can continue with the certified text answer.") from error

    def speech_chunks(self, text: str) -> Iterator[bytes]:
        """Yield provider audio without buffering the whole spoken answer."""

        if not self.settings.tts_configured:
            raise VoiceProviderError(
                "Voice playback is unavailable; your certified text answer is still shown."
            )
        payload = json.dumps(
            {"text": text, "model_id": "eleven_multilingual_v2"}
        ).encode()
        request = Request(
            f"https://api.elevenlabs.io/v1/text-to-speech/{self.settings.voice_id}/stream",
            data=payload,
            headers={
                "xi-api-key": self.settings.api_key or "",
                "Content-Type": "application/json",
                "Accept": "audio/mpeg",
            },
            method="POST",
        )
        try:
            response = urlopen(request, timeout=20)  # nosec B310: fixed HTTPS provider URL
        except (HTTPError, URLError, TimeoutError) as error:
            raise VoiceProviderError(
                "Voice playback failed. You can continue with the certified text answer."
            ) from error

        def chunks() -> Iterator[bytes]:
            try:
                while chunk := response.read(16 * 1024):
                    yield chunk
            finally:
                response.close()

        return chunks()

    def transcribe(self, audio: bytes, *, content_type: str, language: str | None = None) -> dict[str, str]:
        if not self.settings.realtime_stt_configured or not audio:
            raise VoiceProviderError("Voice transcription is unavailable; type your question instead.")
        boundary = f"foodgraph-{uuid.uuid4().hex}"
        fields = [
            f"--{boundary}\r\nContent-Disposition: form-data; name=\"model_id\"\r\n\r\nscribe_v2\r\n".encode(),
        ]
        if language:
            fields.append(f"--{boundary}\r\nContent-Disposition: form-data; name=\"language_code\"\r\n\r\n{language}\r\n".encode())
        fields.extend([
            f"--{boundary}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"voice.webm\"\r\nContent-Type: {content_type}\r\n\r\n".encode(),
            audio,
            f"\r\n--{boundary}--\r\n".encode(),
        ])
        request = Request("https://api.elevenlabs.io/v1/speech-to-text", data=b"".join(fields), headers={"xi-api-key": self.settings.api_key, "Content-Type": f"multipart/form-data; boundary={boundary}", "Accept": "application/json"}, method="POST")
        try:
            with urlopen(request, timeout=30) as response:  # nosec B310: fixed HTTPS provider URL
                payload = json.loads(response.read().decode())
        except (HTTPError, URLError, TimeoutError, ValueError) as error:
            raise VoiceProviderError("Voice transcription failed. You can continue by typing.") from error
        text = payload.get("text") if isinstance(payload, dict) else None
        if not isinstance(text, str) or not text.strip():
            raise VoiceProviderError("FoodGraph received no usable voice transcript.")
        return {"text": text.strip(), "language": str(payload.get("language_code") or language or "")}
