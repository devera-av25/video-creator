# Agentic Video Generator

Production-oriented batch pipeline for generating Vertex AI video reels from `input.json`, with resumable state, structured reel prompts, scene continuity, and reference-image fallback and caching.
It also supports an OpenRouter-backed queue workflow that converts workbook topics into production-ready `reel_0.json` artifacts.

## What It Does

- Reads a batch of video reels from `input.json`
- Supports structured reel prompts for visuals, narration, audio, and shot direction
- Carries the previous reel's clip forward as a continuity anchor in `scene` mode
- Resolves per-item reference images from local disk first, then remote URL fallback
- Caches downloaded fallback images under the run directory
- Runs Veo generation sequentially, stopping on the first failed item
- Persists run state so rerunning the same command resumes from the last failed item
- Writes per-item video artifacts and sidecar metadata files

## Project Layout

```text
.
├── .env
├── .env.example
├── input.example.json
├── Makefile
├── pyproject.toml
├── src/agentic_video_generator/
└── tests/
```

## Setup

```bash
make venv
make install
cp .env.example .env
```

The repo already includes a starter `.env` for local development. Update it to match your real project and credentials setup.

Required environment variables:

- `GOOGLE_CLOUD_PROJECT`
- `GOOGLE_CLOUD_LOCATION`
- `VEO_MODEL`
- `VEO_REFERENCE_IMAGE_MODEL` model used when a scene includes reference images, defaulting to `veo-3.1-generate-001`
- `IMAGEN_MODEL`
- `TTS_VOICE_NAME` for the shared narrator voice, for example `fil-ph-Neural2-A`
- `TTS_LANGUAGE_CODE` defaulting to `fil-PH`
- `NARRATION_ORIGINAL_AUDIO_VOLUME`
- `FFMPEG_BINARY`
- `POLL_INTERVAL_SECONDS`
- `HTTP_TIMEOUT_SECONDS`
- `DEFAULT_OUTPUT_DIR`
- `OPENROUTER_API_KEY` for queue-based reel JSON generation
- `OPENROUTER_MODEL` for the selected OpenRouter chat model

You also need valid Google Cloud auth, typically through `GOOGLE_APPLICATION_CREDENTIALS` or an authenticated local environment.
If you want deterministic narration mixed onto the generated clips, you also need a local `ffmpeg` binary available on `PATH` or configured through `FFMPEG_BINARY`.
Queue-only generation can run without Google Cloud credentials when you use the `queue-generate` command.

## Input Contract

Use `input.example.json` as the template. The JSON Schema lives at `docs/reel-input.schema.json`.
For generating a fresh multi-reel storyline, use `docs/multi-reel-storyline-prompt-template.md` as a copy-paste prompt template.

Top-level shape:

```json
{
  "defaults": {
    "aspect_ratio": "9:16",
    "duration_seconds": 8,
    "number_of_videos": 1,
    "person_generation": "allow_all",
    "generate_audio": true,
    "resolution": "1080p",
    "seed": 0,
    "continuity_mode": "scene"
  },
  "video_reels": [
    {
      "id": "reel-001",
      "topic": "Your reel topic",
      "reel_text": "The claim or hook shown on screen",
      "hook_text": "Did you know?",
      "cta": "Follow for more reels!",
      "visual_subject": "Your visual direction",
      "narration": "Your off-screen voice-over script",
      "narration_style": "Voice-over delivery direction",
      "audio_direction": "Sound design direction",
      "shot_direction": "Camera / editing direction",
      "negative_prompt": "Optional negative prompt",
      "continuity_mode": "scene",
      "references": [
        {
          "name": "hospital-hallway",
          "local_path": "references/scenes/hospital-hallway.png",
          "remote_url": "https://example.com/references/hospital-hallway.png"
        }
      ],
      "metadata": {
        "tags": ["example"],
        "voice_over_language": "fil-PH",
        "tts_style_preset": "mysterious",
        "tts_speaking_rate": 0.92,
        "tts_pitch": -1.5,
        "tts_volume_gain_db": -1.0
      }
    }
  ]
}
```

Rules:

- Every reel must have a stable string `id`
- Every reel must include either `prompt` or `visual_subject`
- Resume behavior is keyed by `id`, not by array position
- Each reference can include `local_path`, `remote_url`, or both
- If `local_path` is missing on disk, the runner falls back to `remote_url`
- Successful remote fallback downloads are cached locally for reruns
- Unresolved optional references are skipped with a warning instead of failing the run
- `continuity_mode` supports `scene` or `reset`
- `continue` is accepted as a backward-compatible alias for `scene`

## Scene Continuity

- `continuity_mode: "scene"` uses the previous completed reel's generated video as the next reel's primary Veo continuity anchor
- `continuity_mode: "reset"` ignores the previous reel, relying only on the current reel prompt and references

## Structured Reel Prompts

Instead of putting everything into one long `prompt`, you can split reel intent into explicit fields:

- `visual_subject`
- `narration`
- `narration_style`
- `audio_direction`
- `shot_direction`

The runner composes these into the final Veo prompt automatically.

Use `narration` for off-screen voice-over, not spoken on-camera dialogue. If you want to suppress on-camera speakers, keep that instruction in `negative_prompt`.
When `TTS_VOICE_NAME` is configured, the runner synthesizes narration from `narration` after Veo generation, writes `narration.wav` into the scene output directory, and muxes that narration onto each generated clip. Scene language resolution uses `metadata.voice_over_language` first, then `TTS_LANGUAGE_CODE`, and defaults to `fil-PH`.
The runner also maps `narration_style` keywords to a tone preset when explicit TTS controls are not provided.

