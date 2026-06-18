from __future__ import annotations

import json

import pytest

from agentic_video_generator.reel_normalizer import ReelNormalizationError, normalize_reel_document
from agentic_video_generator.topic_queue import TopicRow


def _topic_row() -> TopicRow:
    return TopicRow(
        workbook_path="topics.xlsx",
        sheet_name="TO PROCESS",
        row_index=2,
        id="23",
        series="Weird Pets",
        topic="Tiny Exotic Pets",
        hook="Smaller than your fingertip pets",
        visual_complexity="Low",
        remark="",
        status="",
    )


def test_normalize_reel_document_strips_code_fences_and_assigns_scene_ids() -> None:
    content = {
        "video_reels": [
            {
                "fact_text": "Intro fact",
                "category": "weird pets",
                "narration": "Hook narration.",
                "audio_direction": "Bass hit.",
                "shot_direction": "Fast montage.",
                "visual_subject": "Tiny unusual pets in quick cuts.",
                "references": ["Bad reference value"],
            },
            *[
                {
                    "fact_text": f"Fact {index}",
                    "category": "weird pets",
                    "narration": f"Narration {index}",
                    "audio_direction": "Ambient sound.",
                    "shot_direction": "Close-up.",
                    "visual_subject": f"Pet subject {index}",
                    "verified": True,
                    "source": "Research source",
                    "references": [{"name": "not-used", "remote_url": "https://example.com/ref.png"}],
                }
                for index in range(1, 6)
            ],
            {
                "fact_text": "Outro fact",
                "category": "weird pets",
                "narration": "Outro narration.",
                "audio_direction": "Resolve music.",
                "shot_direction": "Clean pull-back.",
                "visual_subject": "Quiet pet habitat.",
                "references": ["Also discarded"],
            },
        ]
    }
    raw = f"```json\n{json.dumps(content)}\n```"

    normalized = normalize_reel_document(raw, _topic_row())

    assert normalized["defaults"]["aspect_ratio"] == "9:16"
    assert len(normalized["video_reels"]) == 7
    assert normalized["video_reels"][0]["id"] == "scene_000"
    assert normalized["video_reels"][1]["id"] == "scene_001"
    assert normalized["video_reels"][0]["topic"] == "Tiny Exotic Pets"
    assert normalized["video_reels"][0]["metadata"]["source_row_id"] == "23"
    assert normalized["video_reels"][1]["verified"] is True
    assert normalized["video_reels"][1]["source"] == "Research source"
    assert normalized["video_reels"][0]["references"] == []
    assert normalized["video_reels"][1]["references"] == []


def test_normalize_reel_document_rejects_missing_visual_or_prompt() -> None:
    content = {
        "video_reels": [
            {
                "fact_text": f"Fact {index}",
                "category": "weird pets",
                "narration": f"Narration {index}",
                "audio_direction": "Ambient sound.",
                "shot_direction": "Close-up.",
            }
            for index in range(7)
        ]
    }

    with pytest.raises(ReelNormalizationError, match="visual_subject"):
        normalize_reel_document(json.dumps(content), _topic_row())


def test_normalize_reel_document_requires_minimum_scene_count() -> None:
    content = {
        "video_reels": [
            {
                "fact_text": f"Fact {index}",
                "category": "weird pets",
                "narration": f"Narration {index}",
                "audio_direction": "Ambient sound.",
                "shot_direction": "Close-up.",
                "visual_subject": f"Pet subject {index}",
            }
            for index in range(6)
        ]
    }

    with pytest.raises(ReelNormalizationError, match="at least 7 scenes"):
        normalize_reel_document(json.dumps(content), _topic_row())
