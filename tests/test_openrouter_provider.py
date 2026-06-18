from __future__ import annotations

import json

import pytest

from agentic_video_generator.config import AppConfig
from agentic_video_generator.providers.openrouter import OpenRouterClient, OpenRouterError


def _config() -> AppConfig:
    return AppConfig(
        google_cloud_project=None,
        google_cloud_location="us-central1",
        veo_model="veo-3.0-generate-001",
        veo_reference_image_model="veo-3.1-generate-001",
        imagen_model="imagen-4.0-ultra-generate-001",
        tts_voice_name=None,
        tts_language_code="en-US",
        narration_original_audio_volume=0.35,
        ffmpeg_binary="ffmpeg",
        poll_interval_seconds=10,
        http_timeout_seconds=30,
        veo_empty_result_retries=2,
        veo_retry_backoff_seconds=5,
        default_output_dir=None,  # type: ignore[arg-type]
        openrouter_api_key="test-key",
        openrouter_model="openrouter/model",
        openrouter_base_url="https://openrouter.ai/api/v1/chat/completions",
        openrouter_timeout_seconds=60,
        openrouter_http_referer="https://example.com",
        openrouter_app_name="video-creator",
    )


def test_openrouter_client_extracts_string_content() -> None:
    client = OpenRouterClient(_config())
    response = json.dumps(
        {
            "choices": [
                {
                    "message": {
                        "content": "{\"video_reels\": []}",
                    }
                }
            ]
        }
    )

    assert client._extract_content(response) == "{\"video_reels\": []}"


def test_openrouter_client_extracts_text_parts_from_content_array() -> None:
    client = OpenRouterClient(_config())
    response = json.dumps(
        {
            "choices": [
                {
                    "message": {
                        "content": [
                            {"type": "text", "text": "{\"video_reels\": []}"},
                        ]
                    }
                }
            ]
        }
    )

    assert client._extract_content(response) == "{\"video_reels\": []}"


def test_openrouter_client_rejects_missing_choices() -> None:
    client = OpenRouterClient(_config())

    with pytest.raises(OpenRouterError, match="choices"):
        client._extract_content(json.dumps({"choices": []}))
