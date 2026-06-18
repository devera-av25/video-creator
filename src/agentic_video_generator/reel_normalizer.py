from __future__ import annotations

import json
from typing import Any

from agentic_video_generator.topic_queue import TopicRow


class ReelNormalizationError(ValueError):
    """Raised when an OpenRouter reel payload cannot be normalized safely."""


DEFAULTS = {
    "aspect_ratio": "9:16",
    "duration_seconds": 8,
    "number_of_videos": 1,
    "person_generation": "allow_adult",
    "generate_audio": True,
    "resolution": "1080p",
    "continuity_mode": "reset",
    "seed": 0,
    "metadata": {
        "narration_source": "tts",
        "voice_over_language": "en-US",
        "tts_style_preset": "energetic",
        "tts_speaking_rate": 1.05,
        "tts_pitch": 0.0,
        "tts_volume_gain_db": 0.0,
    },
}


def normalize_reel_document(raw_content: str, topic: TopicRow) -> dict[str, Any]:
    payload = _load_json_document(raw_content)
    raw_reels = payload.get("video_reels")
    if not isinstance(raw_reels, list):
        raise ReelNormalizationError("Generated payload must contain a 'video_reels' array.")
    if len(raw_reels) < 7:
        raise ReelNormalizationError("Generated payload must contain at least 7 scenes.")

    defaults = _merge_defaults(payload.get("defaults"))
    video_reels = [_normalize_scene(scene, topic, index) for index, scene in enumerate(raw_reels)]
    return {"defaults": defaults, "video_reels": video_reels}


def _load_json_document(raw_content: str) -> dict[str, Any]:
    stripped = raw_content.strip()
    if stripped.startswith("```"):
        lines = stripped.splitlines()
        if len(lines) >= 3 and lines[-1].strip() == "```":
            stripped = "\n".join(lines[1:-1]).strip()
    try:
        payload = json.loads(stripped)
    except json.JSONDecodeError as error:
        raise ReelNormalizationError(f"Generated output is not valid JSON: {error}") from error
    if not isinstance(payload, dict):
        raise ReelNormalizationError("Generated output root must be a JSON object.")
    return payload


def _merge_defaults(raw_defaults: Any) -> dict[str, Any]:
    defaults = json.loads(json.dumps(DEFAULTS))
    if isinstance(raw_defaults, dict):
        metadata = raw_defaults.get("metadata")
        defaults.update({key: value for key, value in raw_defaults.items() if key != "metadata"})
        if isinstance(metadata, dict):
            defaults_metadata = defaults.get("metadata", {})
            defaults["metadata"] = {**defaults_metadata, **metadata}
    return defaults


def _normalize_scene(raw_scene: Any, topic: TopicRow, index: int) -> dict[str, Any]:
    if not isinstance(raw_scene, dict):
        raise ReelNormalizationError(f"video_reels[{index}] must be an object.")

    normalized = dict(raw_scene)
    prompt = _string(normalized.get("prompt"))
    visual_subject = _string(normalized.get("visual_subject"))
    if not prompt and not visual_subject:
        raise ReelNormalizationError(
            f"video_reels[{index}] must include a non-empty 'visual_subject' or 'prompt'."
        )

    for field in ("narration", "audio_direction", "shot_direction"):
        if not _string(normalized.get(field)):
            raise ReelNormalizationError(f"video_reels[{index}] is missing required field '{field}'.")

    normalized["id"] = f"scene_{index:03d}"
    normalized["topic"] = _string(normalized.get("topic")) or topic.topic
    normalized["category"] = _string(normalized.get("category")) or topic.series or topic.topic
    normalized["references"] = []
    metadata = normalized.get("metadata")
    normalized["metadata"] = {
        **(metadata if isinstance(metadata, dict) else {}),
        "source_row_id": topic.id,
        "source_series": topic.series,
    }
    return normalized


def _string(value: Any) -> str:
    return value.strip() if isinstance(value, str) else ""
