# Execution Plan: User Story Schema → Video Reel Schema

This plan covers transforming the JSON-based content schema from a
"user story / video scenes" format (characters + narrative `videos[]`)
into the reel-native "video reels" format (`video_reels[]` validating
against `docs/reel-input.schema.json`).

Scope note: this plan is based on the project schema, the reel template
(`video_reel_template.json`), and the migration script
(`migrate_to_video_reel.py`).

---

## 1. Inputs and Outputs

- **Input**: existing JSON files following the old schema (`defaults`,
  `characters[]`, `videos[]`, each video with `character_ids`,
  `visual_prompt`, `narration`, etc.)
- **Output**: reel-native JSON files (`defaults`, `video_reels[]`),
  validating against `docs/reel-input.schema.json`. Each reel uses
  `visual_subject` and carries reel-specific fields (`reel_text`,
  `topic`, `hook_text`, `cta`) as first-class keys.
- **Provided artifacts**:
  - `video_reel_template.json` — reference for the target shape, with
    two filled-in examples.
  - `migrate_to_video_reel.py` — standalone script that converts an old
    JSON file into the new shape (stub fields included).

---

## 2. Step-by-Step Execution

### Step 1 — Inventory existing schema files
- Identify every JSON file that currently follows the old schema (a
  top-level `characters` array and a `videos` array).

### Step 2 — Run the migration script per file
- For each old schema file, run:
  ```
  python migrate_to_video_reel.py <old_file>.json <new_file>.json
  ```
- This produces a new file with:
  - `defaults` updated (`person_generation: allow_adult`,
    `tts_style_preset: energetic`, `tts_speaking_rate: 1.05`,
    `tts_pitch: 0.0`, `tts_volume_gain_db: 0.0`)
  - `video_reels[]` array, one entry per old `videos[]` entry
  - `characters[]` and `character_ids` removed entirely
  - `visual_prompt` renamed to `visual_subject`
  - `negative_prompt` cleaned of character/violence-specific terms,
    generic quality terms preserved/added
  - `metadata.campaign` converted into a `tags` list entry
  - first-class `reel_text`, `topic`, `hook_text`, `cta` stubs added
  - `id`, `narration`, `narration_style`, `audio_direction`,
    `shot_direction` carried over unchanged

### Step 3 — Fill in placeholder fields manually
The script cannot infer reel content from a narrative scene, so each
migrated reel entry contains these placeholders that **must be edited
by hand**:

| Field | Placeholder value | What to replace it with |
|---|---|---|
| `reel_text` | `"TODO: write the actual reel hook/claim here"` | The actual hook or claim in plain language |
| `topic` | `"TODO"` | A topic label (e.g. `animals`, `history`, `science`) |

Also review and adjust as needed:
- `hook_text` (defaults to `"Did you know?"`)
- `cta` (defaults to `"Follow for more reels!"`)
- `narration` — will still contain story-style narration text from the
  old scene; rewrite to fit the reel
- `visual_subject` — will still contain the old story-scene direction;
  rewrite to describe the subject of the reel (object, animal, place,
  phenomenon)

### Step 4 — Validate the migrated JSON
- Confirm the output validates against `docs/reel-input.schema.json`:
  ```
  python -m agentic_video_generator validate --input <new_file>.json
  ```
  - Top-level keys: `defaults`, `video_reels`
  - No `characters` key present
  - Each item in `video_reels[]` has no `character_ids` key
  - Each reel has either `prompt` or `visual_subject`
  - Each reel may carry first-class `reel_text`, `topic`, `hook_text`,
    `cta`, plus `narration`, `narration_style`, `audio_direction`,
    `shot_direction`, `negative_prompt`, `metadata`
  - Each `metadata` may contain `voice_over_language` and `tags`

### Step 5 — Update any code that reads/writes this schema
The structural changes that affect any code touching these files:

- Anything that reads `data["characters"]` or iterates over
  `data["videos"][i]["character_ids"]` will break, since both are
  removed.
- The top-level array is now `data["video_reels"]`, not
  `data["videos"]`. Update accessors accordingly.
- Reel-specific fields are now first-class on each reel
  (`reel_text`, `topic`, `hook_text`, `cta`). Read these directly,
  not from `metadata`.
- Anything that reads `video["metadata"]["campaign"]` should instead
  read `reel["metadata"]["tags"]` (now a list rather than a single
  string).
- Any reference-image loading logic tied to
  `characters[].reference.local_path` /
  `characters[].reference.remote_url` is no longer needed, since
  `characters[]` is removed.

### Step 6 — Generate test output for one reel
- Pick one migrated reel entry, complete all placeholder fields
  (Step 3), and run it through the generation pipeline to confirm the
  new fields integrate correctly.

### Step 7 — Bulk migration and content authoring
- Once Step 6 confirms the pipeline works with the new schema, repeat
  Steps 2–3 for all remaining old schema files.
- Author new reel entries directly in the new schema going forward,
  following `video_reel_template.json` as the reference.

---

## 3. Field Mapping Reference

| Old field (videos[]) | New field (video_reels[]) | Change |
|---|---|---|
| `id` | `id` | unchanged |
| `visual_prompt` | `visual_subject` | renamed |
| `narration` | `narration` | unchanged (content needs rewriting) |
| `narration_style` | `narration_style` | unchanged |
| `audio_direction` | `audio_direction` | unchanged |
| `shot_direction` | `shot_direction` | unchanged |
| `negative_prompt` | `negative_prompt` | cleaned (character/violence terms removed) |
| `character_ids` | — | removed |
| `continuity_mode: "character"` | `continuity_mode: "reset"` | normalized |
| `metadata.voice_over_language` | `metadata.voice_over_language` | unchanged |
| `metadata.campaign` | `metadata.tags[]` | converted to list |
| — | `reel_text` | new, manual |
| — | `topic` | new, manual |
| — | `hook_text` | new, default provided |
| — | `cta` | new, default provided |
| `characters[]` (top level) | — | removed entirely |

---

## 4. Open Decisions for You

1. Whether `metadata.tags` should support multiple tags per reel going
   forward (the script currently produces at most one tag, derived from
   the old `campaign` value).
2. Whether `person_generation: allow_adult` is the right default for
   your content, or whether some reel topics need `allow_all`.
