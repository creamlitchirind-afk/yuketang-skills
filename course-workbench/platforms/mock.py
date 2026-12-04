from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from platforms.base import (
    ActivityPayload,
    AdapterResult,
    AdapterStatus,
    CoursePayload,
    PlatformAdapter,
    Scope,
    SessionResult,
    TaskPayload,
)


@dataclass(frozen=True)
class MockCourse:
    course: CoursePayload
    activities: tuple[ActivityPayload, ...]
    tasks: tuple[TaskPayload, ...]


def _activity(
    source_id: str,
    kind: str,
    title: str,
    state: str,
    starts_at: str | None = None,
    ends_at: str | None = None,
    raw_type: str | None = None,
) -> ActivityPayload:
    return ActivityPayload(
        source_kind=kind,
        source_id=source_id,
        kind=kind,
        title=title,
        raw_type=raw_type or kind,
        state=state,
        starts_at=starts_at,
        ends_at=ends_at,
    )


def _task(
    source_id: str,
    title: str,
    status: str,
    due_at: str | None = None,
    source_kind: str = "homework",
    activity_source_id: str | None = None,
) -> TaskPayload:
    return TaskPayload(
        source_kind=source_kind,
        source_id=source_id,
        title=title,
        status=status,
        due_at=due_at,
        activity_source_id=activity_source_id,
    )


def _changjiang_courses() -> tuple[MockCourse, ...]:
    return (
        MockCourse(
            course=CoursePayload(
                remote_course_id="CJ-101",
                class_key="2024-A",
                name="数据结构与算法",
                state="进行中",
                teacher="陈老师",
            ),
            activities=(
                _activity(
                    "ACT-CJ101-01",
                    "lesson",
                    "第 3 章 树与二叉树",
                    "进行中",
                    "2026-12-01T08:00:00+08:00",
                    "2026-12-01T09:40:00+08:00",
                ),
                _activity(
                    "ACT-CJ101-02",
                    "homework",
                    "二叉树作业",
                    "未完成",
                    ends_at="2026-12-10T23:59:00+08:00",
                    raw_type="homework",
                ),
            ),
            tasks=(
                _task(
                    "TASK-CJ101-01",
                    "二叉树作业",
                    "未完成",
                    "2026-12-10T23:59:00+08:00",
                    activity_source_id="ACT-CJ101-02",
                ),
            ),
        ),
        MockCourse(
            course=CoursePayload(
                remote_course_id="CJ-102",
                class_key="2024-B",
                name="操作系统",
                state="进行中",
                teacher="李老师",
            ),
            activities=(
                _activity(
                    "ACT-CJ102-01",
                    "lesson",
                    "进程调度与死锁",
                    "进行中",
                    "2026-12-02T10:00:00+08:00",
                    "2026-12-02T11:40:00+08:00",
                ),
                _activity(
                    "ACT-CJ102-02",
                    "experiment",
                    "实验二：进程同步",
                    "未开始",
                    starts_at="2026-12-08T14:00:00+08:00",
                    ends_at="2026-12-08T16:00:00+08:00",
                ),
            ),
            tasks=(
                _task("TASK-CJ102-01", "实验报告", "未完成", "2026-12-15T23:59:00+08:00"),
                _task(
                    "TASK-CJ102-02",
                    "章节测验",
                    "已完成",
                    "2026-12-05T23:59:00+08:00",
                    source_kind="quiz",
                ),
            ),
        ),
        MockCourse(
            course=CoursePayload(
                remote_course_id="CJ-103",
                class_key="2024-C",
                name="计算机网络",
                state="进行中",
                teacher="王老师",
            ),
            activities=(
                _activity(
                    "ACT-CJ103-01",
                    "lesson",
                    "TCP 三次握手",
                    "已结束",
                    "2026-11-30T08:00:00+08:00",
                    "2026-11-30T09:40:00+08:00",
                ),
            ),
            tasks=(),
        ),
    )


