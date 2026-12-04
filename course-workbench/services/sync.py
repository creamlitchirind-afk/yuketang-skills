from __future__ import annotations

import logging
import threading
from dataclasses import dataclass, field
from datetime import datetime, timezone

from core.db import Database, course_key
from core.logger import log_event
from platforms.base import OK_STATUSES, AdapterResult, PlatformAdapter, Scope
from platforms.registry import AdapterRegistry
from services.normalize import validate_activities, validate_courses, validate_tasks
from services.session import SessionManager


def utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass(frozen=True)
class SyncIssue:
    resource: str
    course_key: str
    status: str
    error_code: str | None


@dataclass
class SyncReport:
    status: str
    platform: str
    account_key: str
    started_at: str
    finished_at: str
    generation: int | None = None
    counts: dict[str, int] = field(default_factory=lambda: {"courses": 0, "activities": 0, "tasks": 0})
    last_success_at: str | None = None
    issues: list[SyncIssue] = field(default_factory=list)
    message: str = ""
    data_source: str = "mock"

    @property
    def has_issues(self) -> bool:
        return bool(self.issues)

    @property
    def source_label(self) -> str:
        if self.counts["courses"] == 0:
            return "无数据"
        if self.status == "ok":
            return "真实只读" if self.data_source == "real" else "演示数据"
        return "缓存（上次成功）"


