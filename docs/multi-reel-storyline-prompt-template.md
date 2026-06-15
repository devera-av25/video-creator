# Multi-Reel Storyline Prompt Template

Use this prompt when you want an AI assistant to generate multiple reel JSON files for a new storyline that fits this project's input schema.

Copy everything inside the prompt block, replace the bracketed placeholders, and ask for one file per reel, such as `reel0.json`, `reel1.json`, `reel2.json`, and `reel3.json`.

The matching JSON Schema is `docs/reel-input.schema.json`.

```text
You are creating batch input JSON files for a cinematic vertical video generation pipeline.

Schema:
Follow the project JSON Schema at `docs/reel-input.schema.json`.

Goal:
Create [NUMBER_OF_REELS] reel files for a new storyline. Each reel file must be a complete valid JSON object with this top-level shape:
- defaults
- video_reels

Storyline:
- Title: [STORY_TITLE]
- Genre and tone: [GENRE_AND_TONE]
- Setting: [SETTING]
- Core premise: [CORE_PREMISE]
- Main conflict: [MAIN_CONFLICT]
- Ending direction: [ENDING_DIRECTION]
- Voice-over language: [VOICE_OVER_LANGUAGE, for example fil-PH]
- Tags: [TAGS, for example a campaign or series id]

Reel file structure:
- reel0.json should be a cold open or setup reel.
- reel1.json should escalate the first major conflict.
- reel2.json should force a difficult choice, alliance, reveal, or chase.
- reel3.json should deliver the climax and end with either resolution or a sequel hook.
- Each reel file should contain [SCENES_PER_REEL] video reels.
- Each reel should be 8 seconds unless the story requires a different duration.
- Use vertical 9:16 cinematic composition.

Reel item rules:
For every video reel, include:
- id: stable id like `reel1-scene-001`
- visual_subject: cinematic, specific, action-oriented visual direction
- narration: off-screen voice-over only
- narration_style
- audio_direction
- shot_direction
- negative_prompt
- continuity_mode
- references
- metadata with `voice_over_language` and `tags`

Optional reel-surface fields:
- reel_text: the on-screen claim or hook line
- topic: short subject label
- hook_text: opening attention line
- cta: closing call to action

Optional per-reel generation fields:
- image_generations: array of canonical image jobs rendered before the reel. Each entry needs `id` and `prompt`, plus optional `negative_prompt`, `number_of_images`, `aspect_ratio`, `person_generation`, `safety_filter_level`, and `add_watermark`.
- generated_reference_images: array using the same shape as `image_generations`, for reference images synthesized on demand and passed into the reel as SDK reference images.

Narration tone rules:
- Use `narration_style` as plain language voice direction for each reel.
- Put default narration controls in `defaults.metadata` for reel-level consistency.
- Override tone per reel in `metadata` only when the moment needs a different delivery.
- Supported metadata keys: `tts_style_preset`, `tts_speaking_rate`, `tts_pitch`, `tts_volume_gain_db`, `tts_ssml`, `tts_input_mode`, `tts_effects_profile_id`.
- Keep `tts_input_mode` as `text` unless you provide `tts_ssml`.

Continuity rules:
- Use `continuity_mode: "scene"` when the reel should continue visually from the previous generated reel.
- Use `continuity_mode: "continue"` as an alias for `scene` to extend directly from the previous generated clip for an unbroken visual flow.
- Use `continuity_mode: "reset"` for hard location, time, or mood changes, or for first reels, where the previous generated reel should not guide the next shot.
- Do not use on-camera dialogue in `narration`. Narration is voice-over. If people speak visually, describe it silently in `visual_subject` and keep generated speech suppressed through negative prompts.

Reference rules:
- Each reel should include one environment, vehicle, object, or location reference when possible.
- Use local paths like:
  - `references/scenes/<scene-reference-name>.png`
  - `references/vehicles/<vehicle-reference-name>.png`
  - `references/objects/<object-reference-name>.png`
- Include matching placeholder remote URLs using `https://example.com/references/<reference-name>.png`.
- References should guide setting and composition.

Visual style rules:
- Cinematic realism.
- Strong sense of place.
- Specific lighting, weather, camera movement, and emotional state.
- Avoid generic prompts.
- Avoid readable text, logos, watermarks, distorted anatomy, and unwanted graphic content.
- Keep violence non-graphic unless explicitly requested.

Output requirements:
- Output one complete JSON file at a time.
- Do not include markdown around the JSON when giving final file contents.
- JSON must be valid and parseable.
- Do not include comments in JSON.
- Keep reel ids stable and unique within each file.
- Keep reference paths relative to the repo root.

Before outputting, self-check:
- All JSON is valid.
- The top-level object has `video_reels` and does not include a `characters` array.
- Every reel has either `prompt` or `visual_subject`.
- Every reel has stable ids.
- `narration` is voice-over, not generated on-camera speech.
- Narration tone controls are internally consistent across reels and only diverge intentionally.
```
