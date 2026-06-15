from __future__ import annotations

import subprocess
from pathlib import Path


class MediaMixer:
    def __init__(self, ffmpeg_binary: str, original_audio_volume: float) -> None:
        self.ffmpeg_binary = ffmpeg_binary
        self.original_audio_volume = original_audio_volume

    def mix(self, video_path: Path, narration_path: Path, destination: Path) -> Path:
        destination.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(
            [
                self.ffmpeg_binary,
                "-y",
                "-i",
                str(video_path),
                "-i",
                str(narration_path),
                "-filter_complex",
                f"[0:a]volume={self.original_audio_volume}[bg];[bg][1:a]amix=inputs=2:duration=first:dropout_transition=0[aout]",
                "-map",
                "0:v",
                "-map",
                "[aout]",
                "-c:v",
                "copy",
                "-c:a",
                "aac",
                str(destination),
            ],
            check=True,
        )
        return destination
