from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any


class QueueError(RuntimeError):
    """Raised when the topic workbook cannot provide or update a queue item."""


@dataclass(frozen=True)
class TopicRow:
    workbook_path: str
    sheet_name: str
    row_index: int
    id: str
    series: str
    topic: str
    hook: str
    visual_complexity: str
    remark: str
    status: str


class TopicWorkbook:
    SHEET_NAME = "TO PROCESS"
    HEADER_MAP = {
        "ID": "id",
        "Series": "series",
        "Topic": "topic",
        "Hook": "hook",
        "Visual Complexity": "visual_complexity",
        "Remark": "remark",
        "Status": "status",
    }

    def __init__(self, workbook_path: Path | str) -> None:
        self.workbook_path = Path(workbook_path)

    def claim_next_topic(self) -> TopicRow:
        workbook = self._load_workbook()
        sheet = self._sheet(workbook)
        headers = self._headers(sheet)
        status_column = headers["status"]
        for row_index in range(2, sheet.max_row + 1):
            raw_status = sheet.cell(row=row_index, column=status_column).value
            normalized_status = self._string(raw_status).strip().lower()
            if normalized_status == "done" or normalized_status == "on-going":
                continue
            sheet.cell(row=row_index, column=status_column).value = "on-going"
            workbook.save(self.workbook_path)
            return self._topic_row(sheet, headers, row_index, status="on-going")
        raise QueueError(f"No eligible topics found in sheet '{self.SHEET_NAME}'.")

    def mark_done(self, topic: TopicRow, remark: str) -> None:
        self._update_topic(topic, status="Done", remark=remark)

    def mark_failed(self, topic: TopicRow, remark: str) -> None:
        self._update_topic(topic, status="Failed", remark=remark)

    def _update_topic(self, topic: TopicRow, status: str, remark: str) -> None:
        workbook = self._load_workbook()
        sheet = self._sheet(workbook)
        headers = self._headers(sheet)
        sheet.cell(row=topic.row_index, column=headers["status"]).value = status
        sheet.cell(row=topic.row_index, column=headers["remark"]).value = remark
        workbook.save(self.workbook_path)

    def _topic_row(self, sheet: Any, headers: dict[str, int], row_index: int, status: str) -> TopicRow:
        return TopicRow(
            workbook_path=str(self.workbook_path),
            sheet_name=self.SHEET_NAME,
            row_index=row_index,
            id=self._string(sheet.cell(row=row_index, column=headers["id"]).value),
            series=self._string(sheet.cell(row=row_index, column=headers["series"]).value),
            topic=self._string(sheet.cell(row=row_index, column=headers["topic"]).value),
            hook=self._string(sheet.cell(row=row_index, column=headers["hook"]).value),
            visual_complexity=self._string(sheet.cell(row=row_index, column=headers["visual_complexity"]).value),
            remark=self._string(sheet.cell(row=row_index, column=headers["remark"]).value),
            status=status,
        )

    def _load_workbook(self) -> Any:
        try:
            import openpyxl
        except ModuleNotFoundError as error:  # pragma: no cover - depends on env
            raise QueueError("openpyxl is required for workbook queue operations.") from error
        return openpyxl.load_workbook(self.workbook_path)

    def _sheet(self, workbook: Any) -> Any:
        if self.SHEET_NAME not in workbook.sheetnames:
            raise QueueError(f"Workbook is missing required sheet '{self.SHEET_NAME}'.")
        return workbook[self.SHEET_NAME]

    def _headers(self, sheet: Any) -> dict[str, int]:
        headers: dict[str, int] = {}
        for column_index in range(1, sheet.max_column + 1):
            header = self._string(sheet.cell(row=1, column=column_index).value)
            field_name = self.HEADER_MAP.get(header)
            if field_name:
                headers[field_name] = column_index
        missing = [field for field in self.HEADER_MAP.values() if field not in headers]
        if missing:
            raise QueueError(f"Workbook sheet '{self.SHEET_NAME}' is missing required headers: {', '.join(missing)}")
        return headers

    def _string(self, value: Any) -> str:
        return value.strip() if isinstance(value, str) else ("" if value is None else str(value))
