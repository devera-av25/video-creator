#!/usr/bin/env python3
"""
Migration script: converts an old "user story / video scenes" JSON
(characters + videos[] with character_ids) into the new reel-native
"video reels" JSON (video_reels[] validating against docs/reel-input.schema.json).

Usage:
    python migrate_to_video_reel.py old_schema.json new_schema.json

Notes:
- Character data is dropped (video reels don't need recurring characters).
- Each old "video" scene becomes a reel stub. reel_text/topic are left
  as placeholders for you to fill in, since the original schema has no concept
  of a standalone reel claim.
- character_ids -> removed
- visual_prompt -> visual_subject
- reel-specific fields (reel_text, topic, hook_text, cta) are first-class on
  each reel so the output stays valid against the reel input schema.
- campaign metadata -> tags list (best-effort)
- negative_prompt is stripped of character-consistency terms
"""

import json
import sys

# Terms that only make sense for character-consistency and should be
# removed from negative_prompt strings during migration.
CHARACTER_NEGATIVE_TERMS = [
    "different outfit",
    "different hairstyle",
    "missing scar",
    "different weapon",
    "clean clothing",
    "adult proportions",
    "different hoodie color",
    "zombies attacking",
    "zombies",
    "infected visible",
    "infected",
    "explicit zombie attack shown directly",
    "zombies clearly visible in title card",
    "graphic gore",
    "visible gore",
    "excessive gore",
    "dismemberment",
    "graphic violence",
    "graphic wounds",
    "panic",
    "readable text",
    "readable phone text",
]

GENERIC_NEGATIVE_DEFAULTS = [
    "blurry",
    "distorted anatomy",
    "text artifacts",
    "watermark",
    "low quality",
    "cartoon",
    "anime",
]


def clean_negative_prompt(raw: str) -> str:
    """Strip character/violence-specific negatives, keep generic quality terms."""
    if not raw:
        return ", ".join(GENERIC_NEGATIVE_DEFAULTS)

    parts = [p.strip() for p in raw.split(",")]
    kept = []
    for p in parts:
        lower = p.lower()
        if any(term in lower for term in CHARACTER_NEGATIVE_TERMS):
            continue
        if p:
            kept.append(p)

    # Ensure generic defaults are present
    for default in GENERIC_NEGATIVE_DEFAULTS:
        if not any(default.lower() == k.lower() for k in kept):
            kept.append(default)

    return ", ".join(kept)


def migrate_defaults(old_defaults: dict) -> dict:
    new_defaults = dict(old_defaults)  # shallow copy

    # person_generation: most reel videos don't need people front and center
    new_defaults["person_generation"] = "allow_adult"

    # Adjust TTS style for upbeat reel delivery
    meta = dict(new_defaults.get("metadata", {}))
    meta["tts_style_preset"] = "energetic"
    meta["tts_speaking_rate"] = 1.05
    meta["tts_pitch"] = 0.0
    meta["tts_volume_gain_db"] = 0.0
    new_defaults["metadata"] = meta

    return new_defaults


def migrate_video_to_reel(video: dict, index: int) -> dict:
    old_meta = video.get("metadata", {})
    campaign = old_meta.get("campaign")

    tags = []
    if campaign:
        tags.append(campaign.replace("-", "_"))

    new_meta = {
        "voice_over_language": old_meta.get("voice_over_language", "fil-PH"),
        "tags": tags,
    }

    reel = {
        "id": video.get("id", f"reel-{index:03d}"),
        "reel_text": "TODO: write the actual reel hook/claim here",
        "topic": "TODO",
        "hook_text": "Did you know?",
        "cta": "Follow for more reels!",
        "visual_subject": video.get("visual_subject", video.get("visual_prompt", video.get("prompt", ""))),
        "narration": video.get("narration", ""),
        "narration_style": video.get("narration_style", ""),
        "audio_direction": video.get("audio_direction", ""),
        "shot_direction": video.get("shot_direction", ""),
        "negative_prompt": clean_negative_prompt(video.get("negative_prompt", "")),
        "metadata": new_meta,
    }
    return reel


def migrate(old_schema: dict) -> dict:
    old_items = old_schema.get("videos", old_schema.get("video_reels", []))
    new_schema = {
        "defaults": migrate_defaults(old_schema.get("defaults", {})),
        "video_reels": [
            migrate_video_to_reel(v, i + 1)
            for i, v in enumerate(old_items)
        ],
    }
    return new_schema


def main():
    if len(sys.argv) != 3:
        print("Usage: python migrate_to_video_reel.py <input.json> <output.json>")
        sys.exit(1)

    input_path, output_path = sys.argv[1], sys.argv[2]

    with open(input_path, "r", encoding="utf-8") as f:
        old_schema = json.load(f)

    new_schema = migrate(old_schema)

    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(new_schema, f, indent=2, ensure_ascii=False)

    print(f"Migrated {len(old_schema.get('videos', old_schema.get('video_reels', [])))} videos -> "
          f"{len(new_schema['video_reels'])} reel stubs.")
    print(f"Written to {output_path}")
    print("\nReminder: metadata.reel_text and metadata.topic fields are "
          "placeholders — fill these in manually since the old schema has "
          "no concept of a standalone reel.")


if __name__ == "__main__":
    main()