Supported metadata controls for narration:

- `voice_over_language` for per-scene language override
- `tts_style_preset` with `calm`, `mysterious`, `urgent`, `dramatic`, or `intimate`
- `tts_speaking_rate`, `tts_pitch`, and `tts_volume_gain_db` for direct prosody control
- `tts_ssml` for full SSML control, optionally with `tts_input_mode: "ssml"`
- `tts_effects_profile_id` as a list of Google Cloud TTS effects profile ids

If `defaults.metadata` and scene `metadata` are both present, metadata is merged per scene and scene keys win.

## Reference Path Resolution

Relative reference paths are resolved from the repo root, meaning the current working directory when you run the command, not from the folder that contains `input.json`.

That means you can keep batch files under `inputs/` and still write paths like:

```json
"local_path": "references/scenes/hospital-hallway.png"
```

without needing `../references/...` prefixes.

## Commands

Validate input:

```bash
.venv/bin/python -m agentic_video_generator validate --input input.example.json
```

Run or resume a batch:

```bash
.venv/bin/python -m agentic_video_generator run \
  --input input.example.json \
  --output-dir outputs/example-run
```

Shortcuts:

```bash
make test
make validate-example
make run-example
```

## Workflow

There are two separate steps in the overall workflow:

1. Generate a reel JSON spec
2. Run the video generator against that JSON spec

### 1. Generate Reel JSON From OpenRouter Queue

Use this when you want the app to read `topics.xlsx`, claim the next topic from `TO PROCESS`, and create a production-ready `reel_0.json`.

Command:

```bash
.venv/bin/python -m agentic_video_generator queue-generate \
  --workbook topics.xlsx \
  --template docs/scene_generation_prompt_template.md \
  --output-root inputs
```

Queue workflow rules:

- Reads sheet `TO PROCESS`
- Selects the first row whose `Status` is not `Done` and not `on-going`
- Marks the row `on-going` before the OpenRouter request
- Writes `inputs/<series_slug>/<id>-<topic-slug>/reel_0.json`
- Marks the workbook row `Done` on success or `Failed` with the error in `Remark`

Example outputs:

- `inputs/weird_pets/23-tiny-exotic-pets/reel_0.json`
- `inputs/earth_weird/81-weird-weather/reel_0.json`

If you only want to generate prompt JSON for one topic manually, you can also skip `queue-generate` and create or edit a reel file directly using [input.example.json](/Users/arieldeveramb/personal-workspace/video-creator/input.example.json) or an existing file under `inputs/`.

### 2. Generate Videos From Reel JSON

Once you already have a reel JSON file, run the Vertex/Veo video generator:

```bash
.venv/bin/python -m agentic_video_generator run \
  --input inputs/weird_pets/23-tiny-exotic-pets/reel_0.json \
  --output-dir outputs/weird-pets-23
```

You can do the same for any generated reel file, for example:

```bash
.venv/bin/python -m agentic_video_generator run \
  --input inputs/earth_weird/81-weird-weather/reel_0.json \
  --output-dir outputs/earth-weird-81
```

### 3. Optional Validation Before Video Generation

If you want to confirm that a reel JSON file is valid before sending it to Veo:

```bash
.venv/bin/python -m agentic_video_generator validate \
  --input inputs/weird_pets/23-tiny-exotic-pets/reel_0.json
```

## Output Layout

Each run writes into its output directory, for example `outputs/example-run/`:

```text
outputs/example-run/
├── cache/
│   └── references/
├── items/
│   └── reel-001/
│       ├── metadata.json
│       ├── narration.wav
│       ├── video_01.mp4
│       └── video_01_narrated.mp4
└── run-manifest.json
```

`run-manifest.json` tracks:

- overall run status
- current item id
- per-item status
- completed outputs
- resume point after failures or interrupted runs

## Resume Semantics

- The runner processes items sequentially
- If one item fails, the whole batch stops immediately
- Rerunning the same command resumes from the last failed item
- Completed items are not regenerated
- If a completed item's prompt/config changes between runs, the runner aborts instead of silently drifting

## Reference Handling Note

The installed `google-genai` SDK exposes `GenerateVideosSource(prompt=..., image=..., video=...)` plus `GenerateVideosConfig(reference_images=...)`. This project keeps ordinary image references out of `source.image` by default, and passes up to three image references through `reference_images` instead. That lets reference images guide the generation without becoming the opening frame. Previous reel video continuity still uses `source.video`, because the SDK does not allow `reference_images` together with a source image or video. If your selected Veo model rejects `reference_images`, use a model/version that supports video reference images, such as the Veo 3.1 model family shown in Google's generated SDK sample.

## Narration Mixing

- Narration synthesis is optional and activates only when `TTS_VOICE_NAME` is configured
- One shared Google Cloud TTS narrator voice is used for the whole movie
- The runner writes a per-scene `narration.wav` file and muxes it onto each generated MP4 with `ffmpeg`
- Original Veo audio is attenuated by `NARRATION_ORIGINAL_AUDIO_VOLUME` before mixing so ambient sound remains under the voice-over
- If narration is present but the voice provider is not configured, the scene still renders and the runner logs a warning instead of failing
- Tone can be shaped with metadata prosody controls or SSML, with `narration_style` keyword presets as fallback

## Testing

```bash
.venv/bin/python -m pytest -q
```
