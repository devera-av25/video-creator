from __future__ import annotations

import logging
from pathlib import Path

from agentic_video_generator.queue_reel_generator import QueueReelGenerator
from agentic_video_generator.topic_queue import TopicRow


class _FakeOpenRouterClient:
    def generate_reel_json(self, prompt: str) -> str:
        assert "Tiny Exotic Pets" in prompt
        return '{"video_reels":[{"visual_subject":"Intro","narration":"Hook","audio_direction":"Hit","shot_direction":"Montage"},{"visual_subject":"One","narration":"One","audio_direction":"A","shot_direction":"S"},{"visual_subject":"Two","narration":"Two","audio_direction":"A","shot_direction":"S"},{"visual_subject":"Three","narration":"Three","audio_direction":"A","shot_direction":"S"},{"visual_subject":"Four","narration":"Four","audio_direction":"A","shot_direction":"S"},{"visual_subject":"Five","narration":"Five","audio_direction":"A","shot_direction":"S"},{"visual_subject":"Outro","narration":"Outro","audio_direction":"Resolve","shot_direction":"Pull-back"}]}'


class _BadOpenRouterClient:
    def generate_reel_json(self, prompt: str) -> str:
        assert "Tiny Exotic Pets" in prompt
        return '{"unexpected":"shape"}'


class _FakeQueue:
    def __init__(self, workbook_path: Path) -> None:
        self.workbook_path = workbook_path
        self.done_calls: list[tuple[str, str]] = []
        self.failed_calls: list[tuple[str, str]] = []

    def claim_next_topic(self) -> TopicRow:
        return TopicRow(
            workbook_path=str(self.workbook_path),
            sheet_name="TO PROCESS",
            row_index=2,
            id="23",
            series="Weird Pets",
            topic="Tiny Exotic Pets",
            hook="Smaller than your fingertip pets",
            visual_complexity="Low",
            remark="",
            status="on-going",
        )

    def mark_done(self, topic: TopicRow, remark: str) -> None:
        self.done_calls.append((topic.id, remark))

    def mark_failed(self, topic: TopicRow, remark: str) -> None:
        self.failed_calls.append((topic.id, remark))


def test_generate_next_logs_high_level_queue_stages(monkeypatch, tmp_path: Path, caplog) -> None:
    queue = _FakeQueue(tmp_path / "topics.xlsx")
    template_path = tmp_path / "template.md"
    template_path.write_text("VIDEO_TOPIC={TOPIC}\n", encoding="utf-8")

    generator = object.__new__(QueueReelGenerator)
    generator.config = object()
    generator.openrouter = _FakeOpenRouterClient()

    monkeypatch.setattr("agentic_video_generator.queue_reel_generator.TopicWorkbook", lambda path: queue)
    caplog.set_level(logging.INFO, logger="agentic_video_generator.queue_reel_generator")

    output_path = generator.generate_next(
        workbook_path=tmp_path / "topics.xlsx",
        template_path=template_path,
        output_root=tmp_path / "inputs",
    )

    assert output_path == tmp_path / "inputs" / "weird_pets" / "23-tiny-exotic-pets" / "reel_0.json"
    assert not (output_path.parent / "openrouter_response.txt").exists()
    assert "Starting queue generation" in caplog.text
    assert "Loading workbook queue" in caplog.text
    assert "Claimed topic 23: Tiny Exotic Pets" in caplog.text
    assert "Loading prompt template" in caplog.text
    assert "Building OpenRouter prompt" in caplog.text
    assert "Requesting OpenRouter generation" in caplog.text
    assert "Normalizing model output" in caplog.text
    assert "Writing artifacts" in caplog.text
    assert "Updating workbook status to Done" in caplog.text
    assert "Queue generation completed" in caplog.text


def test_generate_next_writes_raw_response_only_when_normalization_fails(monkeypatch, tmp_path: Path) -> None:
    queue = _FakeQueue(tmp_path / "topics.xlsx")
    template_path = tmp_path / "template.md"
    template_path.write_text("VIDEO_TOPIC={TOPIC}\n", encoding="utf-8")

    generator = object.__new__(QueueReelGenerator)
    generator.config = object()
    generator.openrouter = _BadOpenRouterClient()

    monkeypatch.setattr("agentic_video_generator.queue_reel_generator.TopicWorkbook", lambda path: queue)

    try:
        generator.generate_next(
            workbook_path=tmp_path / "topics.xlsx",
            template_path=template_path,
            output_root=tmp_path / "inputs",
        )
    except Exception as error:
        assert "video_reels" in str(error)
    else:
        raise AssertionError("Expected generate_next() to fail on invalid model payload.")

    topic_dir = tmp_path / "inputs" / "weird_pets" / "23-tiny-exotic-pets"
    assert (topic_dir / "openrouter_response.txt").read_text(encoding="utf-8") == '{"unexpected":"shape"}'
    assert not (topic_dir / "reel_0.json").exists()
    assert queue.failed_calls
