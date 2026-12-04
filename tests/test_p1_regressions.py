from __future__ import annotations

import re
from types import SimpleNamespace

import pytest

from core.db import course_key
from core.logger import configure_logger
from platforms.base import AdapterResult, CoursePayload, Scope, SessionResult
from platforms.mock import MockAdapter
from platforms.registry import AdapterRegistry
from platforms.yuketang import YuketangAdapter
from services.session import SessionManager
from services.sync import SyncReport, SyncService
from tests.conftest import ACCOUNT, ALIAS, PLATFORM
from ui.shell import WorkbenchPage

COURSE = CoursePayload(
    remote_course_id="TEST-COURSE-9001",
    class_key="TEST-CLASS-9001",
    name="测试课程甲",
)
COURSE_B = CoursePayload(
    remote_course_id="TEST-COURSE-9002",
    class_key="TEST-CLASS-9002",
    name="测试课程乙",
)


class FakeSyncAdapter(YuketangAdapter):
    """只替代网络层，保留真实的分页、活动校验与待办分支。"""

    def __init__(self, pages_by_class, courses):
        super().__init__(profile_dir="C:/temp/fake-profile", headless=True)
        self.pages_by_class = pages_by_class
        self.courses = tuple(courses)
        self.calls: list[tuple[str, int]] = []

    def _raw_courses(self):
        return [
            {
                "classroom_id": course.class_key,
                "name": f"测试班次-{course.remote_course_id}",
                "teacher": {"name": "测试教师"},
                "course": {"id": course.remote_course_id, "name": course.name},
            }
            for course in self.courses
        ]

    def restore_session(self, scope: Scope) -> SessionResult:
        self._courses_raw = self._raw_courses()
        self._logs_raw.clear()
        self._activity_results.clear()
        return SessionResult(
            status="logged_in",
            account_key=scope.account_key,
            alias=scope.alias,
        )

    def list_courses(self, scope: Scope) -> AdapterResult[CoursePayload]:
        return AdapterResult(status="complete", items=self.courses)

    def _api(self, path: str) -> dict:
        match = re.search(r"/logs/learn/([^?]+)\?.*page=(\d+)", path)
        if not match:
            return {"status": 404, "body": None}
        class_key, page_no = match.group(1), int(match.group(2))
        self.calls.append((class_key, page_no))
        pages = self.pages_by_class.get(class_key, [])
        if page_no >= len(pages):
            return {
                "status": 200,
                "body": {"errcode": 0, "data": {"activities": [], "has_more": False}},
            }
        return {"status": 200, "body": {"errcode": 0, "data": pages[page_no]}}


def _activity(
    item_id: int,
    *,
    deadline: int | None = None,
    title: str | None = None,
) -> dict:
    item = {
        "type": 4 if deadline else 14,
        "id": item_id,
        "title": title if title is not None else f"活动 {item_id}",
        "is_finished": True,
    }
    if deadline:
        item.update({"deadline": deadline, "score": 60, "problem_count": 1})
    return item


def _pages(total: int, page_size: int = 20):
    items = [
        _activity(index + 1, deadline=1796829600000 if index == total - 1 else None)
        for index in range(total)
    ]
    pages = []
    for start in range(0, total, page_size):
        batch = items[start:start + page_size]
        pages.append({"activities": batch, "has_more": start + page_size < total})
    return pages


def _make_sync(db, settings, adapter):
    session = SessionManager()
    registry = AdapterRegistry({PLATFORM: adapter})
    sync = SyncService(db, session, registry, configure_logger(settings.log_dir))
    return sync, session


def _meta(db, account_id):
    return {
        (item["course_key"], item["resource"]): item
        for item in db.sync_meta(account_id)
    }


def _seed(db, settings, adapter):
    sync, _ = _make_sync(db, settings, adapter)
    report = sync.refresh(PLATFORM, ACCOUNT, ALIAS)
    assert report.status == "ok"
    account_id = db.account_id(PLATFORM, ACCOUNT)
    assert account_id is not None
    return sync, account_id


