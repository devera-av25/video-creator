from __future__ import annotations

import json
from pathlib import Path

from agentic_video_generator import cli


def test_validate_command_does_not_require_cloud_env(monkeypatch, tmp_path: Path, capsys) -> None:
    input_path = tmp_path / "input.json"
    input_path.write_text(json.dumps({"video_reels": [{"id": "reel-001", "prompt": "Prompt"}]}), encoding="utf-8")

    monkeypatch.delenv("GOOGLE_CLOUD_PROJECT", raising=False)
    monkeypatch.setattr("sys.argv", ["video-agent", "validate", "--input", str(input_path)])

    exit_code = cli.main()

    captured = capsys.readouterr()
    assert exit_code == 0
    assert "reel-001" in captured.out


def test_validate_command_accepts_reel_fields_input(monkeypatch, tmp_path: Path, capsys) -> None:
    input_path = tmp_path / "input.json"
    input_path.write_text(
        json.dumps(
            {
                "defaults": {
                    "metadata": {"voice_over_language": "fil-PH"}
                },
                "video_reels": [
                    {
                        "id": "reel-001",
                        "visual_subject": "Emergency room panic.",
                        "reel_text": "3 facts about hospitals",
                        "topic": "Healthcare",
                        "hook_text": "You won't believe #2",
                        "cta": "Follow for more",
                    }
                ],
            }
        ),
        encoding="utf-8",
    )

    monkeypatch.delenv("GOOGLE_CLOUD_PROJECT", raising=False)
    monkeypatch.setattr("sys.argv", ["video-agent", "validate", "--input", str(input_path)])

    exit_code = cli.main()

    captured = capsys.readouterr()
    assert exit_code == 0
    assert "reel-001" in captured.out
