from __future__ import annotations

from pathlib import Path

from agentic_video_generator.models import BatchInputSpec, ReelSpec
from agentic_video_generator.state import RunManifestStore


def test_run_manifest_store_resumes_from_last_failed_item(tmp_path: Path) -> None:
    spec = BatchInputSpec(video_reels=[ReelSpec(id="reel-001", prompt="One"), ReelSpec(id="reel-002", prompt="Two")])
    store = RunManifestStore(run_dir=tmp_path)

    manifest = store.load_or_initialize(spec=spec, input_file=tmp_path / "input.json")
    store.mark_item_running(manifest, "reel-001")
    store.mark_item_completed(manifest, "reel-001", outputs=["items/reel-001/video_01.mp4"])
    store.mark_item_running(manifest, "reel-002")
    store.mark_item_failed(manifest, "reel-002", "provider timeout")

    reloaded = store.load_or_initialize(spec=spec, input_file=tmp_path / "input.json")

    assert reloaded.current_item_id == "reel-002"
    assert store.next_pending_item_id(reloaded) == "reel-002"
    assert reloaded.items["reel-001"].status == "completed"
    assert reloaded.items["reel-002"].status == "failed"


def test_run_manifest_store_rejects_changed_completed_item(tmp_path: Path) -> None:
    initial = BatchInputSpec(video_reels=[ReelSpec(id="reel-001", prompt="Original prompt")])
    store = RunManifestStore(run_dir=tmp_path)
    manifest = store.load_or_initialize(spec=initial, input_file=tmp_path / "input.json")
    store.mark_item_running(manifest, "reel-001")
    store.mark_item_completed(manifest, "reel-001", outputs=["items/reel-001/video_01.mp4"])

    changed = BatchInputSpec(video_reels=[ReelSpec(id="reel-001", prompt="Changed prompt")])

    try:
        store.load_or_initialize(spec=changed, input_file=tmp_path / "input.json")
    except ValueError as error:
        assert "changed" in str(error)
    else:
        raise AssertionError("Expected changed completed item to be rejected")
