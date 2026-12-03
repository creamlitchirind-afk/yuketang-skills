from __future__ import annotations

from dataclasses import replace

from core.config import Settings
from core.db import Database
from platforms.base import CoursePayload
from platforms.yuketang import YuketangAdapter


def test_identity_key_is_stable_and_does_not_expose_user_id():
    first = YuketangAdapter._account_key("12345678", "测试学校")
    second = YuketangAdapter._account_key("12345678", "测试学校")
    other_school = YuketangAdapter._account_key("12345678", "另一学校")
    assert first == second
    assert first != other_school
    assert "12345678" not in first
    assert "测试学校" not in first


def test_demo_and_real_databases_are_separate(tmp_path, monkeypatch):
    monkeypatch.delenv("NICEGUI_USER_SIMULATION", raising=False)
    monkeypatch.delenv("COURSE_WORKBENCH_YUKETANG_REAL", raising=False)
    settings = Settings.from_env(tmp_path)
    assert settings.db_path == settings.real_db
    demo = replace(settings, yuketang_real=False)
    assert demo.db_path == demo.demo_db
    assert settings.db_path != demo.db_path

    real_db = Database(settings.real_db)
    demo_db = Database(demo.demo_db)
    real_db.initialize()
    demo_db.initialize()

    course = CoursePayload(
        remote_course_id="CJ-101",
        class_key="2024-A",
        name="同名课程",
        state="在学",
        teacher="测试教师",
    )
    for db, account in ((real_db, "账号甲"), (demo_db, "账号乙")):
        account_id = db.ensure_account(
            "changjiang_yuketang",
            account,
            "测试账号",
            session_ref=None,
            login_status="logged_in",
            seen_at="2026-12-03T00:00:00+00:00",
        )
        db.replace_courses(account_id, [course], "2026-12-03T00:00:00+00:00")

    assert len(real_db.list_courses("changjiang_yuketang", "账号甲")) == 1
    assert len(demo_db.list_courses("changjiang_yuketang", "账号乙")) == 1
    assert len(real_db.list_courses("changjiang_yuketang", "账号乙")) == 0
    assert real_db.latest_account_key("changjiang_yuketang") == "账号甲"
    assert demo_db.latest_account_key("changjiang_yuketang") == "账号乙"
