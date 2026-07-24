import unittest
from unittest.mock import patch

from foodgraph.voice import ElevenLabsVoiceProvider, VoiceAnswerFormatter, VoiceProviderError, voice_settings


class FakeResponse:
    def __init__(self, payload: bytes) -> None: self.payload = payload
    def __enter__(self): return self
    def __exit__(self, *_): return None
    def read(self): return self.payload


class FakeStreamResponse:
    def __init__(self, chunks: list[bytes]) -> None:
        self.chunks = iter(chunks)
        self.closed = False

    def read(self, _size: int) -> bytes:
        return next(self.chunks, b"")

    def close(self) -> None:
        self.closed = True


class VoiceTests(unittest.TestCase):
    def test_formatter_only_accepts_certified_payloads(self) -> None:
        response = {
            "content": "I found two products. I displayed the source.",
            "certificate": {"grounding_check": "passed", "sources": ["source"]},
        }
        self.assertEqual(VoiceAnswerFormatter.format(response), response["content"])
        with self.assertRaises(VoiceProviderError):
            VoiceAnswerFormatter.format({"content": "invented", "certificate": {}})

    def test_voice_configuration_never_requires_a_browser_secret(self) -> None:
        settings = voice_settings({"FOODGRAPH_VOICE_DEFAULT_LANGUAGE": "ro"})
        self.assertFalse(settings.tts_configured)
        self.assertFalse(settings.realtime_stt_configured)
        self.assertFalse(settings.agent_configured)
        self.assertEqual(settings.language, "ro")
        self.assertTrue(settings.save_transcripts)
        self.assertFalse(settings.save_audio)
        self.assertEqual(settings.max_session_seconds, 600)
        self.assertEqual(settings.vad_silence_threshold_secs, 1.2)

    def test_conversational_agent_url_is_server_minted(self) -> None:
        settings = voice_settings(
            {
                "ELEVENLABS_API_KEY": "server-only-key",
                "ELEVENLABS_AGENT_ID": "agent_foodgraph",
            }
        )
        self.assertTrue(settings.agent_configured)
        with patch(
            "foodgraph.voice.urlopen",
            return_value=FakeResponse(
                b'{"signed_url":"wss://api.elevenlabs.io/v1/convai/conversation?signed=1"}'
            ),
        ) as mocked:
            signed_url = ElevenLabsVoiceProvider(settings).conversation_signed_url()

        request = mocked.call_args.args[0]
        self.assertTrue(signed_url.startswith("wss://"))
        self.assertIn("agent_id=agent_foodgraph", request.full_url)
        self.assertEqual(request.headers["Xi-api-key"], "server-only-key")

    def test_realtime_scribe_token_is_short_lived_and_server_minted(self) -> None:
        settings = voice_settings({"ELEVENLABS_API_KEY": "server-only-key"})
        with patch(
            "foodgraph.voice.urlopen",
            return_value=FakeResponse(b'{"token":"sutkn_short_lived"}'),
        ) as mocked:
            token = ElevenLabsVoiceProvider(settings).realtime_token()

        request = mocked.call_args.args[0]
        self.assertEqual(token, "sutkn_short_lived")
        self.assertEqual(request.method, "POST")
        self.assertEqual(
            request.full_url,
            "https://api.elevenlabs.io/v1/single-use-token/realtime_scribe",
        )
        self.assertEqual(request.headers["Xi-api-key"], "server-only-key")

    def test_realtime_scribe_rejects_invalid_provider_token(self) -> None:
        settings = voice_settings({"ELEVENLABS_API_KEY": "server-only-key"})
        with patch(
            "foodgraph.voice.urlopen",
            return_value=FakeResponse(b'{"token":"not-single-use"}'),
        ):
            with self.assertRaises(VoiceProviderError):
                ElevenLabsVoiceProvider(settings).realtime_token()

    def test_certified_speech_is_streamed_without_full_buffering(self) -> None:
        settings = voice_settings(
            {
                "ELEVENLABS_API_KEY": "server-only-key",
                "ELEVENLABS_VOICE_ID": "voice-id",
            }
        )
        response = FakeStreamResponse([b"first", b"second"])
        with patch("foodgraph.voice.urlopen", return_value=response):
            chunks = ElevenLabsVoiceProvider(settings).speech_chunks("Certified.")
            self.assertEqual(list(chunks), [b"first", b"second"])
        self.assertTrue(response.closed)

    def test_scribe_transcription_is_parsed_without_live_provider_call(self) -> None:
        settings = voice_settings({"ELEVENLABS_API_KEY": "test-key"})
        with patch("foodgraph.voice.urlopen", return_value=FakeResponse(b'{"text":"Gaseste ovaz","language_code":"ron"}')):
            result = ElevenLabsVoiceProvider(settings).transcribe(b"fake-audio", content_type="audio/webm", language="ron")
        self.assertEqual(result, {"text": "Gaseste ovaz", "language": "ron"})


if __name__ == "__main__":
    unittest.main()
