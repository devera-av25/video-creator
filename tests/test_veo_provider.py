from __future__ import annotations

from pathlib import Path
from typing import Any

from google.genai import types

from agentic_video_generator.models import ReelSpec, ResolvedReference
from agentic_video_generator.providers.veo import VeoProvider


class _FakeOperation:
    def __init__(self, result: Any, name: str = "operations/fake", done: bool = True) -> None:
        self.result = result
        self.name = name
        self.done = done
        self.error = None


class _FakeModelsApi:
    def __init__(self, operations: list[_FakeOperation]) -> None:
        self._operations = operations
        self.calls: list[dict[str, Any]] = []

    def generate_videos(self, model: str, source: Any, config: Any) -> _FakeOperation:
        self.calls.append({"model": model, "source": source, "config": config})
        return self._operations.pop(0)


class _FakeOperationsApi:
    def get(self, operation: _FakeOperation) -> _FakeOperation:
        return operation


class _FakeClient:
    def __init__(self, operations: list[_FakeOperation]) -> None:
        self.models = _FakeModelsApi(operations)
        self.operations = _FakeOperationsApi()


def test_build_source_keeps_image_references_out_of_primary_source(tmp_path: Path) -> None:
    image_path = tmp_path / "hero.png"
    image_path.write_bytes(b"image-bytes")
    item = ReelSpec(id="reel-001", prompt="Scene prompt")
    reference = ResolvedReference(name="hero", path=image_path, source="local", mime_type="image/png")

    provider = object.__new__(VeoProvider)
    source = provider._build_source(item=item, references=[reference])
    config = provider._build_generation_config(item=item, references=[reference])

    assert source.prompt == "Scene prompt"
    assert source.image is None
    assert config.reference_images == [
        types.VideoGenerationReferenceImage(
            image=types.Image.from_file(location=str(image_path), mime_type="image/png"),
            reference_type=types.VideoGenerationReferenceType.ASSET,
        )
    ]


def test_build_source_attaches_first_reference_video(tmp_path: Path) -> None:
    video_path = tmp_path / "continuity.mp4"
    video_path.write_bytes(b"video-bytes")
    item = ReelSpec(id="reel-002", prompt="Next scene prompt")
    reference = ResolvedReference(name="continuity", path=video_path, source="local", mime_type="video/mp4")

    provider = object.__new__(VeoProvider)
    source = provider._build_source(item=item, references=[reference])
    config = provider._build_generation_config(item=item, references=[reference])

    assert source.prompt == "Next scene prompt"
    assert source.video == types.Video.from_file(location=str(video_path), mime_type="video/mp4")
    assert config.reference_images is None


def test_build_generation_config_keeps_image_references_with_video_continuity(tmp_path: Path) -> None:
    video_path = tmp_path / "continuity.mp4"
    video_path.write_bytes(b"video-bytes")
    image_path = tmp_path / "anchor.png"
    image_path.write_bytes(b"image-bytes")
    item = ReelSpec(id="reel-003", prompt="Scene continues.")

    continuity_reference = ResolvedReference(
        name="reel-002-continuity",
        path=video_path,
        source="local",
        mime_type="video/mp4",
    )
    image_reference = ResolvedReference(
        name="anchor",
        path=image_path,
        source="generated",
        mime_type="image/png",
    )

    provider = object.__new__(VeoProvider)
    config = provider._build_generation_config(item=item, references=[continuity_reference, image_reference])

    assert config.reference_images == [
        types.VideoGenerationReferenceImage(
            image=types.Image.from_file(location=str(image_path), mime_type="image/png"),
            reference_type=types.VideoGenerationReferenceType.ASSET,
        )
    ]


