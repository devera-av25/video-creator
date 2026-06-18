from __future__ import annotations

import argparse
import json
import logging
import sys
from pathlib import Path

from agentic_video_generator.config import AppConfig
from agentic_video_generator.input_loader import InputValidationError, load_input_file
from agentic_video_generator.queue_reel_generator import QueueReelGenerator
from agentic_video_generator.runner import BatchRunner
from agentic_video_generator.utils import to_jsonable


def main() -> int:
    parser = _build_parser()
    args = parser.parse_args()

    logging.basicConfig(
        level=getattr(logging, args.log_level.upper(), logging.INFO),
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )

    try:
        if args.command == "validate":
            spec = load_input_file(args.input)
            print(json.dumps(to_jsonable(spec.to_dict()), indent=2))
            return 0
        if args.command == "run":
            config = AppConfig.from_env()
            output_dir = args.output_dir or config.default_output_dir / args.input.stem
            manifest_path = BatchRunner(config).run(input_file=args.input, output_dir=output_dir)
            print(f"Run manifest written to {manifest_path}")
            return 0
        if args.command == "queue-generate":
            config = AppConfig.from_env(require_google_cloud=False)
            output_path = QueueReelGenerator(config).generate_next(
                workbook_path=args.workbook,
                template_path=args.template,
                output_root=args.output_root,
            )
            print(f"Generated reel written to {output_path}")
            return 0
    except (InputValidationError, ValueError) as error:
        print(f"Configuration error: {error}", file=sys.stderr)
        return 2
    except Exception as error:  # pragma: no cover - integration path
        print(f"Run failed: {error}", file=sys.stderr)
        return 1

    parser.print_help()
    return 2


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Agentic batch generator for Vertex AI video workflows.")
    parser.add_argument("--log-level", default="INFO", help="Logging level. Default: INFO")
    subparsers = parser.add_subparsers(dest="command")

    validate_parser = subparsers.add_parser("validate", help="Validate an input.json file.")
    validate_parser.add_argument("--input", type=Path, required=True, help="Path to input JSON.")

    run_parser = subparsers.add_parser("run", help="Run or resume a batch video generation job.")
    run_parser.add_argument("--input", type=Path, required=True, help="Path to input JSON.")
    run_parser.add_argument("--output-dir", type=Path, help="Destination run directory.")

    queue_parser = subparsers.add_parser(
        "queue-generate",
        help="Generate the next reel JSON from the TO PROCESS workbook queue via OpenRouter.",
    )
    queue_parser.add_argument("--workbook", type=Path, default=Path("topics.xlsx"), help="Path to topics workbook.")
    queue_parser.add_argument(
        "--template",
        type=Path,
        default=Path("docs/scene_generation_prompt_template.md"),
        help="Path to the scene generation prompt template.",
    )
    queue_parser.add_argument(
        "--output-root",
        type=Path,
        default=Path("inputs"),
        help="Root directory for generated per-topic reel artifacts.",
    )

    return parser