def test_r1_null_has_more_preserves_activity_and_task_snapshots(db, settings):
    adapter = FakeSyncAdapter({COURSE.class_key: _pages(81)}, [COURSE])
    sync, account_id = _seed(db, settings, adapter)
    before = _meta(db, account_id)
    assert db.counts(account_id) == {"courses": 1, "activities": 81, "tasks": 1}

    bad_pages = _pages(81)
    bad_pages[0] = {**bad_pages[0], "has_more": None}
    adapter.pages_by_class[COURSE.class_key] = bad_pages

    report = sync.refresh(PLATFORM, ACCOUNT, ALIAS)
    assert report.status == "partial"
    assert db.counts(account_id) == {"courses": 1, "activities": 81, "tasks": 1}

    meta = _meta(db, account_id)
    key = course_key(COURSE.remote_course_id, COURSE.class_key)
    for resource in ("activities", "tasks"):
        assert meta[(key, resource)]["status"] == "schema_change"
        assert meta[(key, resource)]["last_success_at"] == before[(key, resource)]["last_success_at"]


@pytest.mark.parametrize("field", ["title", "id"])
def test_r2_missing_required_activity_field_preserves_both_partitions(db, settings, field):
    adapter = FakeSyncAdapter({COURSE.class_key: _pages(81)}, [COURSE])
    sync, account_id = _seed(db, settings, adapter)
    before = _meta(db, account_id)

    bad_pages = _pages(81)
    bad_item = dict(bad_pages[4]["activities"][0])
    bad_item.pop(field)
    bad_pages[4] = {**bad_pages[4], "activities": [bad_item]}
    adapter.pages_by_class[COURSE.class_key] = bad_pages

    report = sync.refresh(PLATFORM, ACCOUNT, ALIAS)
    assert report.status == "partial"
    assert db.counts(account_id) == {"courses": 1, "activities": 81, "tasks": 1}

    meta = _meta(db, account_id)
    key = course_key(COURSE.remote_course_id, COURSE.class_key)
    for resource in ("activities", "tasks"):
        assert meta[(key, resource)]["status"] == "schema_change"
        assert meta[(key, resource)]["last_success_at"] == before[(key, resource)]["last_success_at"]


def test_r2_no_deadline_activity_does_not_create_task(db, settings):
    adapter = FakeSyncAdapter(
        {
            COURSE.class_key: [
                {"activities": [_activity(1)], "has_more": False},
            ]
        },
        [COURSE],
    )
    sync, account_id = _seed(db, settings, adapter)
    assert db.counts(account_id) == {"courses": 1, "activities": 1, "tasks": 0}


def test_r2_unrelated_course_updates_when_one_log_is_invalid(db, settings):
    pages = {
        COURSE.class_key: _pages(81),
        COURSE_B.class_key: [
            {"activities": [_activity(9001, title="乙课程旧活动")], "has_more": False}
        ],
    }
    adapter = FakeSyncAdapter(pages, [COURSE, COURSE_B])
    sync, account_id = _seed(db, settings, adapter)
    assert db.counts(account_id) == {"courses": 2, "activities": 82, "tasks": 1}
    before = _meta(db, account_id)

    bad_pages = _pages(81)
    bad_item = dict(bad_pages[4]["activities"][0])
    bad_item.pop("title")
    bad_pages[4] = {**bad_pages[4], "activities": [bad_item]}
    adapter.pages_by_class[COURSE.class_key] = bad_pages
    adapter.pages_by_class[COURSE_B.class_key] = [
        {"activities": [_activity(9001, title="乙课程新活动")], "has_more": False}
    ]

    report = sync.refresh(PLATFORM, ACCOUNT, ALIAS)
    assert report.status == "partial"
    assert db.counts(account_id) == {"courses": 2, "activities": 82, "tasks": 1}

    course_a = db.course_id(account_id, COURSE.remote_course_id, COURSE.class_key)
    course_b = db.course_id(account_id, COURSE_B.remote_course_id, COURSE_B.class_key)
    assert course_a is not None and course_b is not None
    assert len(db.list_activities(course_a)) == 81
    assert len(db.list_tasks(course_a)) == 1
    assert [item["title"] for item in db.list_activities(course_b)] == ["乙课程新活动"]
    assert db.list_tasks(course_b) == []

    meta = _meta(db, account_id)
    key_a = course_key(COURSE.remote_course_id, COURSE.class_key)
    key_b = course_key(COURSE_B.remote_course_id, COURSE_B.class_key)
    for resource in ("activities", "tasks"):
        assert meta[(key_a, resource)]["last_success_at"] == before[(key_a, resource)]["last_success_at"]
    assert meta[(key_b, "activities")]["status"] == "ok"
    assert meta[(key_b, "activities")]["last_success_at"] is not None