def test_build_generation_config_limits_reference_images_to_three(tmp_path: Path) -> None:
    references = []
    for index in range(4):
        image_path = tmp_path / f"reference-{index}.png"
        image_path.write_bytes(b"image-bytes")
        references.append(
            ResolvedReference(name=f"reference-{index}", path=image_path, source="local", mime_type="image/png")
        )
    item = ReelSpec(id="reel-001", prompt="Scene prompt")

    provider = object.__new__(VeoProvider)
    config = provider._build_generation_config(item=item, references=references)

    assert len(config.reference_images or []) == 3


def test_save_generated_video_uses_sdk_save_method(tmp_path: Path) -> None:
    destination = tmp_path / "video.mp4"
    video = types.Video(videoBytes=b"video-bytes", mimeType="video/mp4")

    provider = object.__new__(VeoProvider)
    saved_path = provider._save_generated_video(video, destination)

    assert saved_path == destination
    assert destination.read_bytes() == b"video-bytes"


def test_resolve_model_uses_reference_image_compatible_model(tmp_path: Path) -> None:
    provider = object.__new__(VeoProvider)
    provider.config = type(
        "Config",
        (),
        {"veo_model": "veo-3.0-generate-001", "veo_reference_image_model": "veo-3.1-generate-001"},
    )()
    image_path = tmp_path / "reference.png"
    image_path.write_bytes(b"image-bytes")

    config = types.GenerateVideosConfig(
        reference_images=[
            types.VideoGenerationReferenceImage(
                image=types.Image.from_file(location=str(image_path), mime_type="image/png"),
                reference_type=types.VideoGenerationReferenceType.ASSET,
            )
        ]
    )

    assert provider._resolve_model_for_request(
        base_model="veo-3.0-generate-001", generation_config=config
    ) == "veo-3.1-generate-001"


def test_resolve_model_keeps_configured_model_without_reference_images() -> None:
    provider = object.__new__(VeoProvider)
    provider.config = type("Config", (), {"veo_model": "veo-3.0-generate-001"})()

    config = types.GenerateVideosConfig()

    assert provider._resolve_model_for_request(
        base_model="veo-3.0-generate-001", generation_config=config
    ) == "veo-3.0-generate-001"


def test_base_model_prefers_per_scene_override() -> None:
    provider = object.__new__(VeoProvider)
    provider.config = type("Config", (), {"veo_model": "veo-3.0-generate-001"})()

    default_item = ReelSpec(id="reel-001", prompt="Scene prompt")
    override_item = ReelSpec(id="reel-002", prompt="Scene prompt", veo_model="veo-3.1-generate-001")

    assert provider._base_model(default_item) == "veo-3.0-generate-001"
    assert provider._base_model(override_item) == "veo-3.1-generate-001"


def test_generate_retries_empty_response_and_updates_seed(tmp_path: Path) -> None:
    provider = object.__new__(VeoProvider)
    provider.config = type(
        "Config",
        (),
        {
            "veo_model": "veo-3.0-generate-001",
            "poll_interval_seconds": 0,
            "veo_empty_result_retries": 1,
            "veo_retry_backoff_seconds": 0,
        },
    )()

    empty_response = type("Response", (), {"generated_videos": []})()
    successful_response = type(
        "Response",
        (),
        {
            "generated_videos": [
                type("GeneratedVideo", (), {"video": types.Video(videoBytes=b"video-bytes", mimeType="video/mp4")})()
            ]
        },
    )()

    provider.client = _FakeClient(
        [
            _FakeOperation(result=empty_response, name="operations/first"),
            _FakeOperation(result=successful_response, name="operations/second"),
        ]
    )

    item = ReelSpec(id="reel-001", prompt="Scene prompt", seed=0)

    videos, metadata = provider.generate(item=item, references=[], output_dir=tmp_path)

    assert len(videos) == 1
    assert videos[0].exists()
    assert metadata["attempt_count"] == 2
    assert metadata["operation_name"] == "operations/second"
    assert provider.client.models.calls[0]["config"].seed == 0
    assert provider.client.models.calls[1]["config"].seed == 1


