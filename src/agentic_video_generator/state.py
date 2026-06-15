from __future__ import annotations

import json
from pathlib import Path

from agentic_video_generator.models import BatchInputSpec, RunItemState, RunManifest
from agentic_video_generator.utils import to_jsonable, utc_now_iso


class RunManifestStore:
    def __init__(self, run_dir: Path) -> None:
        self.run_dir = run_dir
        self.manifest_path = run_dir / "run-manifest.json"

    def load_or_initialize(self, spec: BatchInputSpec, input_file: Path) -> RunManifest:
        self.run_dir.mkdir(parents=True, exist_ok=True)

        if self.manifest_path.exists():
            manifest = RunManifest.from_dict(json.loads(self.manifest_path.read_text(encoding="utf-8")))
            changed = self._normalize_interrupted_items(manifest)
            changed = self._reconcile_spec(manifest, spec) or changed
            manifest.current_item_id = self.next_pending_item_id(manifest)
            manifest.status = "completed" if manifest.current_item_id is None else manifest.status
            if changed:
                manifest.updated_at = utc_now_iso()
                self._persist(manifest)
            return manifest

        now = utc_now_iso()
        manifest = RunManifest(
            run_id=self.run_dir.name,
            input_file=str(input_file),
            status="pending",
            created_at=now,
            updated_at=now,
            item_order=[reel.id for reel in spec.video_reels],
            current_item_id=spec.video_reels[0].id if spec.video_reels else None,
            items={
                reel.id: RunItemState(
                    status="pending",
                    spec_hash=reel.spec_hash(),
                )
                for reel in spec.video_reels
            },
        )
        self._persist(manifest)
        return manifest

    def next_pending_item_id(self, manifest: RunManifest) -> str | None:
        for item_id in manifest.item_order:
            if manifest.items[item_id].status != "completed":
                return item_id
        return None

    def mark_item_running(self, manifest: RunManifest, item_id: str) -> None:
        item = manifest.items[item_id]
        item.status = "running"
        item.started_at = item.started_at or utc_now_iso()
        item.error = None
        manifest.status = "running"
        manifest.current_item_id = item_id
        manifest.updated_at = utc_now_iso()
        self._persist(manifest)

    def mark_item_completed(self, manifest: RunManifest, item_id: str, outputs: list[str]) -> None:
        item = manifest.items[item_id]
        item.status = "completed"
        item.completed_at = utc_now_iso()
        item.error = None
        item.outputs = outputs
        manifest.current_item_id = self.next_pending_item_id(manifest)
        manifest.status = "completed" if manifest.current_item_id is None else "running"
        manifest.updated_at = utc_now_iso()
        self._persist(manifest)

    def mark_item_failed(self, manifest: RunManifest, item_id: str, error_message: str) -> None:
        item = manifest.items[item_id]
        item.status = "failed"
        item.error = error_message
        manifest.status = "failed"
        manifest.current_item_id = item_id
        manifest.updated_at = utc_now_iso()
        self._persist(manifest)

    def _normalize_interrupted_items(self, manifest: RunManifest) -> bool:
        changed = False
        for item_id in manifest.item_order:
            item = manifest.items[item_id]
            if item.status == "running":
                item.status = "failed"
                item.error = "Run interrupted before completion."
                changed = True
        return changed

    def _reconcile_spec(self, manifest: RunManifest, spec: BatchInputSpec) -> bool:
        changed = False
        spec_map = {reel.id: reel for reel in spec.video_reels}

        for item_id, item_state in manifest.items.items():
            if item_state.status == "completed":
                if item_id not in spec_map:
                    raise ValueError(f"Completed item '{item_id}' is missing from the rerun input.")
                if item_state.spec_hash != spec_map[item_id].spec_hash():
                    raise ValueError(f"Completed item '{item_id}' changed since the last successful run.")

        for item_id in list(manifest.items.keys()):
            if item_id not in spec_map and manifest.items[item_id].status != "completed":
                raise ValueError(f"Pending or failed item '{item_id}' is missing from the rerun input.")

        manifest.item_order = [reel.id for reel in spec.video_reels]
        for reel in spec.video_reels:
            if reel.id not in manifest.items:
                manifest.items[reel.id] = RunItemState(status="pending", spec_hash=reel.spec_hash())
                changed = True
            elif manifest.items[reel.id].status != "completed":
                manifest.items[reel.id].spec_hash = reel.spec_hash()
        return changed

    def _persist(self, manifest: RunManifest) -> None:
        self.manifest_path.write_text(json.dumps(to_jsonable(manifest.to_dict()), indent=2), encoding="utf-8")
