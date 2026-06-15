from __future__ import annotations

from pathlib import Path
from typing import Any

from agentic_video_generator.models import ReelSpec


class NarrationProvider:
    STYLE_PRESETS: dict[str, dict[str, float]] = {
        "calm": {"speaking_rate": 0.92, "pitch": -1.0, "volume_gain_db": -1.0},
        "mysterious": {"speaking_rate": 0.88, "pitch": -2.0, "volume_gain_db": -1.5},
        "urgent": {"speaking_rate": 1.08, "pitch": 1.2, "volume_gain_db": 0.8},
        "dramatic": {"speaking_rate": 0.96, "pitch": -0.4, "volume_gain_db": 1.2},
        "intimate": {"speaking_rate": 0.9, "pitch": -1.3, "volume_gain_db": -1.8},
    }

    def __init__(
        self,
        client: Any,
        default_language: str,
        voice_name: str,
    ) -> None:
        self.client = client
        self.default_language = default_language
        self.voice_name = voice_name

    @classmethod
    def from_config(cls, config: Any) -> "NarrationProvider | None":
        if not config.tts_voice_name:
            return None

        from google.cloud import texttospeech_v1

        client = texttospeech_v1.TextToSpeechClient()
        return cls(
            client=client,
            default_language=config.tts_language_code,
            voice_name=config.tts_voice_name,
        )

    def generate(self, item: ReelSpec, output_dir: Path, language: str | None = None) -> Path:
        output_dir.mkdir(parents=True, exist_ok=True)
        narration_path = output_dir / "narration.wav"
        metadata = item.metadata if isinstance(item.metadata, dict) else {}

        input_payload: dict[str, str]
        ssml_input = metadata.get("tts_ssml")
        input_mode = str(metadata.get("tts_input_mode", "")).strip().lower()
        if isinstance(ssml_input, str) and ssml_input.strip() and input_mode in {"", "ssml"}:
            input_payload = {"ssml": ssml_input}
        else:
            input_payload = {"text": item.narration}

        style_settings = self._resolve_style_settings(item=item)
        speaking_rate = self._float_or_none(metadata.get("tts_speaking_rate"))
        pitch = self._float_or_none(metadata.get("tts_pitch"))
        volume_gain_db = self._float_or_none(metadata.get("tts_volume_gain_db"))

        if speaking_rate is None:
            speaking_rate = style_settings.get("speaking_rate")
        if pitch is None:
            pitch = style_settings.get("pitch")
        if volume_gain_db is None:
            volume_gain_db = style_settings.get("volume_gain_db")

        effects_profile_id = metadata.get("tts_effects_profile_id")
        normalized_effects: list[str] | None = None
        if isinstance(effects_profile_id, list):
            normalized_effects = [value for value in effects_profile_id if isinstance(value, str) and value.strip()]

        audio_config: dict[str, Any] = {"audio_encoding": "LINEAR16"}
        if speaking_rate is not None:
            audio_config["speaking_rate"] = self._clamp(speaking_rate, minimum=0.25, maximum=4.0)
        if pitch is not None:
            audio_config["pitch"] = self._clamp(pitch, minimum=-20.0, maximum=20.0)
        if volume_gain_db is not None:
            audio_config["volume_gain_db"] = self._clamp(volume_gain_db, minimum=-96.0, maximum=16.0)
        if normalized_effects:
            audio_config["effects_profile_id"] = normalized_effects

        request = {
            "input": input_payload,
            "voice": {
                "language_code": language or self.default_language,
                "name": self.voice_name,
            },
            "audio_config": audio_config,
        }
        response = self.client.synthesize_speech(request=request)
        narration_path.write_bytes(response.audio_content)
        return narration_path

    def _resolve_style_settings(self, item: ReelSpec) -> dict[str, float]:
        metadata = item.metadata if isinstance(item.metadata, dict) else {}
        preset = metadata.get("tts_style_preset")
        if isinstance(preset, str):
            preset_key = preset.strip().lower()
            if preset_key in self.STYLE_PRESETS:
                return dict(self.STYLE_PRESETS[preset_key])

        style_text = item.narration_style.lower()
        if any(keyword in style_text for keyword in ("urgent", "panic", "fast", "intense")):
            return dict(self.STYLE_PRESETS["urgent"])
        if any(keyword in style_text for keyword in ("mysterious", "ominous", "eerie", "dread")):
            return dict(self.STYLE_PRESETS["mysterious"])
        if any(keyword in style_text for keyword in ("dramatic", "cinematic", "powerful")):
            return dict(self.STYLE_PRESETS["dramatic"])
        if any(keyword in style_text for keyword in ("intimate", "soft", "whisper", "heartbreaking")):
            return dict(self.STYLE_PRESETS["intimate"])
        if any(keyword in style_text for keyword in ("calm", "steady", "gentle")):
            return dict(self.STYLE_PRESETS["calm"])
        return {}

    def _float_or_none(self, value: Any) -> float | None:
        if value is None:
            return None
        if isinstance(value, (int, float)):
            return float(value)
        return None

    def _clamp(self, value: float, minimum: float, maximum: float) -> float:
        return max(minimum, min(maximum, value))
