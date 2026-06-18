from __future__ import annotations

from agentic_video_generator.config import AppConfig


def test_app_config_loads_optional_narration_settings(monkeypatch, tmp_path) -> None:
    monkeypatch.setenv("GOOGLE_CLOUD_PROJECT", "project-123")
    monkeypatch.setenv("TTS_VOICE_NAME", "fil-ph-Neural2-A")
    monkeypatch.setenv("TTS_LANGUAGE_CODE", "fil-PH")
    monkeypatch.setenv("NARRATION_ORIGINAL_AUDIO_VOLUME", "0.35")
    monkeypatch.setenv("FFMPEG_BINARY", "ffmpeg")
    monkeypatch.setenv("VEO_EMPTY_RESULT_RETRIES", "3")
    monkeypatch.setenv("VEO_RETRY_BACKOFF_SECONDS", "7")

    config = AppConfig.from_env()

    assert config.tts_voice_name == "fil-ph-Neural2-A"
    assert config.tts_language_code == "fil-PH"
    assert config.narration_original_audio_volume == 0.35
    assert config.ffmpeg_binary == "ffmpeg"
    assert config.veo_empty_result_retries == 3
    assert config.veo_retry_backoff_seconds == 7


def test_app_config_loads_openrouter_settings_without_google_cloud(monkeypatch) -> None:
    monkeypatch.delenv("GOOGLE_CLOUD_PROJECT", raising=False)
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key")
    monkeypatch.setenv("OPENROUTER_MODEL", "openrouter/model")
    monkeypatch.setenv("OPENROUTER_APP_NAME", "video-creator")

    config = AppConfig.from_env(require_google_cloud=False)

    assert config.openrouter_api_key == "test-key"
    assert config.openrouter_model == "openrouter/model"
    assert config.openrouter_app_name == "video-creator"
