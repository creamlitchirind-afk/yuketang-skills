from __future__ import annotations

from platforms.base import CoursePayload
from platforms.yuketang import normalize_activities, normalize_courses, normalize_tasks


COURSES = [
    {
        "classroom_id": 25065627,
        "name": "2026秋-24医学信息工程本",
        "term": 202601,
        "teacher": {"name": "韩惠蕊"},
        "course": {"id": 3075187, "name": "医学数据挖掘"},
    },
    {
        "classroom_id": 25065599,
        "name": "2026秋-24医学信息工程本",
        "term": 202601,
        "teacher": {"name": "陈琼"},
        "course": {"id": 3075334, "name": "操作系统与应用"},
    },
]

ACTIVITIES = [
    {
        "type": 14,
        "id": 36240476,
        "title": "操作系统与应用（实验）",
        "is_finished": True,
    },
    {
        "type": 9,
        "id": 36240334,
        "title": "《操作系统与应用》第1次实验报告",
        "hasRead": True,
    },
    {
        "type": 5,
        "id": 36240333,
        "title": "操作系统与应用实验1",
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
        ("3075187", "25065627", "医学数据挖掘"),
        ("3075334", "25065599", "操作系统与应用"),
    ]
    assert items[1].teacher == "陈琼"
    assert items[1].state == "2026秋-24医学信息工程本"


def test_normalize_activities_maps_known_types_and_deadline():
    course = CoursePayload(
        remote_course_id="3075334",
        class_key="25065599",
        name="操作系统与应用",
    )
    items, missing = normalize_activities(ACTIVITIES, course)
    assert missing == []
    assert [(item.source_id, item.kind, item.state) for item in items] == [
        ("36240476", "lesson", "已结束"),
        ("36240334", "material", "已读"),
        ("36240333", "homework", "已完成"),
    ]
    assert items[2].ends_at == "2026-12-08T12:00:00+08:00"


def test_normalize_tasks_only_for_items_with_deadline():
    course = CoursePayload(
        remote_course_id="3075334",
        class_key="25065599",
        name="操作系统与应用",
    )
    activities, _ = normalize_activities(ACTIVITIES, course)
    tasks, missing = normalize_tasks(activities, ACTIVITIES)
    assert missing == []
    assert len(tasks) == 1
    assert tasks[0].source_id == "36240333"
    assert tasks[0].activity_source_id == "36240333"
    assert tasks[0].status == "已完成"
    assert tasks[0].due_at == "2026-12-08T12:00:00+08:00"


def test_normalize_course_schema_change_reports_missing_field():
    items, missing = normalize_courses([{"classroom_id": 1, "course": {"id": 2}}])
    assert items == []
    assert missing == ["course[0].name"]


def test_normalize_type4_graded_assignment_is_completed():
    course = CoursePayload(
        remote_course_id="3075187",
        class_key="25065626",
        name="医学数据挖掘",
    )
    raw = [
        {
            "type": 4,
            "id": 36117450,
            "title": "自主学习作业",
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
