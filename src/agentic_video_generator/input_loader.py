from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from agentic_video_generator.models import (
    BatchInputSpec,
    ImageGenerationSpec,
    ReelSpec,
    ReferenceSpec,
)

_VALID_CONTINUITY_MODES = {"scene", "reset"}
_CONTINUITY_ALIASES = {"continue": "scene", "character": "reset"}


class InputValidationError(ValueError):
    """Raised when an input document does not satisfy the reel input contract."""


def load_input_file(path: Path) -> BatchInputSpec:
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except json.JSONDecodeError as error:
        raise InputValidationError(f"Input file '{path}' is not valid JSON: {error}") from error

    if not isinstance(data, dict):
        raise InputValidationError("Input root must be a JSON object.")

    defaults = _dict_value(data.get("defaults"), "defaults")
    raw_reels = data.get("video_reels")
    if not isinstance(raw_reels, list) or not raw_reels:
        raise InputValidationError("Input must define a non-empty 'video_reels' array.")

    seen_ids: set[str] = set()
    reels: list[ReelSpec] = []
    for index, raw_reel in enumerate(raw_reels):
        reel = _parse_reel(raw_reel=raw_reel, defaults=defaults, index=index)
        if reel.id in seen_ids:
            raise InputValidationError(f"Duplicate reel id '{reel.id}'.")
        seen_ids.add(reel.id)
        reels.append(reel)

    return BatchInputSpec(video_reels=reels, defaults=defaults)


def _parse_reel(raw_reel: Any, defaults: dict[str, Any], index: int) -> ReelSpec:
    if not isinstance(raw_reel, dict):
        raise InputValidationError(f"video_reels[{index}] must be an object.")

    reel_id = _string_value(raw_reel.get("id"))
    if not reel_id:
        raise InputValidationError(f"video_reels[{index}] is missing a non-empty 'id'.")

    prompt = _string_value(raw_reel.get("prompt"))
    visual_subject = _string_value(raw_reel.get("visual_subject"))
    if not prompt and not visual_subject:
        raise InputValidationError(
            f"Reel '{reel_id}' must define either 'prompt' or 'visual_subject'."
        )

    metadata = _merge_metadata(defaults.get("metadata"), raw_reel.get("metadata"))

    return ReelSpec(
        id=reel_id,
        prompt=prompt,
        visual_subject=visual_subject,
        reel_text=_string_value(raw_reel.get("reel_text")),
        topic=_string_value(raw_reel.get("topic")),
        hook_text=_string_value(raw_reel.get("hook_text")),
        cta=_string_value(raw_reel.get("cta")),
        narration=_string_value(raw_reel.get("narration")),
        narration_style=_string_value(raw_reel.get("narration_style")),
        audio_direction=_string_value(raw_reel.get("audio_direction")),
        shot_direction=_string_value(raw_reel.get("shot_direction")),
        negative_prompt=_resolved_string(raw_reel, defaults, "negative_prompt", ""),
        aspect_ratio=_resolved_string(raw_reel, defaults, "aspect_ratio", "9:16"),
        number_of_videos=_resolved_int(raw_reel, defaults, "number_of_videos", 1),
        duration_seconds=_resolved_int(raw_reel, defaults, "duration_seconds", 8),
        person_generation=_resolved_string(raw_reel, defaults, "person_generation", "allow_all"),
        generate_audio=_resolved_bool(raw_reel, defaults, "generate_audio", True),
        resolution=_resolved_string(raw_reel, defaults, "resolution", "1080p"),
        seed=_resolved_int(raw_reel, defaults, "seed", 0),
        continuity_mode=_continuity_mode_value(
            raw_reel.get("continuity_mode", defaults.get("continuity_mode"))
        ),
        veo_model=_resolved_optional_string(raw_reel, defaults, "veo_model"),
        references=_parse_references(raw_reel.get("references"), reel_id),
        image_generations=_parse_image_generations(raw_reel, reel_id),
        metadata=metadata,
    )


