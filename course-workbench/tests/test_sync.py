from __future__ import annotations

from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

from core.db import Database, course_key
from core.logger import configure_logger
from platforms.base import AdapterResult
from platforms.mock import MockAdapter, MockCourse
from platforms.registry import AdapterRegistry
from services.normalize import validate_courses
from services.session import SessionManager
from services.sync import SyncService
from tests.conftest import ACCOUNT, ALIAS, PLATFORM


def refresh(sync, platform: str = PLATFORM, alias: str = ALIAS):
    return sync.refresh(platform, ACCOUNT, alias)


def seed(db, sync):
    report = refresh(sync)
    assert report.status == "ok"
    return db.account_id(PLATFORM, ACCOUNT)


def test_initial_counts(db, sync):
    report = refresh(sync)
    assert report.status == "ok"
    assert report.counts == {"courses": 3, "activities": 5, "tasks": 3}
    courses = db.list_courses(PLATFORM, ACCOUNT)
    assert [item["activity_count"] for item in courses] == [2, 2, 1]
    assert [item["task_count"] for item in courses] == [1, 2, 0]


def test_refresh_is_idempotent(db, sync):
    account_id = seed(db, sync)
    first = db.list_courses(PLATFORM, ACCOUNT)
    first_tasks = db.all_tasks()
    report = refresh(sync)
    assert report.counts == {"courses": 3, "activities": 5, "tasks": 3}
    second = db.list_courses(PLATFORM, ACCOUNT)
    assert [(item["remote_course_id"], item["class_key"], item["name"]) for item in first] == [
        (item["remote_course_id"], item["class_key"], item["name"]) for item in second
    ]
    assert [(item["source_id"], item["status"]) for item in first_tasks] == [
        (item["source_id"], item["status"]) for item in db.all_tasks()
    ]
    assert db.counts(account_id) == {"courses": 3, "activities": 5, "tasks": 3}


def test_invalid_course_list_does_not_clear_baseline(adapters, db, sync):
    account_id = seed(db, sync)
    before = db.last_success_at(account_id)
    adapters[PLATFORM].course_failure = "schema_change"
    report = refresh(sync)
    assert report.status == "failed"
    assert db.counts(account_id) == {"courses": 3, "activities": 5, "tasks": 3}
    assert db.last_success_at(account_id) == before
    assert any(item["resource"] == "courses" and item["error_code"] for item in db.sync_meta(account_id))


def test_missing_partition_preserves_only_that_partition(adapters, db, sync):
    account_id = seed(db, sync)
    before = db.last_success_at(account_id)
    adapters[PLATFORM].activity_failures["CJ-102"] = "timeout"
    report = refresh(sync)
    assert report.status == "partial"
    assert report.counts == {"courses": 3, "activities": 5, "tasks": 3}
    course_id = db.course_id(account_id, "CJ-102", "2024-B")
    assert len(db.list_activities(course_id)) == 2
    assert len(db.list_tasks(course_id)) == 2
    meta = {
        (item["course_key"], item["resource"]): item
        for item in db.sync_meta(account_id)
    }
    activity_meta = meta[(course_key("CJ-102", "2024-B"), "activities")]
    assert activity_meta["status"] == "timeout"
    assert activity_meta["last_success_at"] == before


def test_confirmed_empty_partition_clears_only_after_positive_empty(adapters, db, sync):
    account_id = seed(db, sync)
    course_id = db.course_id(account_id, "CJ-103", "2024-C")
    assert len(db.list_activities(course_id)) == 1
    adapters[PLATFORM].activity_failures["CJ-103"] = "empty"
    report = refresh(sync)
    assert report.status == "ok"
    assert len(db.list_activities(course_id)) == 0
    assert report.counts["activities"] == 4

    adapters[PLATFORM].activity_failures.pop("CJ-103")
    assert refresh(sync).status == "ok"
    assert len(db.list_activities(course_id)) == 1


def test_schema_change_with_missing_field_keeps_old_data(adapters, db, sync):
    account_id = seed(db, sync)
    adapters[PLATFORM].course_failure = "schema_change"
    report = refresh(sync)
    assert report.status == "failed"
    assert len(db.list_courses(PLATFORM, ACCOUNT)) == 3
    meta = db.sync_meta(account_id)
    assert any(item["resource"] == "courses" and item["status"] == "schema_change" for item in meta)


def test_logs_and_schema_do_not_store_raw_fields(settings, db, sync):
    seed(db, sync)
    log_text = (Path(settings.log_dir) / "course_workbench.log").read_text(encoding="utf-8")
    assert "数据结构与算法" not in log_text
    assert "CJ-101" not in log_text
    assert "demo-student" not in log_text
    columns = {
        row[1]
        for table in ("accounts", "courses", "activities", "tasks", "sync_meta")
        for row in _table_columns(db, table)
    }
    assert "raw_json" not in columns
    assert "url" not in columns
    assert "token" not in columns


