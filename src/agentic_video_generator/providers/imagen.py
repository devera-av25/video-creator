from __future__ import annotations

from pathlib import Path
from typing import cast

import vertexai
from PIL import Image as PILImage
from vertexai.preview.vision_models import ImageGenerationModel

from agentic_video_generator.config import AppConfig
from agentic_video_generator.models import ImageGenerationSpec, ResolvedReference


class ImagenProvider:
    def __init__(self, config: AppConfig) -> None:
        vertexai.init(project=config.google_cloud_project, location=config.google_cloud_location)
        self.model = ImageGenerationModel.from_pretrained(config.imagen_model)

    def generate(self, item_id: str, spec: ImageGenerationSpec, output_dir: Path) -> list[ResolvedReference]:
        output_dir.mkdir(parents=True, exist_ok=True)
        response = self.model.generate_images(
            prompt=spec.prompt,
            number_of_images=spec.number_of_images,
            aspect_ratio=spec.aspect_ratio,
            negative_prompt=spec.negative_prompt,
            person_generation=spec.person_generation,
            safety_filter_level=spec.safety_filter_level or "",
            add_watermark=spec.add_watermark,
        )

        resolved: list[ResolvedReference] = []
        for index, image in enumerate(response):
            pil_image = cast(PILImage.Image, image._pil_image)
            destination = output_dir / f"{spec.id}_{index + 1:02d}.png"
            pil_image.save(destination)
            resolved.append(
                ResolvedReference(
                    name=f"{spec.id}_{index + 1:02d}",
                    path=destination,
                    source="generated",
                    mime_type="image/png",
                )
            )
        return resolved