def test_r2_same_round_log_failure_is_reused_and_not_reread(db, settings):
    adapter = FakeSyncAdapter({COURSE.class_key: _pages(81)}, [COURSE])
    sync, account_id = _seed(db, settings, adapter)
    before = _meta(db, account_id)
    key = course_key(COURSE.remote_course_id, COURSE.class_key)
    adapter.calls = []

    next_page = {
        "activities": [_activity(index) for index in range(1, 21)],
        "has_more": False,
    }
    state = {"page_zero_calls": 0}
    original_api = adapter._api

    def flaky_api(path: str):
        match = re.search(r"/logs/learn/([^?]+)\?.*page=(\d+)", path)
        assert match is not None
        class_key, page_no = match.group(1), int(match.group(2))
        if page_no == 0:
            adapter.calls.append((class_key, page_no))
            state["page_zero_calls"] += 1
            if state["page_zero_calls"] == 1:
                return {
                    "status": 200,
                    "body": {
                        "errcode": 0,
                        "data": {"activities": next_page["activities"], "has_more": None},
                    },
                }
            return {"status": 200, "body": {"errcode": 0, "data": next_page}}
        return original_api(path)

    adapter._api = flaky_api

    report = sync.refresh(PLATFORM, ACCOUNT, ALIAS)
    assert report.status == "partial"
    assert len(adapter.calls) == 1
    assert db.counts(account_id) == {"courses": 1, "activities": 81, "tasks": 1}
    meta = _meta(db, account_id)
    for resource in ("activities", "tasks"):
        assert meta[(key, resource)]["status"] == "schema_change"
        assert meta[(key, resource)]["last_success_at"] == before[(key, resource)]["last_success_at"]

    report = sync.refresh(PLATFORM, ACCOUNT, ALIAS)
    assert report.status == "ok"
    assert db.counts(account_id) == {"courses": 1, "activities": 20, "tasks": 0}
    meta = _meta(db, account_id)
    for resource in ("activities", "tasks"):
        assert meta[(key, resource)]["last_success_at"] != before[(key, resource)]["last_success_at"]


def test_r3_platform_switch_during_restore_is_stale(db, settings):
    session = SessionManager()
    adapter = MockAdapter(PLATFORM)
    adapter.account_key = "changjiang:test-new"

    def restore(scope):
        session.switch("chaoxing", "demo-student", "演示学生（学习通）")
        return SessionResult(status="logged_in", account_key="changjiang:test-new", alias=ALIAS)

    adapter.restore_session = restore
    registry = AdapterRegistry({PLATFORM: adapter, "chaoxing": MockAdapter("chaoxing")})
    sync = SyncService(db, session, registry, configure_logger(settings.log_dir))

    report = sync.refresh(PLATFORM, ACCOUNT, ALIAS)
    assert report.status == "stale"
    assert session.current() is not None
    assert session.current().platform == "chaoxing"
    assert db.account_id(PLATFORM, "changjiang:test-new") is None


