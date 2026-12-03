from __future__ import annotations

import re

from platforms.base import CoursePayload
from platforms.yuketang import YuketangAdapter


class FakeLogsAdapter(YuketangAdapter):
    def __init__(self, pages, *, max_log_pages=50):
        super().__init__(
            profile_dir="C:/temp/fake-profile",
            headless=True,
            max_log_pages=max_log_pages,
        )
        self.pages = pages
        self.calls: list[int] = []
        self._courses_raw = [
            {
                "classroom_id": "TEST-CLASS-9001",
                "name": "测试班次",
                "teacher": {"name": "测试教师"},
                "course": {"id": "TEST-COURSE-9001", "name": "测试课程"},
            }
        ]

    def _api(self, path: str) -> dict:
        page_no = int(re.search(r"page=(\d+)", path).group(1))
        self.calls.append(page_no)
        if page_no >= len(self.pages):
            return {"status": 200, "body": {"errcode": 0, "data": {"activities": [], "has_more": False}}}
        return {"status": 200, "body": {"errcode": 0, "data": self.pages[page_no]}}


def _activity(item_id: int, *, deadline: int | None = None) -> dict:
    item = {
        "type": 4 if deadline else 14,
        "id": item_id,
        "title": f"活动 {item_id}",
        "is_finished": True,
    }
    if deadline:
        item.update({"deadline": deadline, "score": 60, "problem_count": 1})
    return item


def _pages(total: int, page_size: int = 20):
    items = [_activity(index + 1, deadline=1796829600000 if index == total - 1 else None)
             for index in range(total)]
    pages = []
    for start in range(0, total, page_size):
        batch = items[start:start + page_size]
        pages.append({"activities": batch, "has_more": start + page_size < total})
    return pages


def test_eighty_one_items_are_read_across_five_pages():
    adapter = FakeLogsAdapter(_pages(81), max_log_pages=50)
    result = adapter.list_activities(
        None,
        CoursePayload(remote_course_id="TEST-COURSE-9001", class_key="TEST-CLASS-9001", name="测试课程"),
    )
    assert result.status == "complete"
    assert len(result.items) == 81
    assert adapter.calls == [0, 1, 2, 3, 4]
    tasks = adapter.list_tasks(
        None,
        CoursePayload(remote_course_id="TEST-COURSE-9001", class_key="TEST-CLASS-9001", name="测试课程"),
    )
    assert tasks.status == "complete"
    assert [item.source_id for item in tasks.items] == ["81"]


def test_page_limit_preserves_old_partition():
    adapter = FakeLogsAdapter(_pages(81), max_log_pages=4)
    result = adapter.list_activities(
        None,
        CoursePayload(remote_course_id="TEST-COURSE-9001", class_key="TEST-CLASS-9001", name="测试课程"),
    )
    assert result.status == "partial"
    assert result.error_code == "pagination_limit"
    assert result.items == ()
    assert adapter.calls == [0, 1, 2, 3]
    assert "TEST-CLASS-9001" not in adapter._logs_raw


def test_page_request_failure_is_not_complete():
    pages = _pages(81)
    adapter = FakeLogsAdapter(pages, max_log_pages=50)

    original_api = adapter._api

    def failing_api(path: str):
        page_no = int(re.search(r"page=(\d+)", path).group(1))
        if page_no == 2:
            return {"status": 502, "body": None}
        return original_api(path)

    adapter._api = failing_api
    result = adapter.list_activities(
        None,
        CoursePayload(remote_course_id="TEST-COURSE-9001", class_key="TEST-CLASS-9001", name="测试课程"),
    )
    assert result.status == "timeout"
    assert "TEST-CLASS-9001" not in adapter._logs_raw


def test_missing_has_more_is_schema_change():
    adapter = FakeLogsAdapter(
        [{"activities": [_activity(1)], "has_more": False}],
        max_log_pages=50,
    )

    def missing_flag(path: str):
        return {"status": 200, "body": {"errcode": 0, "data": {"activities": [_activity(1)]}}}

    adapter._api = missing_flag
    result = adapter.list_activities(
        None,
        CoursePayload(remote_course_id="TEST-COURSE-9001", class_key="TEST-CLASS-9001", name="测试课程"),
    )
    assert result.status == "schema_change"
    assert result.missing_fields == ("has_more",)


def test_confirmed_empty_page_is_empty():
    adapter = FakeLogsAdapter(
        [{"activities": [], "has_more": False}],
        max_log_pages=50,
    )
    result = adapter.list_activities(
        None,
        CoursePayload(remote_course_id="TEST-COURSE-9001", class_key="TEST-CLASS-9001", name="测试课程"),
    )
    assert result.status == "empty"
    assert result.items == ()


def test_null_has_more_is_schema_change_not_terminal():
    adapter = FakeLogsAdapter(
        [{"activities": [_activity(1)], "has_more": None}],
        max_log_pages=50,
    )
    result = adapter.list_activities(
        None,
        CoursePayload(remote_course_id="TEST-COURSE-9001", class_key="TEST-CLASS-9001", name="测试课程"),
    )
    assert result.status == "schema_change"
    assert result.error_code == "has_more_invalid_type"
    assert result.missing_fields == ("has_more",)
    assert "TEST-CLASS-9001" not in adapter._logs_raw


def test_non_boolean_has_more_is_schema_change():
    adapter = FakeLogsAdapter(
        [{"activities": [_activity(1)], "has_more": 0}],
        max_log_pages=50,
    )
    result = adapter.list_activities(
        None,
        CoursePayload(remote_course_id="TEST-COURSE-9001", class_key="TEST-CLASS-9001", name="测试课程"),
    )
    assert result.status == "schema_change"
    assert result.error_code == "has_more_invalid_type"
    assert result.missing_fields == ("has_more",)


def test_false_has_more_is_valid_terminal_page():
    adapter = FakeLogsAdapter(
        [{"activities": [_activity(1)], "has_more": False}],
        max_log_pages=50,
    )
    result = adapter.list_activities(
        None,
        CoursePayload(remote_course_id="TEST-COURSE-9001", class_key="TEST-CLASS-9001", name="测试课程"),
    )
    assert result.status == "complete"
    assert len(result.items) == 1
    assert adapter.calls == [0]
