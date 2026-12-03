from __future__ import annotations

import hashlib
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from platforms.base import (
    ActivityPayload,
    AdapterResult,
    CoursePayload,
    PlatformAdapter,
    Scope,
    SessionResult,
    TaskPayload,
)

BASE_URL = "https://changjiang.yuketang.cn"
COURSES_PATH = "/v2/api/web/courses/list?identity=2"
LOGS_PATH = "/v2/api/web/logs/learn/{classroom_id}?actype=-1&page={page}&offset=20&sort=-1"
SHANGHAI = timezone(timedelta(hours=8))
TYPE_LABELS = {
    4: ("homework", "作业"),
    5: ("homework", "作业/实验"),
    9: ("material", "资料/报告"),
    14: ("lesson", "课堂活动"),
    19: ("exam", "测验/考试"),
}


def _text(value: Any) -> str | None:
    if value is None:
        return None
    value = str(value).strip()
    return value or None


def _millis_to_iso(value: Any) -> str | None:
    if value in (None, "", 0, "0"):
        return None
    try:
        stamp = int(value)
        if stamp > 10_000_000_000:
            stamp = stamp / 1000
        return datetime.fromtimestamp(stamp, tz=SHANGHAI).isoformat()
    except (TypeError, ValueError, OSError):
        return None


def normalize_courses(raw: list[Any]) -> tuple[list[CoursePayload], list[str]]:
    items: list[CoursePayload] = []
    missing: list[str] = []
    for index, entry in enumerate(raw):
        if not isinstance(entry, dict):
            missing.append(f"course[{index}]")
            continue
        course = entry.get("course")
        if not isinstance(course, dict):
            missing.append(f"course[{index}].course")
            continue
        remote_id = _text(course.get("id"))
        class_key = _text(entry.get("classroom_id"))
        name = _text(course.get("name")) or _text(entry.get("name"))
        if not remote_id:
            missing.append(f"course[{index}].id")
            continue
        if not class_key:
            missing.append(f"course[{index}].classroom_id")
            continue
        if not name:
            missing.append(f"course[{index}].name")
            continue
        teacher = entry.get("teacher")
        teacher_name = _text(teacher.get("name")) if isinstance(teacher, dict) else None
        items.append(
            CoursePayload(
                remote_course_id=remote_id,
                class_key=class_key,
                name=name,
                state=_text(entry.get("name")),
                teacher=teacher_name,
            )
        )
    return items, missing


def _activity_state(entry: dict[str, Any], raw_type: int) -> str:
    if raw_type == 14:
        finished = entry.get("is_finished")
        if isinstance(finished, bool):
            return "已结束" if finished else "未结束"
        return "未知"
    if raw_type == 9:
        return "已读" if entry.get("hasRead") else "未读"
    if raw_type in (4, 5, 19):
        if entry.get("score") is not None:
            return "已完成"
        unfinished = entry.get("unfinished")
        progress = entry.get("progress")
        problem_count = entry.get("problem_count")
        if unfinished == 0 and progress is not None:
            try:
                target = max(int(problem_count or 1), 1)
                return "已完成" if int(progress) >= target else "进行中"
            except (TypeError, ValueError):
                return "进行中"
        if progress == 0:
            return "未开始"
        return "未完成"
    return f"类型{raw_type}"


def normalize_activities(
    raw: list[Any], course: CoursePayload
) -> tuple[list[ActivityPayload], list[str]]:
    items: list[ActivityPayload] = []
    missing: list[str] = []
    for index, entry in enumerate(raw):
        if not isinstance(entry, dict):
            missing.append(f"activity[{index}]")
            continue
        source_id = _text(entry.get("id"))
        title = _text(entry.get("title"))
        raw_type_value = entry.get("type")
        try:
            raw_type = int(raw_type_value)
        except (TypeError, ValueError):
            raw_type = 0
        if not source_id:
            missing.append(f"activity[{index}].id")
            continue
        if not title:
            missing.append(f"activity[{index}].title")
            continue
        if raw_type <= 0:
            missing.append(f"activity[{index}].type")
            continue
        kind, raw_label = TYPE_LABELS.get(raw_type, ("activity", f"类型{raw_type}"))
        items.append(
            ActivityPayload(
                source_kind="yuketang",
                source_id=source_id,
                kind=kind,
                title=title,
                raw_type=raw_label,
                state=_activity_state(entry, raw_type),
                starts_at=None,
                ends_at=_millis_to_iso(entry.get("deadline")),
            )
        )
    return items, missing