def _chaoxing_courses() -> tuple[MockCourse, ...]:
    return (
        MockCourse(
            course=CoursePayload(
                remote_course_id="CJ-101",
                class_key="XT-2024-01",
                name="【学习通演示】马克思主义基本原理",
                state="进行中",
                teacher="赵老师",
            ),
            activities=(
                _activity(
                    "XT-ACT-01",
                    "lesson",
                    "专题一：物质与意识",
                    "进行中",
                    "2026-12-02T14:00:00+08:00",
                    None,
                ),
                _activity(
                    "XT-ACT-02",
                    "homework",
                    "第一章思考题",
                    "未完成",
                    ends_at="2026-12-12T23:59:00+08:00",
                    raw_type="homework",
                ),
            ),
            tasks=(
                _task(
                    "XT-TASK-01",
                    "第一章思考题",
                    "未完成",
                    "2026-12-12T23:59:00+08:00",
                    activity_source_id="XT-ACT-02",
                ),
            ),
        ),
        MockCourse(
            course=CoursePayload(
                remote_course_id="XT-102",
                class_key="XT-2024-02",
                name="【学习通演示】医学信息学",
                state="进行中",
                teacher="孙老师",
            ),
            activities=(
                _activity(
                    "XT-ACT-11",
                    "lesson",
                    "医院信息系统概览",
                    "未开始",
                    "2026-12-09T08:00:00+08:00",
                    "2026-12-09T09:40:00+08:00",
                ),
            ),
            tasks=(
                _task("XT-TASK-11", "课程小论文", "未完成", None, source_kind="assignment"),
            ),
        ),
    )


class MockAdapter(PlatformAdapter):
    """P0 合成适配器。所有数据均为虚拟样本，不连接平台。"""

    data_source = "mock"

    def __init__(self, platform: str) -> None:
        if platform not in ("changjiang_yuketang", "chaoxing"):
            raise ValueError(f"未知平台：{platform}")
        self.platform = platform
        if platform == "changjiang_yuketang":
            self.account_key = "demo-student"
            self.alias = "演示学生（长江）"
            self._courses = _changjiang_courses()
        else:
            self.account_key = "demo-student"
            self.alias = "演示学生（学习通）"
            self._courses = _chaoxing_courses()
        self.session_status: AdapterStatus = "complete"
        self.course_failure: AdapterStatus | None = None
        self.activity_failures: dict[str, AdapterStatus] = {}
        self.task_failures: dict[str, AdapterStatus] = {}
        self.before_list_courses: Callable[[Scope], Any] | None = None
        self.before_list_activities: Callable[[Scope, CoursePayload], Any] | None = None
        self.before_list_tasks: Callable[[Scope, CoursePayload], Any] | None = None
        self.extra_course_fields: dict[str, Any] = {}

    def _by_remote_id(self, remote_course_id: str) -> MockCourse | None:
        for item in self._courses:
            if item.course.remote_course_id == remote_course_id:
                return item
        return None

    def restore_session(self, scope: Scope) -> SessionResult:
        if self.session_status in {"login_required", "timeout", "schema_change", "unsupported", "partial"}:
            return SessionResult(status="login_required", error_code="mock_session_required")
        return SessionResult(status="logged_in", account_key=self.account_key, alias=self.alias)

    def list_courses(self, scope: Scope) -> AdapterResult[CoursePayload]:
        if self.before_list_courses:
            self.before_list_courses(scope)
        if self.course_failure:
            return AdapterResult(status=self.course_failure, error_code=f"mock_{self.course_failure}")
        return AdapterResult(status="complete", items=tuple(item.course for item in self._courses))

    def list_activities(self, scope: Scope, course: CoursePayload) -> AdapterResult[ActivityPayload]:
        if self.before_list_activities:
            self.before_list_activities(scope, course)
        failure = self.activity_failures.get(course.remote_course_id)
        if failure:
            return AdapterResult(status=failure, error_code=f"mock_{failure}")
        item = self._by_remote_id(course.remote_course_id)
        if item is None:
            return AdapterResult(status="schema_change", missing_fields=("course",))
        return AdapterResult(status="complete", items=item.activities)

    def list_tasks(self, scope: Scope, course: CoursePayload) -> AdapterResult[TaskPayload]:
        if self.before_list_tasks:
            self.before_list_tasks(scope, course)
        failure = self.task_failures.get(course.remote_course_id)
        if failure:
            return AdapterResult(status=failure, error_code=f"mock_{failure}")
        item = self._by_remote_id(course.remote_course_id)
        if item is None:
            return AdapterResult(status="schema_change", missing_fields=("course",))
        return AdapterResult(status="complete", items=item.tasks)


def build_mock_adapters() -> dict[str, PlatformAdapter]:
    return {
        "changjiang_yuketang": MockAdapter("changjiang_yuketang"),
        "chaoxing": MockAdapter("chaoxing"),
    }
