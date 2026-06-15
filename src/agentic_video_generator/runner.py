from __future__ import annotations

import json
import logging
from dataclasses import replace
from pathlib import Path
from typing import Any

from agentic_video_generator.config import AppConfig
from agentic_video_generator.input_loader import load_input_file
from agentic_video_generator.media import MediaMixer
from agentic_video_generator.models import ReelSpec, ResolvedReference
from agentic_video_generator.providers.narration import NarrationProvider
from agentic_video_generator.providers.veo import VeoProvider
from agentic_video_generator.reference_resolver import ReferenceResolver
from agentic_video_generator.state import RunManifestStore
from agentic_video_generator.utils import to_jsonable, utc_now_iso

logger = logging.getLogger(__name__)


class BatchRunner:
    def __init__(self, config: AppConfig) -> None:
        self.config = config
        self.veo_provider = VeoProvider(config)
        self.narration_provider = NarrationProvider.from_config(config)
        self.media_mixer = MediaMixer(
            ffmpeg_binary=config.ffmpeg_binary,
            original_audio_volume=config.narration_original_audio_volume,
        )

    def run(self, input_file: Path, output_dir: Path) -> Path:
        spec = load_input_file(input_file)
        manifest_store = RunManifestStore(run_dir=output_dir)
        manifest = manifest_store.load_or_initialize(spec=spec, input_file=input_file)
        input_root = self._reference_root()
        resolver = ReferenceResolver(
            cache_dir=output_dir / "cache" / "references",
            http_timeout_seconds=self.config.http_timeout_seconds,
        )
        spec_map = {reel.id: reel for reel in spec.video_reels}

        next_item_id = manifest_store.next_pending_item_id(manifest)
        while next_item_id:
            item = spec_map[next_item_id]
            item_dir = output_dir / "items" / item.id
            metadata_path = item_dir / "metadata.json"
            try:
                logger.info("Starting item %s", item.id)
                manifest_store.mark_item_running(manifest, item.id)
                resolved_references = resolver.resolve_optional(
                    item_id=item.id,
                    references=item.references,
                    input_root=input_root,
                )
                continuity_reference = self._resolve_continuity_reference(
                    manifest=manifest,
                    item_id=item.id,
                    output_dir=output_dir,
                )
                all_references = self._merge_references(
                    scene_references=resolved_references,
                    continuity_reference=continuity_reference,
                    continuity_mode=item.continuity_mode,
                )
                scene_item = replace(item, prompt=self._build_scene_prompt(item=item))
                saved_videos, provider_metadata = self.veo_provider.generate(
                    item=scene_item,
                    references=all_references,
                    output_dir=item_dir,
                )
                narration_language = self._narration_language(scene_item)
                final_videos, narration_audio_path = self._maybe_add_narration(
                    item=scene_item,
                    item_dir=item_dir,
                    saved_videos=saved_videos,
                    language=narration_language,
                )
                narration_text_path = self._write_narration_text(item=scene_item, item_dir=item_dir)
                self._write_item_metadata(
                    metadata_path=metadata_path,
                    item=scene_item,
                    resolved_references=all_references,
                    saved_videos=saved_videos,
                    final_videos=final_videos,
                    narration_audio_path=narration_audio_path,
                    narration_language=narration_language,
                    provider_metadata=provider_metadata,
                )
                manifest_store.mark_item_completed(
                    manifest,
                    item.id,
                    outputs=self._relative_output_paths(
                        output_dir=output_dir,
                        paths=[
                            *saved_videos,
                            *([narration_audio_path] if narration_audio_path else []),
                            *([narration_text_path] if narration_text_path else []),
                            *final_videos,
                            metadata_path,
                        ],
                    ),
                )
                logger.info("Completed item %s", item.id)
            except Exception as error:
                manifest_store.mark_item_failed(manifest, item.id, str(error))
                logger.exception("Item %s failed", item.id)
                raise
            next_item_id = manifest_store.next_pending_item_id(manifest)

        return manifest_store.manifest_path

    def _merge_references(
        self,
        scene_references: list[ResolvedReference],
        continuity_reference: ResolvedReference | None = None,
        continuity_mode: str = "scene",
    ) -> list[ResolvedReference]:
        if continuity_mode == "scene" and continuity_reference is not None:
            return [continuity_reference, *scene_references]
        return list(scene_references)

    def _resolve_continuity_reference(
        self,
        manifest: Any,
        item_id: str,
        output_dir: Path,
    ) -> ResolvedReference | None:
        previous_item_id = self._previous_item_id(item_order=manifest.item_order, item_id=item_id)
        if previous_item_id is None:
            return None

        previous_state = manifest.items.get(previous_item_id)
        if previous_state is None or previous_state.status != "completed":
            return None

        for output in previous_state.outputs:
            if not output.endswith(".mp4"):
                continue
            path = output_dir / output
            if path.exists():
                return ResolvedReference(
                    name=f"{previous_item_id}-continuity",
                    path=path,
                    source="local",
                    mime_type="video/mp4",
                )
        return None

    def _previous_item_id(self, item_order: list[str], item_id: str) -> str | None:
        try:
            index = item_order.index(item_id)
        except ValueError:
            return None
        if index == 0:
            return None
        return item_order[index - 1]

    def _build_scene_prompt(self, item: ReelSpec) -> str:
        prompt_sections: list[str] = []
        if item.prompt:
            prompt_sections.append(item.prompt)
        if item.visual_subject:
            prompt_sections.append(f"Visual:\n{item.visual_subject}")
        if item.audio_direction:
            prompt_sections.append(f"Audio direction:\n{item.audio_direction}")
        if item.shot_direction:
            prompt_sections.append(f"Shot direction:\n{item.shot_direction}")
        if self._narration_source(item) == "video" and item.narration.strip():
            audio_lines = [
                "Audio rule:",
                "Speak the following narration as a clear voice-over, matched to the visuals. "
                "Do not add any other dialogue or announcer lines beyond this narration.",
            ]
            if item.narration_style.strip():
                audio_lines.append(f"Narration style:\n{item.narration_style.strip()}")
            audio_lines.append(f"Narration:\n{item.narration.strip()}")
            prompt_sections.append("\n\n".join(audio_lines))
        else:
            prompt_sections.append(
                "Audio rule:\nDo not generate spoken narration, dialogue, announcer voice, reporter voice, or any audible spoken words. Ambient sound, nonverbal vocal reactions, and music only."
            )

        base_prompt = "\n\n".join(section for section in prompt_sections if section).strip()
        return base_prompt or item.prompt

    def _reference_root(self) -> Path:
        return Path.cwd().resolve()

    def _relative_output_paths(self, output_dir: Path, paths: list[Path]) -> list[str]:
        return list(dict.fromkeys(str(path.relative_to(output_dir)) for path in paths))

    def _narration_language(self, item: ReelSpec) -> str:
        language = item.metadata.get("voice_over_language")
        if isinstance(language, str) and language.strip():
            return language
        return self.config.tts_language_code

    def _narration_source(self, item: ReelSpec) -> str:
        source = item.metadata.get("narration_source")
        if isinstance(source, str) and source.strip().lower() == "video":
            return "video"
        return "tts"

    def _maybe_add_narration(
        self,
        item: ReelSpec,
        item_dir: Path,
        saved_videos: list[Path],
        language: str,
    ) -> tuple[list[Path], Path | None]:
        if self._narration_source(item) == "video":
            if item.narration.strip():
                logger.info(
                    "Using Veo-generated narration for item %s; skipping TTS synthesis.",
                    item.id,
                )
            return saved_videos, None
        if not item.narration.strip() or self.narration_provider is None:
            if item.narration.strip() and self.narration_provider is None:
                logger.warning(
                    "Skipping narration synthesis for item %s: narration provider is not configured.",
                    item.id,
                )
            return saved_videos, None

        narration_audio_path = self.narration_provider.generate(item=item, output_dir=item_dir, language=language)
        final_videos: list[Path] = []
        for video_path in saved_videos:
            destination = video_path.with_name(f"{video_path.stem}_narrated{video_path.suffix}")
            final_videos.append(
                self.media_mixer.mix(
                    video_path=video_path,
                    narration_path=narration_audio_path,
                    destination=destination,
                )
            )
        return final_videos, narration_audio_path

    def _write_narration_text(self, item: ReelSpec, item_dir: Path) -> Path | None:
        narration = item.narration.strip()
        if not narration:
            return None
        item_dir.mkdir(parents=True, exist_ok=True)
        narration_text_path = item_dir / "narration.txt"
        narration_text_path.write_text(f"{narration}\n", encoding="utf-8")
        return narration_text_path

    def _write_item_metadata(
        self,
        metadata_path: Path,
        item: ReelSpec,
        resolved_references: list[ResolvedReference],
        saved_videos: list[Path],
        final_videos: list[Path],
        narration_audio_path: Path | None,
        narration_language: str,
        provider_metadata: dict[str, Any],
    ) -> None:
        metadata_path.parent.mkdir(parents=True, exist_ok=True)
        metadata = {
            "id": item.id,
            "completed_at": utc_now_iso(),
            "prompt": item.prompt,
            "visual_subject": item.visual_subject,
            "reel_text": item.reel_text,
            "topic": item.topic,
            "hook_text": item.hook_text,
            "cta": item.cta,
            "narration": item.narration,
            "narration_style": item.narration_style,
            "audio_direction": item.audio_direction,
            "shot_direction": item.shot_direction,
            "negative_prompt": item.negative_prompt,
            "settings": {
                "aspect_ratio": item.aspect_ratio,
                "number_of_videos": item.number_of_videos,
                "duration_seconds": item.duration_seconds,
                "person_generation": item.person_generation,
                "generate_audio": item.generate_audio,
                "resolution": item.resolution,
                "seed": item.seed,
                "continuity_mode": item.continuity_mode,
                "veo_model": item.veo_model,
            },
            "references": [reference.to_dict() for reference in resolved_references],
            "generated_videos": [str(path) for path in final_videos],
            "source_videos": [str(path) for path in saved_videos],
            "narration_audio": str(narration_audio_path) if narration_audio_path else None,
            "narration_language": narration_language if item.narration.strip() else None,
            "provider": provider_metadata,
            "metadata": item.metadata,
        }
        metadata_path.write_text(json.dumps(to_jsonable(metadata), indent=2), encoding="utf-8")