def normalize_tasks(
    activities: list[ActivityPayload], raw: list[Any]
) -> tuple[list[TaskPayload], list[str]]:
    items: list[TaskPayload] = []
    missing: list[str] = []
    for index, entry in enumerate(raw):
        if not isinstance(entry, dict):
            continue
        source_id = _text(entry.get("id"))
        deadline = _millis_to_iso(entry.get("deadline"))
        title = _text(entry.get("title"))
        if not source_id or not title or not deadline:
            continue
        activity = next((item for item in activities if item.source_id == source_id), None)
        state = _activity_state(entry, int(entry.get("type") or 0))
        items.append(
            TaskPayload(
                source_kind="yuketang",
                source_id=source_id,
                title=title,
                status=state,
                due_at=deadline,
                activity_source_id=source_id if activity else None,
            )
        )
    return items, missing


class YuketangAdapter(PlatformAdapter):
    """长江雨课堂只读适配器：Playwright + 专用持久化浏览器配置。"""

    platform = "changjiang_yuketang"
    data_source = "real"

    def __init__(
        self,
        profile_dir: str | Path,
        *,
        headless: bool = True,
        timeout_ms: int = 8000,
        base_url: str = BASE_URL,
        max_log_pages: int = 50,
    ) -> None:
        if max_log_pages < 1:
            raise ValueError("max_log_pages must be >= 1")
        self.profile_dir = Path(profile_dir)
        self.headless = headless
        self.timeout_ms = timeout_ms
        self.base_url = base_url.rstrip("/")
        self.max_log_pages = max_log_pages
        self._playwright = None
        self._context = None
        self._page = None
        self._courses_raw: list[Any] | None = None
        self._logs_raw: dict[str, list[Any]] = {}
        self._activity_results: dict[str, AdapterResult[ActivityPayload]] = {}

    def _ensure_page(self):
        if self._page is not None:
            return self._page
        from playwright.sync_api import sync_playwright

        self.profile_dir.mkdir(parents=True, exist_ok=True)
        self._playwright = sync_playwright().start()
        try:
            self._context = self._playwright.chromium.launch_persistent_context(
                user_data_dir=str(self.profile_dir),
                channel="msedge",
                headless=self.headless,
                viewport={"width": 1280, "height": 900},
                locale="zh-CN",
            )
            self._page = self._context.pages[0] if self._context.pages else self._context.new_page()
            self._page.goto(f"{self.base_url}/v2/web/index", wait_until="load", timeout=30000)
            self._page.wait_for_timeout(600)
        except Exception:
            self.close(None)
            raise
        return self._page

    def _api(self, path: str) -> dict[str, Any]:
        result = self._api_once(path)
        if result.get("status") != 401:
            return result
        page = self._ensure_page()
        try:
            page.goto(f"{self.base_url}/v2/web/index", wait_until="load", timeout=30000)
            page.wait_for_timeout(800)
        except Exception:
            return result
        retried = self._api_once(path)
        return retried if retried.get("status") != 0 else result

    def _api_once(self, path: str) -> dict[str, Any]:
        page = self._ensure_page()
        try:
            return page.evaluate(
                """async ({path, timeoutMs}) => {
                    const response = await fetch(path, {
                        credentials: 'include',
                        signal: AbortSignal.timeout(timeoutMs),
                    });
                    let body = null;
                    try { body = await response.json(); } catch (e) { body = null; }
                    return {status: response.status, body};
                }""",
                {"path": path, "timeoutMs": self.timeout_ms},
            )
        except Exception as exc:
            return {"status": 0, "body": None, "error": type(exc).__name__}

    def _read_identity(self) -> tuple[str, str] | None:
        page = self._ensure_page()
        try:
            identity = page.evaluate(
                """() => {
                    const profile = JSON.parse(localStorage.getItem('Report.Daily.User') || '{}');
                    return {
                        user_id: localStorage.getItem('UserID') || profile.id || '',
                        school: profile.school || '',
                    };
                }"""
            )
        except Exception:
            return None
        if not isinstance(identity, dict):
            return None
        user_id = _text(identity.get("user_id"))
        school = _text(identity.get("school"))
        if not user_id or not school:
            return None
        return user_id, school

    @staticmethod
    def _account_key(user_id: str, school: str) -> str:
        digest = hashlib.sha256(f"{user_id}|{school}".encode("utf-8")).hexdigest()[:12]
        return f"changjiang:{digest}"

    def _load_courses(self) -> AdapterResult[CoursePayload]:
        result = self._api(COURSES_PATH)
        status = result.get("status")
        body = result.get("body")
        if status == 401:
            return AdapterResult(status="login_required", error_code="cookie_has_no_session")
        if status != 200:
            return AdapterResult(status="timeout", error_code=f"http_{status or 'error'}")
        if not isinstance(body, dict) or body.get("errcode") not in (0, None):
            return AdapterResult(status="schema_change", error_code="course_list_errcode")
        data = body.get("data")
        if not isinstance(data, dict) or not isinstance(data.get("list"), list):
            return AdapterResult(status="schema_change", missing_fields=("course_list",))
        raw = data["list"]
        self._courses_raw = raw
        if not raw:
            return AdapterResult(status="empty")
        items, missing = normalize_courses(raw)
        if missing:
            return AdapterResult(status="schema_change", missing_fields=tuple(missing))
        return AdapterResult(status="complete", items=tuple(items))

    def restore_session(self, scope: Scope) -> SessionResult:
        self._courses_raw = None
        self._logs_raw.clear()
        self._activity_results.clear()
        result = self._load_courses()
        if result.status not in {"complete", "empty"}:
            if result.status == "login_required":
                return SessionResult(status="login_required", error_code=result.error_code)
            return SessionResult(status="unavailable", error_code=result.error_code or result.status)
        identity = self._read_identity()
        if identity is None:
            return SessionResult(status="unavailable", error_code="identity_unavailable")
        account_key = self._account_key(*identity)
        return SessionResult(
            status="logged_in",
            account_key=account_key,
            alias=scope.alias,
        )

    def list_courses(self, scope: Scope) -> AdapterResult[CoursePayload]:
        if self._courses_raw is None:
            return self._load_courses()
        if not self._courses_raw:
            return AdapterResult(status="empty")
        items, missing = normalize_courses(self._courses_raw)
        if missing:
            return AdapterResult(status="schema_change", missing_fields=tuple(missing))
        return AdapterResult(status="complete", items=tuple(items))

    def _remember_log_result(
        self, classroom_id: str, result: AdapterResult[ActivityPayload]
    ) -> AdapterResult[ActivityPayload]:
        """同一轮刷新内复用一份日志判定，成功和失败都不再二次读取。"""
        self._activity_results[classroom_id] = result
        return result

    def _load_logs(self, classroom_id: str) -> AdapterResult[ActivityPayload]:
        if classroom_id in self._activity_results:
            return self._activity_results[classroom_id]
        if classroom_id in self._logs_raw:
            raw = self._logs_raw[classroom_id]
        else:
            raw = []
            completed = False
            for page_no in range(self.max_log_pages):
                result = self._api(LOGS_PATH.format(classroom_id=classroom_id, page=page_no))
                status = result.get("status")
                body = result.get("body")
                if status == 401:
                    return self._remember_log_result(
                        classroom_id,
                        AdapterResult(status="login_required", error_code="cookie_has_no_session"),
                    )
                if status != 200:
                    return self._remember_log_result(
                        classroom_id,
                        AdapterResult(status="timeout", error_code=f"http_{status or 'error'}"),
                    )
                if not isinstance(body, dict) or body.get("errcode") not in (0, None):
                    return self._remember_log_result(
                        classroom_id,
                        AdapterResult(status="schema_change", error_code="logs_errcode"),
                    )
                data = body.get("data")
                if not isinstance(data, dict) or not isinstance(data.get("activities"), list):
                    return self._remember_log_result(
                        classroom_id,
                        AdapterResult(status="schema_change", missing_fields=("activities",)),
                    )
                if "has_more" not in data:
                    return self._remember_log_result(
                        classroom_id,
                        AdapterResult(status="schema_change", missing_fields=("has_more",)),
                    )
                has_more = data["has_more"]
                if not isinstance(has_more, bool):
                    return self._remember_log_result(
                        classroom_id,
                        AdapterResult(
                            status="schema_change",
                            error_code="has_more_invalid_type",
                            missing_fields=("has_more",),
                        ),
                    )
                batch = data["activities"]
                raw.extend(batch)
                if has_more is False:
                    completed = True
                    break
                if not batch:
                    return self._remember_log_result(
                        classroom_id,
                        AdapterResult(status="partial", error_code="pagination_empty_page"),
                    )
            if not completed:
                return self._remember_log_result(
                    classroom_id,
                    AdapterResult(status="partial", error_code="pagination_limit"),
                )
            deduped: list[Any] = []
            seen_ids: set[str] = set()
            for item in raw:
                if not isinstance(item, dict):
                    deduped.append(item)
                    continue
                source_id = _text(item.get("id"))
                if source_id and source_id in seen_ids:
                    continue
                if source_id:
                    seen_ids.add(source_id)
                deduped.append(item)
            raw = deduped
            self._logs_raw[classroom_id] = raw
        if not raw:
            return self._remember_log_result(classroom_id, AdapterResult(status="empty"))
        course = self._course_by_class_key(classroom_id)
        if course is None:
            return self._remember_log_result(
                classroom_id,
                AdapterResult(status="schema_change", error_code="course_not_found"),
            )
        items, missing = normalize_activities(raw, course)
        if missing:
            result = AdapterResult(status="schema_change", missing_fields=tuple(missing))
        else:
            result = AdapterResult(status="complete", items=tuple(items))
        return self._remember_log_result(classroom_id, result)

    def _course_by_class_key(self, class_key: str) -> CoursePayload | None:
        if self._courses_raw is None:
            return None
        items, _ = normalize_courses(self._courses_raw)
        return next((item for item in items if item.class_key == class_key), None)

    def list_activities(self, scope: Scope, course: CoursePayload) -> AdapterResult[ActivityPayload]:
        return self._load_logs(course.class_key)

    def list_tasks(self, scope: Scope, course: CoursePayload) -> AdapterResult[TaskPayload]:
        activities_result = self._load_logs(course.class_key)
        if activities_result.status not in {"complete", "empty"}:
            return AdapterResult(
                status=activities_result.status,
                error_code=activities_result.error_code,
                missing_fields=activities_result.missing_fields,
            )
        if activities_result.status == "empty":
            return AdapterResult(status="empty")
        activities = list(activities_result.items)
        raw = self._logs_raw.get(course.class_key, [])
        items, missing = normalize_tasks(activities, raw)
        if missing:
            return AdapterResult(status="schema_change", missing_fields=tuple(missing))
        return AdapterResult(status="complete", items=tuple(items))

    def close(self, scope: Scope | None) -> None:
        if self._context is not None:
            try:
                self._context.close()
            finally:
                self._context = None
                self._page = None
        if self._playwright is not None:
            try:
                self._playwright.stop()
            finally:
                self._playwright = None
        self._courses_raw = None
        self._logs_raw.clear()
        self._activity_results.clear()
