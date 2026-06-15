from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv


@dataclass(frozen=True)
class AppConfig:
    google_cloud_project: str
    google_cloud_location: str
    veo_model: str
    veo_reference_image_model: str
    imagen_model: str
    tts_voice_name: str | None
    tts_language_code: str
    narration_original_audio_volume: float
    ffmpeg_binary: str
    poll_interval_seconds: int
    http_timeout_seconds: int
    veo_empty_result_retries: int
    veo_retry_backoff_seconds: int
    default_output_dir: Path

    @classmethod
    def from_env(cls) -> "AppConfig":
        load_dotenv()
        project = os.getenv("GOOGLE_CLOUD_PROJECT")
        if not project:
            raise ValueError("GOOGLE_CLOUD_PROJECT must be set in the environment or .env file.")
        return cls(
            google_cloud_project=project,
            google_cloud_location=os.getenv("GOOGLE_CLOUD_LOCATION", "us-central1"),
            veo_model=os.getenv("VEO_MODEL", "veo-3.0-generate-001"),
            veo_reference_image_model=os.getenv("VEO_REFERENCE_IMAGE_MODEL", "veo-3.1-generate-001"),
            imagen_model=os.getenv("IMAGEN_MODEL", "imagen-4.0-ultra-generate-001"),
            tts_voice_name=os.getenv("TTS_VOICE_NAME"),
            tts_language_code=os.getenv("TTS_LANGUAGE_CODE", "fil-PH"),
            narration_original_audio_volume=float(os.getenv("NARRATION_ORIGINAL_AUDIO_VOLUME", "0.35")),
            ffmpeg_binary=os.getenv("FFMPEG_BINARY", "ffmpeg"),
            poll_interval_seconds=int(os.getenv("POLL_INTERVAL_SECONDS", "10")),
            http_timeout_seconds=int(os.getenv("HTTP_TIMEOUT_SECONDS", "30")),
            veo_empty_result_retries=int(os.getenv("VEO_EMPTY_RESULT_RETRIES", "2")),
            veo_retry_backoff_seconds=int(os.getenv("VEO_RETRY_BACKOFF_SECONDS", "5")),
            default_output_dir=Path(os.getenv("DEFAULT_OUTPUT_DIR", "outputs")),
        )
