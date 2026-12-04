from __future__ import annotations

from dataclasses import replace

from core.db import course_key
from platforms.mock import MockCourse
from platforms.base import TaskPayload
from tests.conftest import ACCOUNT, ALIAS, PLATFORM


def refresh(sync, platform: str = PLATFORM, alias: str = ALIAS):
    return sync.refresh(platform, ACCOUNT, alias)


def test_same_remote_id_is_isolated_by_platform(db, sync):
    assert refresh(sync).status == "ok"
    assert refresh(sync, "chaoxing", "演示学生（学习通）").status == "ok"

    longjiang = db.list_courses(PLATFORM, ACCOUNT)
    xuexitong = db.list_courses("chaoxing", ACCOUNT)
    assert len(longjiang) == 3
    assert len(xuexitong) == 2
    assert {item["remote_course_id"] for item in longjiang} == {"CJ-101", "CJ-102", "CJ-103"}
    assert {item["remote_course_id"] for item in xuexitong} == {"CJ-101", "XT-102"}
    assert next(item for item in longjiang if item["remote_course_id"] == "CJ-101")["name"] == "数据结构与算法"
    assert next(item for item in xuexitong if item["remote_course_id"] == "CJ-101")["name"].startswith("【学习通演示】")
    assert db.course_id(1, "CJ-101", "2024-A") is not None
    assert db.course_id(2, "CJ-101", "XT-2024-01") is not None


def test_switch_invalidates_old_generation(session, sync):
    old_scope = session.ensure(PLATFORM, ACCOUNT, ALIAS)
    new_scope = session.switch("chaoxing", ACCOUNT, "演示学生（学习通）")
    assert new_scope.generation > old_scope.generation
    assert not session.is_current(old_scope)


def test_late_result_is_not_written(adapters, db, session, sync):
    adapter = adapters[PLATFORM]

    def switch_away(_scope):
        session.switch("chaoxing", ACCOUNT, "演示学生（学习通）")

    adapter.before_list_courses = switch_away
    report = refresh(sync)
    assert report.status == "stale"
    assert db.list_courses(PLATFORM, ACCOUNT) == []


def test_busy_refresh_is_rejected(adapters, sync):
    import threading
    import time

    adapter = adapters[PLATFORM]
    started = threading.Event()

    def slow(_scope):
        started.set()
        time.sleep(0.25)

    adapter.before_list_courses = slow
    worker = threading.Thread(target=lambda: refresh(sync))
    worker.start()
    assert started.wait(timeout=0.2)
    busy = refresh(sync)
    worker.join(timeout=2)
    assert busy.status == "busy"


def test_task_id_is_stable_for_same_title(adapters, db, sync):
    adapter = adapters[PLATFORM]
    original = next(item for item in adapter._courses if item.course.remote_course_id == "CJ-102")
    duplicate = replace(
        original,
        tasks=original.tasks
        + (
            TaskPayload(
                source_kind="homework",
                source_id="TASK-CJ102-03",
                title="实验报告",
                status="已完成",
                due_at="2026-12-20T23:59:00+08:00",
            ),
        ),
    )
    adapter._courses = tuple(duplicate if item.course.remote_course_id == "CJ-102" else item for item in adapter._courses)
    assert refresh(sync).status == "ok"
    tasks = db.list_tasks(db.course_id(1, "CJ-102", "2024-B"))
    same_title = [item for item in tasks if item["title"] == "实验报告"]
    assert len(same_title) == 2
    assert {item["source_id"] for item in same_title} == {"TASK-CJ102-01", "TASK-CJ102-03"}
    assert {item["status"] for item in same_title} == {"未完成", "已完成"}