def test_r3_round_trip_during_course_fetch_is_stale(db, settings):
    session = SessionManager()
    adapter = MockAdapter(PLATFORM)

    def before_courses(scope):
        session.switch("chaoxing", "demo-student", "演示学生（学习通）")
        session.switch(PLATFORM, ACCOUNT, ALIAS)

    adapter.before_list_courses = before_courses
    registry = AdapterRegistry({PLATFORM: adapter})
    sync = SyncService(db, session, registry, configure_logger(settings.log_dir))

    report = sync.refresh(PLATFORM, ACCOUNT, ALIAS)
    assert report.status == "stale"
    assert session.current() is not None
    assert session.current().platform == PLATFORM
    account_id = db.account_id(PLATFORM, ACCOUNT)
    assert account_id is None or db.counts(account_id)["courses"] == 0


def test_r3_switch_during_task_fetch_prevents_task_commit(db, settings):
    session = SessionManager()
    adapter = MockAdapter(PLATFORM)

    def before_tasks(scope, course):
        session.switch("chaoxing", "demo-student", "演示学生（学习通）")

    adapter.before_list_tasks = before_tasks
    registry = AdapterRegistry({PLATFORM: adapter})
    sync = SyncService(db, session, registry, configure_logger(settings.log_dir))

    report = sync.refresh(PLATFORM, ACCOUNT, ALIAS)
    assert report.status == "stale"
    assert session.current() is not None
    assert session.current().platform == "chaoxing"
    account_id = db.account_id(PLATFORM, ACCOUNT)
    assert account_id is not None
    assert db.counts(account_id)["tasks"] == 0


def _make_page(services):
    page = WorkbenchPage(services)
    page._load = lambda: None
    page._update_header = lambda: None
    page._render_body = SimpleNamespace(refresh=lambda: None)
    page.refresh_button = SimpleNamespace(disable=lambda: None, enable=lambda: None)
    return page


def test_r3_ui_rejects_report_after_switch_and_round_trip():
    services = SimpleNamespace(
        accounts={
            PLATFORM: ("changjiang:test-a", "长江测试账号"),
            "chaoxing": ("demo-student", "学习通演示账号"),
        },
        session=SessionManager(),
    )
    page = WorkbenchPage(services)
    page._load = lambda: None
    page._update_header = lambda: None
    page._render_body = SimpleNamespace(refresh=lambda: None)

    old_report = SyncReport(
        status="ok",
        platform=PLATFORM,
        account_key="changjiang:test-a",
        started_at="2026-12-03T00:00:00+00:00",
        finished_at="2026-12-03T00:00:01+00:00",
        counts={"courses": 1, "activities": 1, "tasks": 0},
        data_source="real",
    )

    page._on_platform_change(SimpleNamespace(value="chaoxing"))
    assert page.platform == "chaoxing"
    assert page.account_key == "demo-student"
    assert page._refresh_token == 1
    assert page._accept_report(old_report, 0, PLATFORM) is False
    assert page.last_report is None

    page._on_platform_change(SimpleNamespace(value=PLATFORM))
    assert page.platform == PLATFORM
    assert page.account_key == "changjiang:test-a"
    assert page._refresh_token == 2
    assert page._accept_report(old_report, 0, PLATFORM) is False
    assert page.last_report is None

    current_report = SyncReport(
        status="ok",
        platform=PLATFORM,
        account_key="changjiang:test-a",
        started_at="2026-12-03T00:00:02+00:00",
        finished_at="2026-12-03T00:00:03+00:00",
        generation=services.session.current().generation,
        counts={"courses": 1, "activities": 1, "tasks": 0},
        data_source="real",
    )
    assert page._accept_report(current_report, 2, PLATFORM) is True
    assert page.last_report is current_report


