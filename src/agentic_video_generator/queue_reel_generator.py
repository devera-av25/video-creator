from __future__ import annotations

import json
import logging
import re
from pathlib import Path

from agentic_video_generator.prompt_builder import build_scene_generation_prompt, load_prompt_template
from agentic_video_generator.providers.openrouter import OpenRouterClient
from agentic_video_generator.reel_normalizer import normalize_reel_document
from agentic_video_generator.topic_queue import TopicWorkbook
from agentic_video_generator.utils import to_jsonable

logger = logging.getLogger(__name__)


class QueueReelGenerator:
    def __init__(self, config) -> None:
        self.config = config
        self.openrouter = OpenRouterClient(config)

    def generate_next(self, workbook_path: Path, template_path: Path, output_root: Path) -> Path:
        logger.info(
            "Starting queue generation: workbook=%s template=%s output_root=%s",
            workbook_path,
            template_path,
            output_root,
        )
        logger.info("Loading workbook queue")
        queue = TopicWorkbook(workbook_path)
        topic = queue.claim_next_topic()
        topic_dir = output_root / _series_slug(topic.series) / f"{topic.id}-{_slugify(topic.topic)}"
        raw_content: str | None = None
        logger.info("Claimed topic %s: %s", topic.id, topic.topic)
        try:
            logger.info("Loading prompt template")
            template = load_prompt_template(template_path)
            logger.info("Building OpenRouter prompt")
            prompt = build_scene_generation_prompt(template, topic)
            logger.info("Requesting OpenRouter generation")
            raw_content = self.openrouter.generate_reel_json(prompt)
            logger.info("Normalizing model output")
            normalized = normalize_reel_document(raw_content, topic)

            logger.info("Writing artifacts to %s", topic_dir)
            topic_dir.mkdir(parents=True, exist_ok=True)
            output_path = topic_dir / "reel_0.json"
            output_path.write_text(json.dumps(to_jsonable(normalized), indent=2, ensure_ascii=False), encoding="utf-8")
            logger.info("Updating workbook status to Done")
            queue.mark_done(topic, str(output_path))
            logger.info("Queue generation completed: %s", output_path)
            return output_path
        except Exception as error:
            if raw_content is not None:
                topic_dir.mkdir(parents=True, exist_ok=True)
                (topic_dir / "openrouter_response.txt").write_text(raw_content, encoding="utf-8")
            logger.exception("Queue generation failed for topic %s", topic.id)
            queue.mark_failed(topic, str(error))
            raise


def _slugify(value: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")
    return slug or "untitled-topic"


def _series_slug(value: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "_", value.lower()).strip("_")
    return slug or "generated"
