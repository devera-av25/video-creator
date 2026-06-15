from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Literal

ContinuityMode = Literal["scene", "reset"]


@dataclass
class ReferenceSpec:
    name: str
    local_path: str | None = None
    remote_url: str | None = None
    mime_type: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "local_path": self.local_path,
            "remote_url": self.remote_url,
            "mime_type": self.mime_type,
        }


@dataclass
class ResolvedReference:
    name: str
    path: Path
    source: str
    local_path: str | None = None
    remote_url: str | None = None
    mime_type: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "path": str(self.path),
            "source": self.source,
            "local_path": self.local_path,
            "remote_url": self.remote_url,
            "mime_type": self.mime_type,
        }


@dataclass
class ImageGenerationSpec:
    id: str
    prompt: str
    negative_prompt: str = ""
    number_of_images: int = 1
    aspect_ratio: str = "9:16"
    person_generation: str = "allow_all"
    safety_filter_level: str | None = None
    add_watermark: bool = True

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "prompt": self.prompt,
            "negative_prompt": self.negative_prompt,
            "number_of_images": self.number_of_images,
            "aspect_ratio": self.aspect_ratio,
            "person_generation": self.person_generation,
            "safety_filter_level": self.safety_filter_level,
            "add_watermark": self.add_watermark,
        }


@dataclass
class ReelSpec:
    id: str
    prompt: str = ""
    visual_subject: str = ""
    reel_text: str = ""
    topic: str = ""
    hook_text: str = ""
    cta: str = ""
    narration: str = ""
    narration_style: str = ""
    audio_direction: str = ""
    shot_direction: str = ""
    negative_prompt: str = ""
    aspect_ratio: str = "9:16"
    number_of_videos: int = 1
    duration_seconds: int = 8
    person_generation: str = "allow_all"
    generate_audio: bool = True
    resolution: str = "1080p"
    seed: int = 0
    continuity_mode: ContinuityMode = "scene"
    veo_model: str | None = None
    references: list[ReferenceSpec] = field(default_factory=list)
    image_generations: list[ImageGenerationSpec] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "prompt": self.prompt,
            "visual_subject": self.visual_subject,
            "reel_text": self.reel_text,
            "topic": self.topic,
            "hook_text": self.hook_text,
            "cta": self.cta,
            "narration": self.narration,
            "narration_style": self.narration_style,
            "audio_direction": self.audio_direction,
            "shot_direction": self.shot_direction,
            "negative_prompt": self.negative_prompt,
            "aspect_ratio": self.aspect_ratio,
            "number_of_videos": self.number_of_videos,
            "duration_seconds": self.duration_seconds,
            "person_generation": self.person_generation,
            "generate_audio": self.generate_audio,
            "resolution": self.resolution,
            "seed": self.seed,
            "continuity_mode": self.continuity_mode,
            "veo_model": self.veo_model,
            "references": [reference.to_dict() for reference in self.references],
            "image_generations": [generation.to_dict() for generation in self.image_generations],
            "metadata": self.metadata,
        }

    def spec_hash(self) -> str:
        canonical = json.dumps(self.to_dict(), sort_keys=True, ensure_ascii=False)
        return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


@dataclass
class BatchInputSpec:
    video_reels: list[ReelSpec] = field(default_factory=list)
    defaults: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "defaults": self.defaults,
            "video_reels": [reel.to_dict() for reel in self.video_reels],
        }


@dataclass
class RunItemState:
    status: str
    spec_hash: str
    started_at: str | None = None
    completed_at: str | None = None
    error: str | None = None
    outputs: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "status": self.status,
            "spec_hash": self.spec_hash,
            "started_at": self.started_at,
            "completed_at": self.completed_at,
            "error": self.error,
            "outputs": list(self.outputs),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "RunItemState":
        return cls(
            status=data["status"],
            spec_hash=data["spec_hash"],
            started_at=data.get("started_at"),
            completed_at=data.get("completed_at"),
            error=data.get("error"),
            outputs=list(data.get("outputs", [])),
        )


@dataclass
class RunManifest:
    run_id: str
    input_file: str
    status: str
    created_at: str
    updated_at: str
    item_order: list[str] = field(default_factory=list)
    current_item_id: str | None = None
    items: dict[str, RunItemState] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "run_id": self.run_id,
            "input_file": self.input_file,
            "status": self.status,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "item_order": list(self.item_order),
            "current_item_id": self.current_item_id,
            "items": {item_id: state.to_dict() for item_id, state in self.items.items()},
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "RunManifest":
        return cls(
            run_id=data["run_id"],
            input_file=data["input_file"],
            status=data["status"],
            created_at=data["created_at"],
            updated_at=data["updated_at"],
            item_order=list(data.get("item_order", [])),
            current_item_id=data.get("current_item_id"),
            items={item_id: RunItemState.from_dict(state) for item_id, state in data.get("items", {}).items()},
        )