def test_r3_queued_refresh_with_old_generation_is_stale(db, settings):
    session = SessionManager()
    adapter = MockAdapter(PLATFORM)
    registry = AdapterRegistry({PLATFORM: adapter, "chaoxing": MockAdapter("chaoxing")})
    sync = SyncService(db, session, registry, configure_logger(settings.log_dir))

    first_scope = session.switch(PLATFORM, ACCOUNT, ALIAS)
    session.switch("chaoxing", "demo-student", "演示学生（学习通）")

    report = sync.refresh(PLATFORM, ACCOUNT, ALIAS, first_scope.generation)
    assert report.status == "stale"
    assert session.current() is not None
    assert session.current().platform == "chaoxing"
    assert db.account_id(PLATFORM, ACCOUNT) is None


@pytest.mark.parametrize("final_platform", ["chaoxing", PLATFORM])
async def test_r3_ui_queued_refresh_is_stale_after_switch_or_round_trip(
    db, settings, monkeypatch, final_platform
):
    session = SessionManager()
    adapter = MockAdapter(PLATFORM)
    registry = AdapterRegistry({PLATFORM: adapter, "chaoxing": MockAdapter("chaoxing")})
    sync = SyncService(db, session, registry, configure_logger(settings.log_dir))
    services = SimpleNamespace(
        accounts={
            PLATFORM: ("changjiang:test-a", "长江测试账号"),
            "chaoxing": ("demo-student", "学习通演示账号"),
        },
        session=session,
        sync=sync,
    )
    page = WorkbenchPage(services)
    page._load = lambda: None
    page._update_header = lambda: None
    page._render_body = SimpleNamespace(refresh=lambda: None)
    page.refresh_button = SimpleNamespace(disable=lambda: None, enable=lambda: None)
    monkeypatch.setattr("ui.shell.ui.notify", lambda *args, **kwargs: None)
    session.switch(page.platform, page.account_key, page.alias)

    async def queued_io_bound(func, *args, **kwargs):
        page._on_platform_change(SimpleNamespace(value="chaoxing"))
        if final_platform == PLATFORM:
            page._on_platform_change(SimpleNamespace(value=PLATFORM))
        return func(*args, **kwargs)

    monkeypatch.setattr("ui.shell.run.io_bound", queued_io_bound)

    await page._refresh()

    assert page.platform == final_platform
    assert session.current() is not None
    assert session.current().platform == final_platform
    assert db.account_id(PLATFORM, "changjiang:test-a") is None
    assert page.last_report is None


def test_double_page_report_after_other_page_switch_is_rejected():
    session = SessionManager()
    services = SimpleNamespace(
        accounts={
            PLATFORM: ("changjiang:test-a", "长江测试账号"),
            "chaoxing": ("demo-student", "学习通演示账号"),
        },
        session=session,
    )
    session.switch(PLATFORM, "changjiang:test-a", "长江测试账号")
    page = _make_page(services)
    report = SyncReport(
        status="ok",
        platform=PLATFORM,
        account_key="changjiang:test-a",
        started_at="2026-12-03T00:00:00+00:00",
        finished_at="2026-12-03T00:00:01+00:00",
        counts={"courses": 3, "activities": 5, "tasks": 3},
        data_source="real",
    )
    session.switch("chaoxing", "demo-student", "学习通演示账号")
    assert page._accept_report(report, 0, PLATFORM) is False
    assert page.last_report is None