def _parse_references(raw_references: Any, reel_id: str) -> list[ReferenceSpec]:
    if raw_references is None:
        return []
    if not isinstance(raw_references, list):
        raise InputValidationError(f"Reel '{reel_id}' has a non-array 'references' value.")

    references: list[ReferenceSpec] = []
    for index, raw_reference in enumerate(raw_references):
        if not isinstance(raw_reference, dict):
            raise InputValidationError(f"Reel '{reel_id}' references[{index}] must be an object.")
        name = _string_value(raw_reference.get("name"))
        if not name:
            raise InputValidationError(f"Reel '{reel_id}' references[{index}] is missing 'name'.")
        local_path = _string_value(raw_reference.get("local_path")) or None
        remote_url = _string_value(raw_reference.get("remote_url")) or None
        if not local_path and not remote_url:
            raise InputValidationError(
                f"Reel '{reel_id}' reference '{name}' must define 'local_path' or 'remote_url'."
            )
        references.append(
            ReferenceSpec(
                name=name,
                local_path=local_path,
                remote_url=remote_url,
                mime_type=_string_value(raw_reference.get("mime_type")) or None,
            )
        )
    return references


def _parse_image_generations(raw_reel: dict[str, Any], reel_id: str) -> list[ImageGenerationSpec]:
    generations: list[ImageGenerationSpec] = []
    for key in ("image_generations", "generated_reference_images"):
        raw_value = raw_reel.get(key)
        if raw_value is None:
            continue
        if not isinstance(raw_value, list):
            raise InputValidationError(f"Reel '{reel_id}' has a non-array '{key}' value.")
        for index, raw_generation in enumerate(raw_value):
            if not isinstance(raw_generation, dict):
                raise InputValidationError(f"Reel '{reel_id}' {key}[{index}] must be an object.")
            generation_id = _string_value(raw_generation.get("id"))
            prompt = _string_value(raw_generation.get("prompt"))
            if not generation_id or not prompt:
                raise InputValidationError(
                    f"Reel '{reel_id}' {key}[{index}] requires non-empty 'id' and 'prompt'."
                )
            generations.append(
                ImageGenerationSpec(
                    id=generation_id,
                    prompt=prompt,
                    negative_prompt=_string_value(raw_generation.get("negative_prompt")),
                    number_of_images=_int_value(raw_generation.get("number_of_images"), 1),
                    aspect_ratio=_string_value(raw_generation.get("aspect_ratio")) or "9:16",
                    person_generation=_string_value(raw_generation.get("person_generation")) or "allow_all",
                    safety_filter_level=_string_value(raw_generation.get("safety_filter_level")) or None,
                    add_watermark=_bool_value(raw_generation.get("add_watermark"), True),
                )
            )
    return generations


def _merge_metadata(default_metadata: Any, reel_metadata: Any) -> dict[str, Any]:
    merged: dict[str, Any] = {}
    if isinstance(default_metadata, dict):
        merged.update(default_metadata)
    if isinstance(reel_metadata, dict):
        merged.update(reel_metadata)
    return merged


def _resolved_string(raw_reel: dict[str, Any], defaults: dict[str, Any], key: str, fallback: str) -> str:
    if key in raw_reel:
        return _string_value(raw_reel.get(key))
    if key in defaults:
        return _string_value(defaults.get(key))
    return fallback


def _resolved_optional_string(raw_reel: dict[str, Any], defaults: dict[str, Any], key: str) -> str | None:
    if key in raw_reel:
        return _string_value(raw_reel.get(key)) or None
    if key in defaults:
        return _string_value(defaults.get(key)) or None
    return None


def _resolved_int(raw_reel: dict[str, Any], defaults: dict[str, Any], key: str, fallback: int) -> int:
    if key in raw_reel:
        return _int_value(raw_reel.get(key), fallback)
    if key in defaults:
        return _int_value(defaults.get(key), fallback)
    return fallback


def _resolved_bool(raw_reel: dict[str, Any], defaults: dict[str, Any], key: str, fallback: bool) -> bool:
    if key in raw_reel:
        return _bool_value(raw_reel.get(key), fallback)
    if key in defaults:
        return _bool_value(defaults.get(key), fallback)
    return fallback


def _continuity_mode_value(value: Any) -> str:
    if not isinstance(value, str):
        return "scene"
    normalized = value.strip().lower()
    normalized = _CONTINUITY_ALIASES.get(normalized, normalized)
    if normalized in _VALID_CONTINUITY_MODES:
        return normalized
    return "scene"


def _string_value(value: Any) -> str:
    return value.strip() if isinstance(value, str) else ""


def _int_value(value: Any, fallback: int) -> int:
    if isinstance(value, bool):
        return fallback
    if isinstance(value, int):
        return value
    return fallback


def _bool_value(value: Any, fallback: bool) -> bool:
    return value if isinstance(value, bool) else fallback


def _dict_value(value: Any, label: str) -> dict[str, Any]:
    if value is None:
        return {}
    if not isinstance(value, dict):
        raise InputValidationError(f"'{label}' must be an object.")
    return value
