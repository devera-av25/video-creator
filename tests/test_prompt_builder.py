from __future__ import annotations

from agentic_video_generator.prompt_builder import build_scene_generation_prompt
from agentic_video_generator.topic_queue import TopicRow


def test_build_scene_generation_prompt_injects_topic_and_row_context() -> None:
    template = "VIDEO_TOPIC={TOPIC}"
    topic = TopicRow(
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

    prompt = build_scene_generation_prompt(template, topic)

    assert "VIDEO_TOPIC=Tiny Exotic Pets" in prompt
    assert "Series: Weird Pets" in prompt
    assert "Hook: Smaller than your fingertip pets" in prompt
    assert "Visual Complexity: Low" in prompt