def _table_columns(db, table: str):
    import sqlite3

    connection = sqlite3.connect(db.path)
    try:
        return connection.execute(f"PRAGMA table_info({table})").fetchall()
    finally:
        connection.close()


def test_course_key_is_platform_and_account_scoped(adapters, db, sync):
    seed(db, sync)
    adapters[PLATFORM].course_failure = "timeout"
    report = refresh(sync)
    assert report.status == "failed"
    assert db.course_id(db.account_id(PLATFORM, ACCOUNT), "CJ-101", "2024-A") is not None
    assert course_key("CJ-101", "2024-A") != course_key("CJ-101", "XT-2024-01")

def test_reopen_database_reads_same_counts(db, sync):
    account_id = seed(db, sync)
    reopened = Database(db.path)
    reopened.initialize()
    assert reopened.counts(account_id) == {"courses": 3, "activities": 5, "tasks": 3}
    assert len(reopened.list_courses(PLATFORM, ACCOUNT)) == 3


def test_partial_partition_preserves_old_partition(adapters, db, sync):
    account_id = seed(db, sync)
    before = db.last_success_at(account_id)
    adapters[PLATFORM].activity_failures["CJ-102"] = "partial"
    report = refresh(sync)
    assert report.status == "partial"
    course_id = db.course_id(account_id, "CJ-102", "2024-B")
    assert len(db.list_activities(course_id)) == 2
    meta = {
        (item["course_key"], item["resource"]): item
        for item in db.sync_meta(account_id)
    }
    activity_meta = meta[(course_key("CJ-102", "2024-B"), "activities")]
    assert activity_meta["status"] == "partial"
    assert activity_meta["last_success_at"] == before


def test_actual_account_key_is_used_instead_of_placeholder(adapters, db, sync):
    actual = "changjiang:3612:abc123def456"
    adapters[PLATFORM].account_key = actual
    report = refresh(sync)
    assert report.status == "ok"
    assert report.account_key == actual
    assert report.counts == {"courses": 3, "activities": 5, "tasks": 3}
    assert db.account_id(PLATFORM, ACCOUNT) is None
    assert len(db.list_courses(PLATFORM, actual)) == 3


def test_mock_platform_writes_only_to_demo_database(settings):
    real_db = Database(settings.real_db)
    demo_db = Database(settings.demo_db)
    real_db.initialize()
    demo_db.initialize()
    adapter = MockAdapter(PLATFORM)
    sync = SyncService(
        real_db,
        SessionManager(),
        AdapterRegistry({PLATFORM: adapter}),
        configure_logger(settings.log_dir),
        demo_db=demo_db,
    )
    report = sync.refresh(PLATFORM, ACCOUNT, ALIAS)
    assert report.status == "ok"
    assert report.counts == {"courses": 3, "activities": 5, "tasks": 3}
    assert real_db.account_id(PLATFORM, ACCOUNT) is None
    demo_id = demo_db.account_id(PLATFORM, ACCOUNT)
    assert demo_id is not None
    assert demo_db.counts(demo_id) == {"courses": 3, "activities": 5, "tasks": 3}


def test_one_course_partition_failure_does_not_block_other_courses(adapters, db, sync):
    account_id = seed(db, sync)
    adapter = adapters[PLATFORM]
    original = next(item for item in adapter._courses if item.course.remote_course_id == "CJ-103")
    changed = replace(
        original,
        activities=(replace(original.activities[0], title="TCP 四次挥手"),),
    )
    adapter._courses = tuple(
        changed if item.course.remote_course_id == "CJ-103" else item
        for item in adapter._courses
    )
    adapter.activity_failures["CJ-102"] = "timeout"
    report = refresh(sync)
    assert report.status == "partial"
    cj102 = db.course_id(account_id, "CJ-102", "2024-B")
    cj103 = db.course_id(account_id, "CJ-103", "2024-C")
    assert [item["title"] for item in db.list_activities(cj102)] == ["进程调度与死锁", "实验二：进程同步"]
    assert [item["title"] for item in db.list_activities(cj103)] == ["TCP 四次挥手"]
    assert report.counts["activities"] == 5


def test_optional_extra_field_is_ignored():
    base = next(
        item for item in MockAdapter(PLATFORM).list_courses(
            SimpleNamespace(
                platform=PLATFORM,
                account_key=ACCOUNT,
                generation=1,
                alias=ALIAS,
            )
        ).items
    )
    extra = SimpleNamespace(**vars(base), unexpected_optional_field="ignored")
    items, missing = validate_courses([extra])
    assert not missing
    assert items[0].remote_course_id == base.remote_course_id
    assert not hasattr(items[0], "unexpected_optional_field")
