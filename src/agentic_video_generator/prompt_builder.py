from __future__ import annotations

from pathlib import Path

from agentic_video_generator.topic_queue import TopicRow


def load_prompt_template(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def build_scene_generation_prompt(template: str, topic: TopicRow) -> str:
    prompt = template.replace("{TOPIC}", topic.topic)
    context_lines = [
        "",
        "TOPIC CONTEXT:",
        f"Series: {topic.series}",
        f"Hook: {topic.hook}",
        f"Visual Complexity: {topic.visual_complexity}",
        f"Source Row ID: {topic.id}",
    ]
    return f"{prompt.rstrip()}\n" + "\n".join(context_lines) + "\n"
