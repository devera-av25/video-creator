from __future__ import annotations

from pathlib import Path

import pytest

openpyxl = pytest.importorskip("openpyxl")

from agentic_video_generator.topic_queue import QueueError, TopicWorkbook


def _write_workbook(path: Path) -> None:
    workbook = openpyxl.Workbook()
    default_sheet = workbook.active
    workbook.remove(default_sheet)
    sheet = workbook.create_sheet("TO PROCESS")
    sheet.append(["ID", "Series", "Topic", "Hook", "Visual Complexity", "Remark", "Status"])
    sheet.append(["23", "Weird Pets", "Tiny Exotic Pets", "Smaller than your fingertip pets", "Low", "", ""])
    sheet.append(["81", "Earth Weird", "Weird Weather", "Weather events that defy logic", "Low", "", "Done"])
    workbook.save(path)


def test_topic_workbook_claims_first_non_done_row_and_updates_status(tmp_path: Path) -> None:
    workbook_path = tmp_path / "topics.xlsx"
    _write_workbook(workbook_path)
    queue = TopicWorkbook(workbook_path)

    topic = queue.claim_next_topic()

    assert topic.id == "23"
    assert topic.topic == "Tiny Exotic Pets"
    assert topic.status == "on-going"

    reloaded = openpyxl.load_workbook(workbook_path)
    sheet = reloaded["TO PROCESS"]
    assert sheet["G2"].value == "on-going"


def test_topic_workbook_marks_done_with_output_path(tmp_path: Path) -> None:
    workbook_path = tmp_path / "topics.xlsx"
    _write_workbook(workbook_path)
    queue = TopicWorkbook(workbook_path)
    topic = queue.claim_next_topic()

    queue.mark_done(topic, "inputs/weird_pets/23-tiny-exotic-pets/reel_0.json")

    reloaded = openpyxl.load_workbook(workbook_path)
    sheet = reloaded["TO PROCESS"]
    assert sheet["G2"].value == "Done"
    assert sheet["F2"].value == "inputs/weird_pets/23-tiny-exotic-pets/reel_0.json"


def test_topic_workbook_raises_when_no_eligible_rows(tmp_path: Path) -> None:
    workbook_path = tmp_path / "topics.xlsx"
    _write_workbook(workbook_path)
    reloaded = openpyxl.load_workbook(workbook_path)
    sheet = reloaded["TO PROCESS"]
    sheet["G2"] = "Done"
    reloaded.save(workbook_path)

    queue = TopicWorkbook(workbook_path)

    with pytest.raises(QueueError, match="No eligible topics"):
        queue.claim_next_topic()
