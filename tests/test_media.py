from __future__ import annotations

from pathlib import Path

from agentic_video_generator.media import MediaMixer


def test_media_mixer_invokes_ffmpeg_for_narration_overlay(monkeypatch, tmp_path: Path) -> None:
    video_path = tmp_path / "video_01.mp4"
    narration_path = tmp_path / "narration.flac"
    destination = tmp_path / "video_01_narrated.mp4"
    video_path.write_bytes(b"video")
    narration_path.write_bytes(b"audio")
    calls: list[list[str]] = []

    def fake_run(cmd: list[str], check: bool) -> None:
        calls.append(cmd)

    monkeypatch.setattr("agentic_video_generator.media.subprocess.run", fake_run)

    mixer = MediaMixer(ffmpeg_binary="ffmpeg", original_audio_volume=0.35)
    output_path = mixer.mix(video_path=video_path, narration_path=narration_path, destination=destination)

    assert output_path == destination
    assert calls
    assert calls[0][0] == "ffmpeg"
    assert "-filter_complex" in calls[0]
    assert str(video_path) in calls[0]
    assert str(narration_path) in calls[0]
    assert str(destination) == calls[0][-1]
