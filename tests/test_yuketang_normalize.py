from __future__ import annotations

import pytest

from platforms.base import CoursePayload
from platforms.yuketang import normalize_activities, normalize_courses, normalize_tasks
from ui.courses import activity_rows


COURSES = [
    {
        "classroom_id": 91000001,
        "name": "测试学期-测试班级-甲",
        "term": 202601,
        "teacher": {"name": "测试教师甲"},
        "course": {"id": 7100001, "name": "测试课程甲"},
    },
    {
        "classroom_id": 91000002,
        "name": "测试学期-测试班级-乙",
        "term": 202601,
        "teacher": {"name": "测试教师乙"},
        "course": {"id": 7100002, "name": "测试课程乙"},
    },
]

ACTIVITIES = [
    {
        "type": 14,
        "id": 81000001,
        "title": "测试课堂活动",
        "is_finished": True,
    },
    {
        "type": 9,
        "id": 81000002,
        "title": "测试资料报告",
        "hasRead": True,
    },
    {
        "type": 5,
        "id": 81000003,
        "title": "测试作业",
        "deadline": 1796702400000,
        "status": 2,
        "problem_count": 1,
        "progress": 1,
        "unfinished": 0,
    },
]


def test_normalize_courses_keeps_classroom_as_class_key():
    items, missing = normalize_courses(COURSES)
    assert missing == []
    assert [(item.remote_course_id, item.class_key, item.name) for item in items] == [
        ("7100001", "91000001", "测试课程甲"),
        ("7100002", "91000002", "测试课程乙"),
    ]
    assert items[1].teacher == "测试教师乙"
    assert items[1].state == "测试学期-测试班级-乙"


def test_normalize_activities_maps_known_types_and_deadline():
    course = CoursePayload(
        remote_course_id="7100002",
        class_key="91000002",
        name="测试课程乙",
    )
    items, missing = normalize_activities(ACTIVITIES, course)
    assert missing == []
    assert [(item.source_id, item.kind, item.state) for item in items] == [
        ("81000001", "lesson", "已结束"),
        ("81000002", "material", "已读"),
        ("81000003", "homework", "已完成"),
    ]
    assert items[2].ends_at == "2026-12-08T12:00:00+08:00"


def test_normalize_tasks_only_for_items_with_deadline():
    course = CoursePayload(
        remote_course_id="7100002",
        class_key="91000002",
        name="测试课程乙",
    )
    activities, _ = normalize_activities(ACTIVITIES, course)
    tasks, missing = normalize_tasks(activities, ACTIVITIES)
    assert missing == []
    assert len(tasks) == 1
    assert tasks[0].source_id == "81000003"
    assert tasks[0].activity_source_id == "81000003"
    assert tasks[0].status == "已完成"
    assert tasks[0].due_at == "2026-12-08T12:00:00+08:00"


def test_normalize_course_schema_change_reports_missing_field():
    items, missing = normalize_courses([{"classroom_id": 1, "course": {"id": 2}}])
    assert items == []
    assert missing == ["course[0].name"]


def test_normalize_type4_graded_assignment_is_completed():
    course = CoursePayload(
        remote_course_id="7100001",
        class_key="91000003",
        name="测试课程甲",
    )
    raw = [
        {
            "type": 4,
            "id": 81000004,
            "title": "测试自主学习作业",
            "deadline": 1796829600000,
            "status": 3,
            "score": 67,
            "total_score": 100,
            "problem_count": 13,
            "progress": None,
        }
    ]
    activities, missing = normalize_activities(raw, course)
    assert missing == []
    assert activities[0].kind == "homework"
    assert activities[0].raw_type == "作业"
    assert activities[0].state == "已完成"
    tasks, _ = normalize_tasks(activities, raw)
    assert tasks[0].status == "已完成"
    assert tasks[0].due_at == "2026-12-09T23:20:00+08:00"


def test_lesson_state_positive_and_negative_reaches_ui_rows():
    course = CoursePayload(
        remote_course_id="7100002",
        class_key="91000002",
        name="测试课程乙",
    )
    raw = [
        {
            "type": 14,
            "id": 81000011,
            "title": "合成当前课堂正例",
            "is_finished": False,
        },
        {
            "type": 14,
            "id": 81000012,
            "title": "合成当前课堂反例",
            "is_finished": True,
        },
    ]
    activities, missing = normalize_activities(raw, course)
    assert missing == []
    assert [item.state for item in activities] == ["未结束", "已结束"]
    rows = activity_rows(
        [
            {
                "id": item.source_id,
                "title": item.title,
                "raw_type": item.raw_type,
                "kind": item.kind,
                "state": item.state,
                "starts_at": item.starts_at,
                "ends_at": item.ends_at,
            }
            for item in activities
        ]
    )
    assert [row["state"] for row in rows] == ["未结束", "已结束"]
    assert rows[0]["title"] == "合成当前课堂正例"


@pytest.mark.parametrize("finished", ["missing", None, "false", 0, "true"])
def test_lesson_state_invalid_values_are_unknown(finished):
    course = CoursePayload(
        remote_course_id="7100002",
        class_key="91000002",
        name="测试课程乙",
    )
    item = {
        "type": 14,
        "id": 81000013,
        "title": "合成异常课堂状态",
    }
    if finished != "missing":
        item["is_finished"] = finished
    activities, missing = normalize_activities([item], course)
    assert missing == []
    assert activities[0].state == "未知"
    rows = activity_rows(
        [
            {
                "id": activities[0].source_id,
                "title": activities[0].title,
                "raw_type": activities[0].raw_type,
                "kind": activities[0].kind,
                "state": activities[0].state,
                "starts_at": activities[0].starts_at,
                "ends_at": activities[0].ends_at,
            }
        ]
    )
    assert rows[0]["state"] == "未知"