def test_generate_raises_after_exhausting_empty_response_retries(tmp_path: Path) -> None:
    provider = object.__new__(VeoProvider)
    provider.config = type(
        "Config",
        (),
        {
            "veo_model": "veo-3.0-generate-001",
            "poll_interval_seconds": 0,
            "veo_empty_result_retries": 1,
            "veo_retry_backoff_seconds": 0,
        },
    )()

    empty_response = type("Response", (), {"generated_videos": []})()
    provider.client = _FakeClient(
        [
            _FakeOperation(result=empty_response, name="operations/first"),
            _FakeOperation(result=empty_response, name="operations/second"),
        ]
    )

    item = ReelSpec(id="reel-001", prompt="Scene prompt", seed=0)

    try:
        provider.generate(item=item, references=[], output_dir=tmp_path)
    except RuntimeError as error:
        message = str(error)
        assert "reel-001" in message
        assert "after 2 attempts" in message
        assert "operations/second" in message
    else:
        raise AssertionError("Expected generation to fail after empty responses across all retries")


def test_extension_duration_override_clamps_for_known_lite_model(tmp_path: Path) -> None:
    provider = object.__new__(VeoProvider)
    provider.config = type("Config", (), {"veo_model": "veo-3.1-lite-generate-001"})()
    video_path = tmp_path / "continuity.mp4"
    video_path.write_bytes(b"video-bytes")
    reference = ResolvedReference(name="continuity", path=video_path, source="local", mime_type="video/mp4")
    item = ReelSpec(id="reel-002", prompt="Next scene", duration_seconds=8)

    assert provider._extension_duration_override(item=item, references=[reference]) == 7


def test_extension_duration_override_skips_without_source_video(tmp_path: Path) -> None:
    provider = object.__new__(VeoProvider)
    provider.config = type("Config", (), {"veo_model": "veo-3.1-lite-generate-001"})()
    image_path = tmp_path / "anchor.png"
    image_path.write_bytes(b"image-bytes")
    reference = ResolvedReference(name="anchor", path=image_path, source="local", mime_type="image/png")
    item = ReelSpec(id="reel-002", prompt="Fresh scene", duration_seconds=8)

    assert provider._extension_duration_override(item=item, references=[reference]) is None


def test_parse_supported_duration_extracts_value_from_error() -> None:
    provider = object.__new__(VeoProvider)
    diagnostic = (
        "operation_error={'code': 3, 'message': 'Unsupported output video duration 8 seconds, "
        "supported durations are [7] for feature video_extension.'}"
    )

    assert provider._parse_supported_duration(diagnostic) == 7
    assert provider._parse_supported_duration("no duration info here") is None


def test_generate_clamps_duration_for_lite_model_extension(tmp_path: Path) -> None:
    provider = object.__new__(VeoProvider)
    provider.config = type(
        "Config",
        (),
        {
            "veo_model": "veo-3.1-lite-generate-001",
            "poll_interval_seconds": 0,
            "veo_empty_result_retries": 0,
            "veo_retry_backoff_seconds": 0,
        },
    )()

    successful_response = type(
        "Response",
        (),
        {
            "generated_videos": [
                type("GeneratedVideo", (), {"video": types.Video(videoBytes=b"video-bytes", mimeType="video/mp4")})()
            ]
        },
    )()
    provider.client = _FakeClient([_FakeOperation(result=successful_response, name="operations/first")])

    video_path = tmp_path / "continuity.mp4"
    video_path.write_bytes(b"video-bytes")
    reference = ResolvedReference(name="continuity", path=video_path, source="local", mime_type="video/mp4")
    item = ReelSpec(id="reel-002", prompt="Next scene", duration_seconds=8)

    videos, _ = provider.generate(item=item, references=[reference], output_dir=tmp_path)

    assert len(videos) == 1
    assert provider.client.models.calls[0]["config"].duration_seconds == 7
