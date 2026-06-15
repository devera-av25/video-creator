from __future__ import annotations

from pathlib import Path

from agentic_video_generator.models import ReferenceSpec
from agentic_video_generator.reference_resolver import ReferenceResolver, ReferenceResolutionError


def test_reference_resolver_falls_back_to_remote_and_caches(tmp_path: Path) -> None:
    remote_dir = tmp_path / "remote"
    remote_dir.mkdir()
    image_path = remote_dir / "poster.png"
    image_path.write_bytes(b"fake-image-bytes")

    resolver = ReferenceResolver(cache_dir=tmp_path / "cache", http_timeout_seconds=5)
    resolved = resolver.resolve(
        item_id="scene-001",
        references=[
            ReferenceSpec(
                name="hero",
                local_path="missing/hero.png",
                remote_url=image_path.resolve().as_uri(),
            )
        ],
        input_root=tmp_path,
    )

    assert len(resolved) == 1
    assert resolved[0].source == "remote_cache"
    assert resolved[0].path.exists()
    assert resolved[0].path.read_bytes() == b"fake-image-bytes"


def test_reference_resolver_prefers_existing_local_file(tmp_path: Path) -> None:
    local_image = tmp_path / "assets" / "hero.png"
    local_image.parent.mkdir()
    local_image.write_bytes(b"local-image-bytes")

    resolver = ReferenceResolver(cache_dir=tmp_path / "cache", http_timeout_seconds=5)
    resolved = resolver.resolve(
        item_id="scene-001",
        references=[ReferenceSpec(name="hero", local_path="assets/hero.png")],
        input_root=tmp_path,
    )

    assert len(resolved) == 1
    assert resolved[0].source == "local"
    assert resolved[0].path == local_image


def test_reference_resolver_raises_for_missing_reference_in_strict_mode(tmp_path: Path) -> None:
    resolver = ReferenceResolver(cache_dir=tmp_path / "cache", http_timeout_seconds=1)

    try:
        resolver.resolve(
            item_id="scene-001",
            references=[ReferenceSpec(name="hero", local_path="missing/hero.png")],
            input_root=tmp_path,
        )
    except ReferenceResolutionError as error:
        assert "could not be resolved" in str(error)
    else:
        raise AssertionError("Expected strict resolution to fail")


def test_reference_resolver_skips_missing_reference_in_non_strict_mode(tmp_path: Path) -> None:
    resolver = ReferenceResolver(cache_dir=tmp_path / "cache", http_timeout_seconds=1)

    resolved = resolver.resolve_optional(
        item_id="scene-001",
        references=[ReferenceSpec(name="hero", local_path="missing/hero.png")],
        input_root=tmp_path,
    )

    assert resolved == []