@pytest.mark.parametrize("switch_a", [True, False])
async def test_double_page_stale_request_starts_stale_and_recovers(
    db, settings, monkeypatch, switch_a
):
    session = SessionManager()
    adapter_cj = MockAdapter(PLATFORM)
    adapter_cj.account_key = "changjiang:test-a"
    adapter_cj.alias = "长江测试账号"
    registry = AdapterRegistry(
        {PLATFORM: adapter_cj, "chaoxing": MockAdapter("chaoxing")}
    )
    sync = SyncService(db, session, registry, configure_logger(settings.log_dir))
    services = SimpleNamespace(
        accounts={
            PLATFORM: ("changjiang:test-a", "长江测试账号"),
            "chaoxing": ("demo-student", "学习通演示账号"),
        },
        session=session,
        sync=sync,
    )
    session.switch(PLATFORM, "changjiang:test-a", "长江测试账号")
    page_a = _make_page(services)
    page_b = _make_page(services)
    notifications: list[str] = []
    monkeypatch.setattr(
        "ui.shell.ui.notify", lambda message, **kwargs: notifications.append(message)
    )
    calls: list[tuple] = []

    async def io_bound(func, *args, **kwargs):
        calls.append(args)
        if switch_a:
            page_a._on_platform_change(SimpleNamespace(value="chaoxing"))
        return func(*args, **kwargs)

    monkeypatch.setattr("ui.shell.run.io_bound", io_bound)
    page_b._on_platform_change(SimpleNamespace(value="chaoxing"))

    await page_a._refresh()

    assert len(calls) == 1
    assert calls[0][3] is None
    assert calls[0][4] is True
    assert page_a.platform == "chaoxing"
    assert page_a.account_key == "demo-student"
    assert page_a.last_report is None
    assert page_a._refresh_token == 1
    assert session.current() is not None
    assert session.current().platform == "chaoxing"
    assert db.account_id(PLATFORM, "changjiang:test-a") is None
    if switch_a:
        assert any("过期" in message for message in notifications)
    else:
        assert any("已同步" in message for message in notifications)

    await page_a._refresh()

    assert len(calls) == 2
    assert page_a.last_report is not None
    assert page_a.last_report.status == "ok"
    assert db.counts(db.account_id("chaoxing", "demo-student")) == {
        "courses": 2,
        "activities": 3,
        "tasks": 2,
    }
    assert db.account_id(PLATFORM, "changjiang:test-a") is None


async def test_double_page_queued_round_trip_is_stale_and_recovers(db, settings, monkeypatch):
    session = SessionManager()
    adapter_cj = MockAdapter(PLATFORM)
    adapter_cj.account_key = "changjiang:test-a"
    adapter_cj.alias = "长江测试账号"
    registry = AdapterRegistry(
        {PLATFORM: adapter_cj, "chaoxing": MockAdapter("chaoxing")}
    )
    sync = SyncService(db, session, registry, configure_logger(settings.log_dir))
    services = SimpleNamespace(
        accounts={
            PLATFORM: ("changjiang:test-a", "长江测试账号"),
            "chaoxing": ("demo-student", "学习通演示账号"),
        },
        session=session,
        sync=sync,
    )
    session.switch(PLATFORM, "changjiang:test-a", "长江测试账号")
    page_a = _make_page(services)
    page_b = _make_page(services)
    notifications: list[str] = []
    monkeypatch.setattr(
        "ui.shell.ui.notify", lambda message, **kwargs: notifications.append(message)
    )
    state = {"first": True}

    async def io_bound(func, *args, **kwargs):
        if state["first"]:
            state["first"] = False
            page_b._on_platform_change(SimpleNamespace(value="chaoxing"))
            page_b._on_platform_change(SimpleNamespace(value=PLATFORM))
        return func(*args, **kwargs)

    monkeypatch.setattr("ui.shell.run.io_bound", io_bound)

    await page_a._refresh()

    assert page_a.last_report is None
    assert page_a.platform == PLATFORM
    assert session.current() is not None
    assert session.current().platform == PLATFORM
    assert db.account_id(PLATFORM, "changjiang:test-a") is None
    assert notifications and "过期" in notifications[0]

    await page_a._refresh()

    assert page_a.last_report is not None
    assert page_a.last_report.status == "ok"
    assert db.counts(db.account_id(PLATFORM, "changjiang:test-a")) == {
        "courses": 3,
        "activities": 5,
        "tasks": 3,
    }
