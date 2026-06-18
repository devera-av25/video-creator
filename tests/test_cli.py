from __future__ import annotations

import json
from pathlib import Path

from agentic_video_generator import cli


def test_queue_generate_parser_defaults_output_root_to_inputs() -> None:
    parser = cli._build_parser()

    args = parser.parse_args(["queue-generate"])

    assert args.output_root == Path("inputs")


def test_validate_command_does_not_require_cloud_env(monkeypatch, tmp_path: Path, capsys) -> None:
    input_path = tmp_path / "input.json"
    input_path.write_text(json.dumps({"video_reels": [{"id": "reel-001", "prompt": "Prompt"}]}), encoding="utf-8")

    monkeypatch.delenv("GOOGLE_CLOUD_PROJECT", raising=False)
    monkeypatch.setattr("sys.argv", ["video-agent", "validate", "--input", str(input_path)])

    exit_code = cli.main()

    captured = capsys.readouterr()
    assert exit_code == 0
    assert "reel-001" in captured.out


def test_queue_generate_command_reports_output_path(monkeypatch, tmp_path: Path, capsys) -> None:
    class _FakeQueueGenerator:
        def __init__(self, config) -> None:
            self.config = config

        def generate_next(self, workbook_path: Path, template_path: Path, output_root: Path) -> Path:
            assert workbook_path == tmp_path / "topics.xlsx"
            assert template_path == tmp_path / "template.md"
            assert output_root == tmp_path / "inputs"
            return output_root / "weird_pets" / "23-tiny-exotic-pets" / "reel_0.json"

    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key")
    monkeypatch.setenv("OPENROUTER_MODEL", "openrouter/model")
    monkeypatch.setattr(cli, "QueueReelGenerator", _FakeQueueGenerator)
    monkeypatch.setattr(
        "sys.argv",
        [
            "video-agent",
            "queue-generate",
            "--workbook",
            str(tmp_path / "topics.xlsx"),
            "--template",
            str(tmp_path / "template.md"),
            "--output-root",
            str(tmp_path / "inputs"),
        ],
    )

    exit_code = cli.main()

    captured = capsys.readouterr()
    assert exit_code == 0
    assert "reel_0.json" in captured.out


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
