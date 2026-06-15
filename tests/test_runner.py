from __future__ import annotations

from pathlib import Path

from agentic_video_generator.models import ReelSpec, ResolvedReference
from agentic_video_generator.runner import BatchRunner


def test_merge_references_returns_scene_references_without_continuity(tmp_path: Path) -> None:
    scene_ref = ResolvedReference(
        name="hospital-door",
        path=tmp_path / "references" / "door.png",
        source="local",
        mime_type="image/png",
    )
    runner = object.__new__(BatchRunner)

    merged = runner._merge_references(scene_references=[scene_ref])

    assert merged == [scene_ref]


def test_merge_references_prepends_continuity_reference_in_scene_mode(tmp_path: Path) -> None:
    runner = object.__new__(BatchRunner)
    previous_video = ResolvedReference(
        name="reel-001-continuity",
        path=tmp_path / "items" / "reel-001" / "video_01.mp4",
        source="local",
        mime_type="video/mp4",
    )
    scene_ref = ResolvedReference(
        name="hospital-door",
        path=tmp_path / "references" / "door.png",
        source="local",
        mime_type="image/png",
    )

    merged = runner._merge_references(
        scene_references=[scene_ref],
        continuity_reference=previous_video,
        continuity_mode="scene",
    )

    assert merged == [previous_video, scene_ref]


def test_merge_references_ignores_continuity_reference_in_reset_mode(tmp_path: Path) -> None:
    runner = object.__new__(BatchRunner)
    previous_video = ResolvedReference(
        name="reel-001-continuity",
        path=tmp_path / "items" / "reel-001" / "video_01.mp4",
        source="local",
        mime_type="video/mp4",
    )
    scene_ref = ResolvedReference(
        name="hospital-door",
        path=tmp_path / "references" / "door.png",
        source="local",
        mime_type="image/png",
    )

    merged = runner._merge_references(
        scene_references=[scene_ref],
        continuity_reference=previous_video,
        continuity_mode="reset",
    )

    assert merged == [scene_ref]


def test_build_scene_prompt_composes_structured_sections() -> None:
    runner = object.__new__(BatchRunner)
    item = ReelSpec(
        id="reel-001",
        prompt="",
        visual_subject="Emergency room panic.",
        narration="Nagsimula ang lahat sa isang simpleng emergency.",
        narration_style="Serious Filipino female voice-over.",
        audio_direction="Hospital alarms and running footsteps.",
        shot_direction="Slow push-in toward the doorway.",
    )

    prompt = runner._build_scene_prompt(item=item)

    assert "Visual:" in prompt
    assert "Emergency room panic." in prompt
    assert "Audio direction:" in prompt
    assert "Shot direction:" in prompt
    assert "Narration:" not in prompt
    assert "Narration style:" not in prompt
    assert "Do not generate spoken narration" in prompt


def test_build_scene_prompt_falls_back_to_prompt_when_no_visual_subject() -> None:
    runner = object.__new__(BatchRunner)
    item = ReelSpec(id="reel-001", prompt="Raw cinematic prompt.")

    prompt = runner._build_scene_prompt(item=item)

    assert "Raw cinematic prompt." in prompt
    assert "Do not generate spoken narration" in prompt


def test_build_scene_prompt_uses_spoken_narration_when_source_is_video() -> None:
    runner = object.__new__(BatchRunner)
    item = ReelSpec(
        id="reel-001",
        visual_subject="Emergency room panic.",
        narration="Nagsimula ang lahat sa isang simpleng emergency.",
        narration_style="Serious Filipino female voice-over, tense.",
        metadata={"narration_source": "video"},
    )

    prompt = runner._build_scene_prompt(item=item)

    assert "Speak the following narration" in prompt
    assert "Nagsimula ang lahat sa isang simpleng emergency." in prompt
    assert "Narration style:" in prompt
    assert "Serious Filipino female voice-over, tense." in prompt
    assert "Do not generate spoken narration" not in prompt


def test_reference_root_uses_current_working_directory(monkeypatch, tmp_path: Path) -> None:
    runner = object.__new__(BatchRunner)
    monkeypatch.chdir(tmp_path)

    assert runner._reference_root() == tmp_path.resolve()


class _FakeNarrationProvider:
    def __init__(self, path: Path) -> None:
        self.path = path
        self.calls: list[tuple[str, str]] = []

    def generate(self, item: ReelSpec, output_dir: Path, language: str) -> Path:
        self.calls.append((item.id, language))
        return self.path


class _FakeMediaMixer:
    def __init__(self) -> None:
        self.calls: list[tuple[Path, Path, Path]] = []

    def mix(self, video_path: Path, narration_path: Path, destination: Path) -> Path:
        self.calls.append((video_path, narration_path, destination))
        return destination


def test_maybe_add_narration_generates_audio_and_muxes_video(tmp_path: Path) -> None:
    runner = object.__new__(BatchRunner)
    runner.narration_provider = _FakeNarrationProvider(tmp_path / "narration.wav")
    runner.media_mixer = _FakeMediaMixer()
    item = ReelSpec(id="reel-001", prompt="Prompt", narration="Tahimik ang gabi.")
    rendered_video = tmp_path / "video_01.mp4"
    rendered_video.write_bytes(b"video")

    final_videos, narration_audio = runner._maybe_add_narration(
        item=item,
        item_dir=tmp_path,
        saved_videos=[rendered_video],
        language="fil-PH",
    )

    assert narration_audio == tmp_path / "narration.wav"
    assert final_videos == [tmp_path / "video_01_narrated.mp4"]
    assert runner.narration_provider.calls == [("reel-001", "fil-PH")]
    assert runner.media_mixer.calls == [
        (rendered_video, tmp_path / "narration.wav", tmp_path / "video_01_narrated.mp4")
    ]


def test_maybe_add_narration_skips_when_provider_is_unconfigured(tmp_path: Path) -> None:
    runner = object.__new__(BatchRunner)
    runner.narration_provider = None
    runner.media_mixer = _FakeMediaMixer()
    item = ReelSpec(id="reel-001", prompt="Prompt", narration="Tahimik ang gabi.")
    rendered_video = tmp_path / "video_01.mp4"
    rendered_video.write_bytes(b"video")

    final_videos, narration_audio = runner._maybe_add_narration(
        item=item,
        item_dir=tmp_path,
        saved_videos=[rendered_video],
        language="fil-PH",
    )

    assert narration_audio is None
    assert final_videos == [rendered_video]
    assert runner.media_mixer.calls == []


def test_maybe_add_narration_skips_tts_when_source_is_video(tmp_path: Path) -> None:
    runner = object.__new__(BatchRunner)
    runner.narration_provider = _FakeNarrationProvider(tmp_path / "narration.wav")
    runner.media_mixer = _FakeMediaMixer()
    item = ReelSpec(
        id="reel-001",
        prompt="Prompt",
        narration="Tahimik ang gabi.",
        metadata={"narration_source": "video"},
    )
    rendered_video = tmp_path / "video_01.mp4"
    rendered_video.write_bytes(b"video")

    final_videos, narration_audio = runner._maybe_add_narration(
        item=item,
        item_dir=tmp_path,
        saved_videos=[rendered_video],
        language="fil-PH",
    )

    assert narration_audio is None
    assert final_videos == [rendered_video]
    assert runner.narration_provider.calls == []
    assert runner.media_mixer.calls == []
