from __future__ import annotations

import time
import logging
import re
from dataclasses import replace
from pathlib import Path
from typing import Any

from google import genai
from google.genai import types

from agentic_video_generator.config import AppConfig
from agentic_video_generator.models import ReelSpec, ResolvedReference

logger = logging.getLogger(__name__)


class VeoProvider:
    MAX_REFERENCE_IMAGES = 3
    EXTENSION_SUPPORTED_DURATIONS: dict[str, int] = {
        "veo-3.1-lite-generate-001": 7,
    }

    def __init__(self, config: AppConfig) -> None:
        self.config = config
        self.client = genai.Client(
            project=config.google_cloud_project,
            location=config.google_cloud_location,
        )

    def generate(self, item: ReelSpec, references: list[ResolvedReference], output_dir: Path) -> tuple[list[Path], dict[str, Any]]:
        output_dir.mkdir(parents=True, exist_ok=True)
        max_attempts = max(1, self.config.veo_empty_result_retries + 1)
        last_diagnostic = ""

        base_model = self._base_model(item)
        duration_override = self._extension_duration_override(item=item, references=references)
        if duration_override is not None:
            logger.warning(
                "Clamping duration from %ss to %ss for item '%s' because a source video triggers "
                "video extension on model '%s'.",
                item.duration_seconds,
                duration_override,
                item.id,
                base_model,
            )

        for attempt in range(1, max_attempts + 1):
            attempt_item = self._item_for_attempt(item=item, attempt=attempt, duration_override=duration_override)
            source = self._build_source(item=attempt_item, references=references)
            generation_config = self._build_generation_config(item=attempt_item, references=references)
            model_name = self._resolve_model_for_request(
                base_model=base_model, generation_config=generation_config
            )

            operation = self.client.models.generate_videos(
                model=model_name,
                source=source,
                config=generation_config,
            )

            while not operation.done:
                time.sleep(self.config.poll_interval_seconds)
                operation = self.client.operations.get(operation)

            response = operation.result
            generated_videos = (response.generated_videos or []) if response else []
            if generated_videos:
                saved_videos: list[Path] = []
                for index, generated_video in enumerate(generated_videos, start=1):
                    destination = output_dir / f"video_{index:02d}.mp4"
                    saved_videos.append(self._save_generated_video(generated_video.video, destination))

                metadata = {
                    "operation_name": getattr(operation, "name", None),
                    "video_count": len(saved_videos),
                    "model_requested": base_model,
                    "model_used": model_name,
                    "reference_count": len(references),
                    "reference_image_count": len(generation_config.reference_images or []),
                    "attempt_count": attempt,
                }
                return saved_videos, metadata

            last_diagnostic = self._build_empty_generation_diagnostic(operation=operation, response=response)
            logger.warning(
                "No videos generated for item '%s' on attempt %s/%s. %s",
                item.id,
                attempt,
                max_attempts,
                last_diagnostic,
            )

            supported_duration = self._parse_supported_duration(last_diagnostic)
            if supported_duration is not None and supported_duration != attempt_item.duration_seconds:
                logger.warning(
                    "Adjusting duration to supported value %ss for item '%s' before the next attempt.",
                    supported_duration,
                    item.id,
                )
                duration_override = supported_duration

            if attempt < max_attempts:
                backoff_seconds = self.config.veo_retry_backoff_seconds * attempt
                if backoff_seconds > 0:
                    time.sleep(backoff_seconds)

        diagnostic_suffix = f" {last_diagnostic}" if last_diagnostic else ""
        raise RuntimeError(
            f"No videos were generated for item '{item.id}' after {max_attempts} attempts.{diagnostic_suffix}"
        )

    def _item_for_attempt(self, item: ReelSpec, attempt: int, duration_override: int | None = None) -> ReelSpec:
        updates: dict[str, Any] = {}
        if attempt > 1:
            updates["seed"] = item.seed + attempt - 1
        if duration_override is not None and duration_override != item.duration_seconds:
            updates["duration_seconds"] = duration_override
        if not updates:
            return item
        return replace(item, **updates)

    def _extension_duration_override(self, item: ReelSpec, references: list[ResolvedReference]) -> int | None:
        if self._primary_source_reference(item=item, references=references) is None:
            return None
        supported = self.EXTENSION_SUPPORTED_DURATIONS.get(self._base_model(item))
        if supported is None or supported == item.duration_seconds:
            return None
        return supported

    def _parse_supported_duration(self, diagnostic: str) -> int | None:
        match = re.search(r"supported durations are \[(\d+)", diagnostic)
        if match:
            return int(match.group(1))
        return None

    def _build_empty_generation_diagnostic(self, operation: Any, response: Any) -> str:
        details: list[str] = []
        operation_name = getattr(operation, "name", None)
        if operation_name:
            details.append(f"operation={operation_name}")

        operation_error = getattr(operation, "error", None)
        if operation_error:
            details.append(f"operation_error={self._compact_value(operation_error)}")

        for attribute in (
            "error",
            "errors",
            "prompt_feedback",
            "warnings",
            "safety_ratings",
            "blocked_reason",
            "block_reason",
            "message",
        ):
            value = getattr(response, attribute, None) if response is not None else None
            if value:
                details.append(f"{attribute}={self._compact_value(value)}")

        return " ".join(details)

    def _compact_value(self, value: Any, limit: int = 300) -> str:
        text = str(value).replace("\n", " ").strip()
        if len(text) <= limit:
            return text
        return f"{text[: limit - 3]}..."

    def _base_model(self, item: ReelSpec) -> str:
        return item.veo_model or self.config.veo_model

    def _resolve_model_for_request(
        self, base_model: str, generation_config: types.GenerateVideosConfig
    ) -> str:
        reference_images = generation_config.reference_images or []
        if not reference_images:
            return base_model
        reference_image_model = self.config.veo_reference_image_model
        if base_model != reference_image_model:
            logger.warning(
                "Switching Veo model from '%s' to '%s' because this request uses reference_images.",
                base_model,
                reference_image_model,
            )
        return reference_image_model

    def _build_source(self, item: ReelSpec, references: list[ResolvedReference]) -> types.GenerateVideosSource:
        prompt = item.prompt
        if item.negative_prompt:
            prompt = f"{prompt}\n\nNegative prompt:\n{item.negative_prompt}"
        source_kwargs: dict[str, Any] = {"prompt": prompt}

        primary_reference = self._primary_source_reference(item=item, references=references)
        if primary_reference is not None:
            if self._is_video_reference(primary_reference):
                source_kwargs["video"] = types.Video.from_file(
                    location=str(primary_reference.path),
                    mime_type=primary_reference.mime_type,
                )
            else:
                source_kwargs["image"] = types.Image.from_file(
                    location=str(primary_reference.path),
                    mime_type=primary_reference.mime_type,
                )
        return types.GenerateVideosSource(**source_kwargs)

    def _build_generation_config(
        self,
        item: ReelSpec,
        references: list[ResolvedReference],
    ) -> types.GenerateVideosConfig:
        config_kwargs: dict[str, Any] = {
            "aspect_ratio": item.aspect_ratio,
            "number_of_videos": item.number_of_videos,
            "duration_seconds": item.duration_seconds,
            "person_generation": item.person_generation,
            "generate_audio": item.generate_audio,
            "resolution": item.resolution,
            "seed": item.seed,
        }
        reference_images = self._build_reference_images(item=item, references=references)
        if reference_images:
            config_kwargs["reference_images"] = reference_images
        return types.GenerateVideosConfig(**config_kwargs)

    def _primary_source_reference(
        self,
        item: ReelSpec,
        references: list[ResolvedReference],
    ) -> ResolvedReference | None:
        for reference in references:
            if self._is_video_reference(reference):
                return reference
        return None

    def _build_reference_images(
        self,
        item: ReelSpec,
        references: list[ResolvedReference],
    ) -> list[types.VideoGenerationReferenceImage]:
        reference_images: list[types.VideoGenerationReferenceImage] = []
        for reference in references:
            if self._is_video_reference(reference):
                continue
            if len(reference_images) >= self.MAX_REFERENCE_IMAGES:
                break
            reference_images.append(
                types.VideoGenerationReferenceImage(
                    image=types.Image.from_file(
                        location=str(reference.path),
                        mime_type=reference.mime_type,
                    ),
                    reference_type=types.VideoGenerationReferenceType.ASSET,
                )
            )
        return reference_images

    def _is_video_reference(self, reference: ResolvedReference) -> bool:
        if reference.mime_type:
            return reference.mime_type.startswith("video/")
        return reference.path.suffix.lower() in {".mp4", ".mov", ".m4v", ".webm"}

    def _save_generated_video(self, video: Any, destination: Path) -> Path:
        if hasattr(video, "save"):
            video.save(str(destination))
            return destination
        if hasattr(video, "video_bytes") and video.video_bytes:
            destination.write_bytes(video.video_bytes)
            return destination
        raise RuntimeError(
            "Generated video object did not expose a supported persistence interface. "
            "Expected either .save(...) or .video_bytes."
        )