class SyncService:
    def __init__(
        self,
        db: Database,
        session: SessionManager,
        registry: AdapterRegistry,
        logger: logging.Logger,
        demo_db: Database | None = None,
    ) -> None:
        self.db = db
        self.demo_db = demo_db or db
        self.session = session
        self.registry = registry
        self.logger = logger
        self._refresh_lock = threading.Lock()
        self._refreshing = False

    def db_for(self, platform: str) -> Database:
        try:
            source = getattr(self.registry.get(platform), "data_source", "mock")
        except ValueError:
            source = "mock"
        return self.db if source == "real" else self.demo_db

    def refresh(
        self,
        platform: str,
        account_key: str,
        alias: str,
        expected_generation: int | None = None,
        require_current_generation: bool = False,
    ) -> SyncReport:
        attempt_at = utcnow()
        request_scope = Scope(
            platform=platform,
            account_key=account_key,
            generation=expected_generation if expected_generation is not None else -1,
            alias=alias,
        )
        if require_current_generation and expected_generation is None:
            return self._stale_report(request_scope, attempt_at)
        if expected_generation is not None and not self.session.is_current(request_scope):
            return self._stale_report(request_scope, attempt_at)
        if not self._begin():
            return SyncReport(
                status="busy",
                platform=platform,
                account_key=account_key,
                started_at=attempt_at,
                finished_at=utcnow(),
                generation=expected_generation,
                message="已有刷新在进行，请稍后再试。",
            )
        scope: Scope | None = None
        account_id: int | None = None
        issues: list[SyncIssue] = []
        adapter = None
        db = self.db
        try:
            adapter = self.registry.get(platform)
            db = self.db_for(platform)
            if expected_generation is None:
                scope = self.session.ensure(platform, account_key, alias)
            else:
                scope = self.session.ensure_if_current(
                    platform, account_key, alias, expected_generation
                )
                if scope is None:
                    return self._stale_report(request_scope, attempt_at)
            if not self._current(scope):
                return self._stale_report(scope, attempt_at)
            session_result = adapter.restore_session(scope)
            if not self._current(scope):
                return self._stale_report(scope, attempt_at)
            if session_result.status == "logged_in" and session_result.account_key:
                if session_result.account_key != scope.account_key:
                    alias = session_result.alias or alias
                    account_key = session_result.account_key
                    scope = self.session.switch(platform, account_key, alias)
            if not self._current(scope):
                return self._stale_report(scope, attempt_at)
            login_status = "logged_in" if session_result.status == "logged_in" else "login_required"
            account_id = db.ensure_account(
                platform,
                account_key,
                alias,
                session_ref="mock" if login_status == "logged_in" else None,
                login_status=login_status,
                seen_at=attempt_at,
            )
            if session_result.status != "logged_in":
                self._record_failure(db, account_id, "", "courses", "login_required", attempt_at, "login_required")
                log_event(self.logger, "refresh", platform=platform, resource="courses", status="login_required")
                return self._report(db, scope, account_id, attempt_at, "login_required", issues, "需要重新登录。")

            courses_result = adapter.list_courses(scope)
            if not self._current(scope):
                return self._stale_report(scope, attempt_at)
            courses_ok, courses_error = self._validate_result(
                courses_result, validate_courses, "courses"
            )
            if courses_ok is None:
                self._record_failure(db, account_id, "", "courses", courses_result.status, attempt_at, courses_error)
                issues.append(SyncIssue("courses", "", courses_result.status, courses_error))
                log_event(
                    self.logger,
                    "refresh",
                    platform=platform,
                    resource="courses",
                    status=courses_result.status,
                    error_code=courses_error,
                )
                return self._report(db, scope, account_id, attempt_at, "failed", issues, "课程清单刷新失败，已保留上次数据。")

            if not self._current(scope):
                return self._stale_report(scope, attempt_at)
            db.replace_courses(account_id, courses_ok, attempt_at)
            self._record_success(db, account_id, "", "courses", attempt_at)
            log_event(self.logger, "refresh", platform=platform, resource="courses", status="ok", count=len(courses_ok))

            for course in courses_ok:
                if not self._current(scope):
                    return self._stale_report(scope, attempt_at)
                key = course_key(course.remote_course_id, course.class_key)
                course_id = db.course_id(account_id, course.remote_course_id, course.class_key)
                if course_id is None:
                    issues.append(SyncIssue("course", key, "schema_change", "课程行未落库"))
                    continue
                self._refresh_partition(
                    db,
                    scope,
                    adapter,
                    account_id,
                    course_id,
                    key,
                    "activities",
                    adapter.list_activities(scope, course),
                    validate_activities,
                    attempt_at,
                    issues,
                )
                if not self._current(scope):
                    return self._stale_report(scope, attempt_at)
                self._refresh_partition(
                    db,
                    scope,
                    adapter,
                    account_id,
                    course_id,
                    key,
                    "tasks",
                    adapter.list_tasks(scope, course),
                    validate_tasks,
                    attempt_at,
                    issues,
                )
                if not self._current(scope):
                    return self._stale_report(scope, attempt_at)

            if not self._current(scope):
                return self._stale_report(scope, attempt_at)
            status = "partial" if issues else "ok"
            message = "部分分区刷新失败，已保留上次成功数据。" if issues else "刷新完成。"
            return self._report(db, scope, account_id, attempt_at, status, issues, message)
        except Exception as exc:  # 适配器或存储异常都不能把旧数据清掉
            if account_id is None and scope is not None:
                try:
                    account_id = db.ensure_account(
                        scope.platform,
                        scope.account_key,
                        scope.alias,
                        session_ref=None,
                        login_status="error",
                        seen_at=attempt_at,
                    )
                except Exception:
                    account_id = None
            if account_id is not None:
                self._record_failure(db, account_id, "", "courses", "internal_error", attempt_at, type(exc).__name__)
            log_event(
                self.logger,
                "refresh",
                platform=scope.platform if scope else platform,
                resource="courses",
                status="internal_error",
                error_code=type(exc).__name__,
            )
            if scope is None:
                scope = Scope(platform=platform, account_key=account_key, generation=-1, alias=alias)
            return self._report(db, scope, account_id, attempt_at, "failed", issues, "刷新异常，已保留上次数据。")
        finally:
            if adapter is not None:
                try:
                    adapter.close(scope)
                except Exception as exc:
                    log_event(
                        self.logger,
                        "refresh",
                        platform=scope.platform if scope else platform,
                        status="close_error",
                        error_code=type(exc).__name__,
                    )
            self._end()

    def _refresh_partition(
        self,
        db: Database,
        scope: Scope,
        adapter: PlatformAdapter,
        account_id: int,
        course_id: int,
        key: str,
        resource: str,
        result: AdapterResult,
        validator,
        attempt_at: str,
        issues: list[SyncIssue],
    ) -> None:
        if not self._current(scope):
            return
        ok, error_code = self._validate_result(result, validator, resource)
        if ok is None:
            self._record_failure(db, account_id, key, resource, result.status, attempt_at, error_code)
            issues.append(SyncIssue(resource, key, result.status, error_code))
            log_event(
                self.logger,
                "refresh",
                resource=resource,
                status=result.status,
                error_code=error_code,
            )
            return
        if resource == "activities":
            if not self._current(scope):
                return
            db.replace_activities(course_id, ok, attempt_at)
        else:
            if not self._current(scope):
                return
            db.replace_tasks(course_id, ok, attempt_at)
        self._record_success(db, account_id, key, resource, attempt_at)
        log_event(self.logger, "refresh", resource=resource, status="ok", count=len(ok))

    @staticmethod
    def _validate_result(result: AdapterResult, validator, resource: str):
        if result.status not in OK_STATUSES:
            return None, result.error_code or result.status
        if result.status == "empty" and result.items:
            return None, "empty_with_items"
        items, missing = validator(list(result.items))
        if missing:
            return None, f"missing_{resource}:{','.join(missing)}"
        return items, None

    def _current(self, scope: Scope) -> bool:
        return self.session.is_current(scope)

    def _stale_report(self, scope: Scope, attempt_at: str) -> SyncReport:
        log_event(
            self.logger,
            "refresh",
            platform=scope.platform,
            status="stale",
            generation=scope.generation,
        )
        counts = {"courses": 0, "activities": 0, "tasks": 0}
        return SyncReport(
            status="stale",
            platform=scope.platform,
            account_key=scope.account_key,
            started_at=attempt_at,
            finished_at=utcnow(),
            generation=scope.generation if scope.generation >= 0 else None,
            counts=counts,
            message="刷新结果已过期，未写入任何数据。",
            data_source=self._source(scope),
        )

    def _source(self, scope: Scope) -> str:
        try:
            return getattr(self.registry.get(scope.platform), "data_source", "mock")
        except ValueError:
            return "mock"

    def _report(
        self,
        db: Database,
        scope: Scope,
        account_id: int | None,
        attempt_at: str,
        status: str,
        issues: list[SyncIssue],
        message: str,
    ) -> SyncReport:
        counts = db.counts(account_id)
        last_success = db.last_success_at(account_id)
        return SyncReport(
            status=status,
            platform=scope.platform,
            account_key=scope.account_key,
            started_at=attempt_at,
            finished_at=utcnow(),
            generation=scope.generation if scope.generation >= 0 else None,
            counts=counts,
            last_success_at=last_success,
            issues=issues,
            message=message,
            data_source=self._source(scope),
        )

    def _record_failure(
        self,
        db: Database,
        account_id: int,
        key: str,
        resource: str,
        status: str,
        attempt_at: str,
        error_code: str | None,
    ) -> None:
        db.record_sync(account_id, key, resource, status, attempt_at, None, error_code)

    def _record_success(
        self, db: Database, account_id: int, key: str, resource: str, attempt_at: str
    ) -> None:
        db.record_sync(account_id, key, resource, "ok", attempt_at, attempt_at, None)

    def _begin(self) -> bool:
        with self._refresh_lock:
            if self._refreshing:
                return False
            self._refreshing = True
            return True

    def _end(self) -> None:
        with self._refresh_lock:
            self._refreshing = False
