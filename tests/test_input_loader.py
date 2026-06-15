from __future__ import annotations

import json
from pathlib import Path

import pytest

from agentic_video_generator.input_loader import InputValidationError, load_input_file


def _write(tmp_path: Path, payload: dict) -> Path:
    input_path = tmp_path / "input.json"
    input_path.write_text(json.dumps(payload), encoding="utf-8")
    return input_path


def test_load_input_file_requires_non_empty_video_reels(tmp_path: Path) -> None:
    input_path = _write(tmp_path, {"video_reels": []})

    with pytest.raises(InputValidationError, match="video_reels"):
        load_input_file(input_path)


def test_load_input_file_rejects_missing_id(tmp_path: Path) -> None:
    input_path = _write(tmp_path, {"video_reels": [{"prompt": "Scene prompt"}]})

    with pytest.raises(InputValidationError, match="id"):
        load_input_file(input_path)


def test_load_input_file_rejects_duplicate_ids(tmp_path: Path) -> None:
    input_path = _write(
        tmp_path,
        {
            "video_reels": [
                {"id": "reel-001", "prompt": "First"},
                {"id": "reel-001", "prompt": "Second"},
            ]
        },
    )

    with pytest.raises(InputValidationError, match="Duplicate"):
        load_input_file(input_path)


def test_load_input_file_requires_prompt_or_visual_subject(tmp_path: Path) -> None:
    input_path = _write(tmp_path, {"video_reels": [{"id": "reel-001"}]})

    with pytest.raises(InputValidationError, match="visual_subject"):
        load_input_file(input_path)


def test_load_input_file_parses_reel_fields(tmp_path: Path) -> None:
    input_path = _write(
        tmp_path,
        {
            "video_reels": [
                {
                    "id": "reel-001",
                    "visual_subject": "Emergency room panic.",
                    "reel_text": "3 facts about hospitals",
                    "topic": "Healthcare",
                    "hook_text": "You won't believe #2",
                    "cta": "Follow for more",
                    "narration": "Nagsimula ang lahat sa isang simpleng emergency.",
                    "narration_style": "Serious Filipino female voice-over.",
                    "audio_direction": "Hospital alarms and running footsteps.",
                    "shot_direction": "Slow push-in toward the doorway.",
                }
            ]
        },
    )

    spec = load_input_file(input_path)

    reel = spec.video_reels[0]
    assert reel.prompt == ""
    assert reel.visual_subject == "Emergency room panic."
    assert reel.reel_text == "3 facts about hospitals"
    assert reel.topic == "Healthcare"
    assert reel.hook_text == "You won't believe #2"
    assert reel.cta == "Follow for more"
    assert reel.narration == "Nagsimula ang lahat sa isang simpleng emergency."


def test_load_input_file_accepts_visual_subject_without_prompt(tmp_path: Path) -> None:
    input_path = _write(
        tmp_path,
        {"video_reels": [{"id": "reel-001", "visual_subject": "Emergency room panic."}]},
    )

    spec = load_input_file(input_path)

    assert spec.video_reels[0].visual_subject == "Emergency room panic."


def test_load_input_file_defaults_continuity_mode_to_scene(tmp_path: Path) -> None:
    input_path = _write(tmp_path, {"video_reels": [{"id": "reel-001", "prompt": "Scene prompt"}]})

    spec = load_input_file(input_path)

    assert spec.video_reels[0].continuity_mode == "scene"


def test_load_input_file_parses_explicit_continuity_mode(tmp_path: Path) -> None:
    input_path = _write(
        tmp_path,
        {"video_reels": [{"id": "reel-001", "prompt": "Scene prompt", "continuity_mode": "reset"}]},
    )

    spec = load_input_file(input_path)

    assert spec.video_reels[0].continuity_mode == "reset"


def test_load_input_file_normalizes_continue_continuity_mode_to_scene(tmp_path: Path) -> None:
    input_path = _write(
        tmp_path,
        {"video_reels": [{"id": "reel-001", "prompt": "Scene prompt", "continuity_mode": "continue"}]},
    )

    spec = load_input_file(input_path)

    assert spec.video_reels[0].continuity_mode == "scene"


def test_load_input_file_normalizes_legacy_character_continuity_mode_to_reset(tmp_path: Path) -> None:
    input_path = _write(
        tmp_path,
        {"video_reels": [{"id": "reel-001", "prompt": "Scene prompt", "continuity_mode": "character"}]},
    )

    spec = load_input_file(input_path)

    assert spec.video_reels[0].continuity_mode == "reset"


def test_load_input_file_parses_references(tmp_path: Path) -> None:
    input_path = _write(
        tmp_path,
        {
            "video_reels": [
                {
                    "id": "reel-001",
                    "visual_subject": "Scene",
                    "references": [
                        {"name": "door", "local_path": "references/door.png"},
                    ],
                }
            ]
        },
    )

    spec = load_input_file(input_path)

    references = spec.video_reels[0].references
    assert len(references) == 1
    assert references[0].name == "door"
    assert references[0].local_path == "references/door.png"


def test_load_input_file_applies_defaults_to_reels(tmp_path: Path) -> None:
    input_path = _write(
        tmp_path,
        {
            "defaults": {"aspect_ratio": "16:9", "duration_seconds": 6},
            "video_reels": [{"id": "reel-001", "prompt": "Scene prompt"}],
        },
    )

    spec = load_input_file(input_path)

    reel = spec.video_reels[0]
    assert reel.aspect_ratio == "16:9"
    assert reel.duration_seconds == 6


def test_load_input_file_merges_defaults_metadata_with_reel_metadata(tmp_path: Path) -> None:
    input_path = _write(
        tmp_path,
        {
            "defaults": {
                "metadata": {
                    "voice_over_language": "fil-PH",
                    "tts_speaking_rate": 0.96,
                }
            },
            "video_reels": [
                {
                    "id": "reel-001",
                    "prompt": "Scene prompt",
                    "metadata": {
                        "tags": ["movie-1"],
                        "tts_speaking_rate": 1.04,
                    },
                }
            ],
        },
    )

    spec = load_input_file(input_path)

    assert spec.video_reels[0].metadata == {
        "voice_over_language": "fil-PH",
        "tts_speaking_rate": 1.04,
        "tags": ["movie-1"],
    }
