from __future__ import annotations

from pathlib import Path

from agentic_video_generator.models import ReelSpec
from agentic_video_generator.providers.narration import NarrationProvider


class _FakeResponse:
    def __init__(self, audio_content: bytes) -> None:
        self.audio_content = audio_content


class _FakeClient:
    def __init__(self) -> None:
        self.calls: list[dict[str, object]] = []

    def synthesize_speech(self, *, request):
        self.calls.append(
            {
                "request": request,
            }
        )
        return _FakeResponse(b"audio-bytes")


def test_narration_provider_writes_wav_from_tts_response(tmp_path: Path) -> None:
    client = _FakeClient()

    provider = NarrationProvider(
        client=client,
        default_language="fil-PH",
        voice_name="fil-ph-Neural2-A",
    )
    item = ReelSpec(id="reel-001", narration="Tahimik ang gabi.", duration_seconds=8)

    output_path = provider.generate(item=item, output_dir=tmp_path, language="fil-PH")

    assert output_path == tmp_path / "narration.wav"
    assert output_path.read_bytes() == b"audio-bytes"

    request = client.calls[0]["request"]
    assert request["input"]["text"] == "Tahimik ang gabi."
    assert request["voice"]["language_code"] == "fil-PH"
    assert request["voice"]["name"] == "fil-ph-Neural2-A"
    assert request["audio_config"]["audio_encoding"] == "LINEAR16"


def test_narration_provider_applies_metadata_controls(tmp_path: Path) -> None:
    client = _FakeClient()

    provider = NarrationProvider(
        client=client,
        default_language="fil-PH",
        voice_name="fil-ph-Neural2-A",
    )
    item = ReelSpec(
        id="reel-001",
        narration="Tahimik ang gabi.",
        duration_seconds=8,
        metadata={
            "tts_speaking_rate": 1.1,
            "tts_pitch": -3.0,
            "tts_volume_gain_db": 2.0,
            "tts_effects_profile_id": ["telephony-class-application"],
            "tts_ssml": "<speak><prosody rate='slow'>Tahimik ang gabi.</prosody></speak>",
            "tts_input_mode": "ssml",
        },
    )

    output_path = provider.generate(item=item, output_dir=tmp_path, language="fil-PH")

    assert output_path == tmp_path / "narration.wav"
    request = client.calls[0]["request"]
    assert request["input"]["ssml"] == "<speak><prosody rate='slow'>Tahimik ang gabi.</prosody></speak>"
    assert request["audio_config"]["speaking_rate"] == 1.1
    assert request["audio_config"]["pitch"] == -3.0
    assert request["audio_config"]["volume_gain_db"] == 2.0
    assert request["audio_config"]["effects_profile_id"] == ["telephony-class-application"]


def test_narration_provider_uses_narration_style_preset_when_metadata_missing(tmp_path: Path) -> None:
    client = _FakeClient()

    provider = NarrationProvider(
        client=client,
        default_language="fil-PH",
        voice_name="fil-ph-Neural2-A",
    )
    item = ReelSpec(
        id="reel-001",
        narration="Tahimik ang gabi.",
        narration_style="Filipino female voice-over, calm, mysterious.",
        duration_seconds=8,
    )

    provider.generate(item=item, output_dir=tmp_path, language="fil-PH")

    request = client.calls[0]["request"]
    assert request["audio_config"]["audio_encoding"] == "LINEAR16"
    assert request["audio_config"]["speaking_rate"] == 0.88
    assert request["audio_config"]["pitch"] == -2.0
