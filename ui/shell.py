from __future__ import annotations

import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

from nicegui import run, ui

from core.config import PLATFORM_LABELS, Settings
from core.db import Database
from services.session import SessionManager
from services.sync import SyncReport, SyncService
from ui.courses import format_time, render_all_tasks, render_course_detail, render_course_list
from ui.theme import STYLE


@dataclass
class AppServices:
    settings: Settings
    db: Database
    session: SessionManager
    sync: SyncService
    accounts: dict[str, tuple[str, str]]

    def db_for(self, platform: str) -> Database:
        return self.sync.db_for(platform)


class WorkbenchPage:
    def __init__(self, services: AppServices) -> None:
        self.services = services
        self.platform = "changjiang_yuketang"
        self.account_keys = dict(services.accounts)
        self.account_key, self.alias = self.account_keys[self.platform]
        self.account_id: int | None = None
        self.courses: list[dict] = []
        self.selected: tuple[str, str] | None = None
        self.last_report: SyncReport | None = None
        self._refresh_token = 0
        self.platform_select: ui.select | None = None
        self._syncing_select = False
        self.search_text = ""
        self.course_list_box: ui.column | None = None

    def build(self) -> None:
        self.services.session.switch(self.platform, self.account_key, self.alias)
        self._load()
        ui.add_head_html(f"<style>{STYLE}</style>")

        with ui.element("div").classes("cw-shell"):
            self._build_sidebar()
            with ui.element("main").classes("cw-main"):
                self._build_topbar()
                self.body = ui.column().classes("w-full gap-0")
                self._update_header()
                self._render_body()
                self._build_footer()

    def _build_sidebar(self) -> None:
        with ui.element("aside").classes("cw-sidebar"):
            with ui.element("div").classes("cw-sidebar-inner"):
                with ui.element("div").classes("cw-brand"):
                    ui.label("课").classes("cw-logo")
                    with ui.element("div").classes("min-w-0"):
                        ui.label("自用课程工作台").classes("cw-brand-title")
                        ui.label("雨课堂 · 只读").classes("cw-brand-sub")

                ui.label("平台").classes("cw-field-label")
                self.platform_select = (
                    ui.select(
                        options=PLATFORM_LABELS,
                        value=self.platform,
                        on_change=self._on_platform_change,
                    )
                    .props("outlined dense")
                    .classes("w-full")
                )
                self.platform_select.mark("platform")
                self.account_label = ui.label("").classes("cw-account")

                ui.label("课程").classes("cw-field-label")
                ui.input(placeholder="搜索课程", on_change=self._on_search).props(
                    "outlined dense clearable"
                ).classes("w-full")
                self.course_list_box = ui.column().classes("cw-course-list")

                ui.label("只读：不签到、不答题、不提交。").classes("text-xs text-grey-6")

    def _build_topbar(self) -> None:
        with ui.element("header").classes("cw-topbar"):
            with ui.element("div").classes("min-w-0"):
                ui.label("课程总览").classes("cw-page-title")
                self.page_subtitle = ui.label("").classes("cw-page-sub")
            with ui.element("div").classes("cw-top-actions"):
                self.source_label = ui.label("尚未刷新").classes(
                    "cw-source cw-source--muted"
                )
                self.time_label = ui.label("").classes("cw-time")
                if self.services.settings.yuketang_real:
                    self.login_button = ui.button(
                        "登录", icon="login", on_click=self._open_login
                    ).props("flat no-caps").classes("cw-btn")
                    self.login_button.mark("login")
                self.refresh_button = ui.button(
                    "刷新", icon="refresh", on_click=self._refresh
                ).props("unelevated no-caps").classes("cw-btn")
                self.refresh_button.mark("refresh")

    def _build_footer(self) -> None:
        with ui.element("div").classes("cw-footer"):
            with ui.expansion("关于与数据目录", icon="info").classes("w-full"):
                with ui.column().classes("p-3 gap-1"):
                    ui.label(f"数据库：{self.services.settings.db_path}").classes(
                        "text-xs text-grey-7"
                    )
                    ui.label(f"日志目录：{self.services.settings.log_dir}").classes(
                        "text-xs text-grey-7"
                    )
                    ui.label(
                        "长江雨课堂使用本机专用持久化浏览器配置只读取数；"
                        "学习通仍为演示数据。仅监听回环地址。"
                    ).classes("text-xs text-grey-7")

    def _load(self) -> None:
        db = self.services.db_for(self.platform)
        self.account_id = db.account_id(self.platform, self.account_key)
        self.courses = db.list_courses(self.platform, self.account_key) if self.account_id else []
        if self.selected not in {
            (item["remote_course_id"], item["class_key"]) for item in self.courses
        }:
            self.selected = (
                (self.courses[0]["remote_course_id"], self.courses[0]["class_key"])
                if self.courses
                else None
            )

    def _update_header(self) -> None:
        db = self.services.db_for(self.platform)
        account_id = db.account_id(self.platform, self.account_key)
        counts = db.counts(account_id)
        last_success = db.last_success_at(account_id)
        self.account_label.set_text(f"{PLATFORM_LABELS[self.platform]} · {self.alias}")
        self.page_subtitle.set_text(f"{PLATFORM_LABELS[self.platform]} · 只读模式")
        if self.last_report and self.last_report.status == "ok":
            tone = "ok" if self.last_report.source_label == "真实只读" else "info"
            self._set_source(self.last_report.source_label, tone)
        elif counts["courses"]:
            cached_source = (
                "真实只读"
                if self.platform == "changjiang_yuketang" and self.services.settings.yuketang_real
                else "演示数据"
            )
            self._set_source(f"缓存（{cached_source}）", "warn")
        else:
            self._set_source("尚未刷新", "muted")
        self.time_label.set_text(
            f"上次成功 · {format_time(last_success)}" if last_success else "上次成功 · 无"
        )

    def _set_source(self, text: str, tone: str) -> None:
        self.source_label.set_text(text)
        self.source_label.classes(
            remove="cw-source--ok cw-source--warn cw-source--muted cw-source--info cw-source--error"
        )
        self.source_label.classes(add=f"cw-source--{tone}")

    def _metric(self, label: str, value: str | int, hint: str, small: bool = False) -> None:
        with ui.element("div").classes("cw-metric"):
            ui.label(label).classes("cw-metric-label")
            value_class = "cw-metric-value" + (" cw-metric-value--sm" if small else "")
            ui.label(str(value)).classes(value_class)
            ui.label(hint).classes("cw-metric-hint")

    def _refresh_course_list(self) -> None:
        box = self.course_list_box
        if box is None:
            return
        box.clear()
        with box:
            render_course_list(self.courses, self.selected, self._select_course, self.search_text)

    def _on_search(self, event) -> None:
        self.search_text = (event.value or "").strip()
        self._refresh_course_list()

    @ui.refreshable
    def _render_body(self) -> None:
        self._refresh_course_list()
        db = self.services.db_for(self.platform)
        counts = db.counts(self.account_id)
        last_success = db.last_success_at(self.account_id)
        open_tasks = sum(int(item.get("open_task_count") or 0) for item in self.courses)
        with ui.element("div").classes("cw-metrics"):
            self._metric("课程", counts["courses"], "全部课程与班次")
            self._metric("活动", counts["activities"], "课堂、作业与资料")
            self._metric("待办", open_tasks, "未完成事项")
            self._metric("上次成功", format_time(last_success, "—"), "本地缓存时间", small=True)

        task_rows = []
        for item in self.courses:
            for task in db.list_tasks(int(item["id"])):
                task_rows.append(
                    {
                        "id": task["id"],
                        "course": item["name"],
                        "title": task["title"],
                        "status": task.get("status") or "未知",
                        "due": format_time(task.get("due_at"), short=True),
                    }
                )
        task_rows.sort(
            key=lambda row: (
                row["status"] in {"已完成", "已结束", "已读"},
                row["due"] in {"平台未提供", ""},
                row["due"],
            )
        )

        with ui.element("div").classes("cw-grid"):
            with ui.element("section").classes("cw-panel cw-detail"):
                if not self.courses:
                    with ui.element("div").classes("cw-empty"):
                        ui.icon("school").classes("cw-empty-icon")
                        ui.label("还没有课程数据").classes("cw-empty-title")
                        ui.label(
                            "点击右上角“刷新”读取课程；若提示需要登录，先运行登录脚本。"
                        ).classes("cw-empty-hint")
                else:
                    course = None
                    if self.selected:
                        course = db.course_detail(
                            self.platform,
                            self.account_key,
                            self.selected[0],
                            self.selected[1],
                        )
                    if course:
                        course_id = int(course["id"])
                        render_course_detail(
                            course,
                            db.list_activities(course_id),
                            db.list_tasks(course_id),
                        )
                    else:
                        with ui.element("div").classes("cw-empty"):
                            ui.icon("touch_app").classes("cw-empty-icon")
                            ui.label("请选择一门课程").classes("cw-empty-title")
                            ui.label("从左侧课程列表选择要查看的班次。").classes("cw-empty-hint")

            with ui.element("aside").classes("cw-panel cw-todo"):
                render_all_tasks(task_rows)

    def _select_course(self, key: tuple[str, str]) -> None:
        self.selected = key
        self._render_body.refresh()

    def _on_platform_change(self, event) -> None:
        if self._syncing_select:
            return
        value = event.value
        if value not in PLATFORM_LABELS or value == self.platform:
            return
        self._refresh_token += 1
        self.platform = value
        self.account_key, self.alias = self.account_keys[value]
        self.services.session.switch(value, self.account_key, self.alias)
        self.last_report = None
        self.selected = None
        self._load()
        self._update_header()
        self._render_body.refresh()

    def _open_login(self) -> None:
        script = Path(__file__).resolve().parents[1] / "tools" / "yuketang_login.py"
        if not script.exists():
            ui.notify("找不到登录脚本。", type="negative")
            return
        subprocess.Popen(
            [sys.executable, str(script), "--timeout", "600"],
            cwd=str(script.parent.parent),
        )
        ui.notify("已打开专用登录窗口，完成登录后回来点“刷新”。", type="info")

    def _sync_platform_select(self) -> None:
        select = self.platform_select
        if select is None or select.value == self.platform:
            return
        self._syncing_select = True
        try:
            select.set_value(self.platform)
        finally:
            self._syncing_select = False

    def _accept_report(
        self, report: SyncReport, request_token: int, request_platform: str
    ) -> bool:
        if request_token != self._refresh_token or self.platform != request_platform:
            return False
        active = self.services.session.current()
        if active is None:
            return False
        if active.platform != request_platform:
            return False
        if report.account_key and active.account_key != report.account_key:
            return False
        if report.generation is None or report.generation != active.generation:
            return False
        if report.status == "stale":
            return False
        self.last_report = report
        if report.account_key:
            self.account_key = report.account_key
            self.alias = active.alias
            self.account_keys[self.platform] = (report.account_key, self.alias)
        self._load()
        self._update_header()
        self._render_body.refresh()
        return True

    def _request_generation(self) -> int | None:
        active = self.services.session.current()
        if (
            active
            and active.platform == self.platform
            and active.account_key == self.account_key
        ):
            return active.generation
        return None

    def _align_to_active_session(self) -> bool:
        active = self.services.session.current()
        if active is None:
            self.services.session.switch(self.platform, self.account_key, self.alias)
            return True
        if active.platform == self.platform and active.account_key == self.account_key:
            return True
        self._refresh_token += 1
        self.platform = active.platform
        self.account_key = active.account_key
        self.alias = active.alias
        self.account_keys[self.platform] = (active.account_key, active.alias)
        self._sync_platform_select()
        self.last_report = None
        self.selected = None
        self._load()
        self._update_header()
        self._render_body.refresh()
        ui.notify("当前平台已由其他页面切换，页面已同步到当前平台，请再次刷新。", type="warning")
        return False

    async def _refresh(self) -> None:
        self.refresh_button.disable()
        try:
            request_token = self._refresh_token
            request_platform = self.platform
            request_account = self.account_key
            request_alias = self.alias
            request_generation = self._request_generation()
            report = await run.io_bound(
                self.services.sync.refresh,
                request_platform,
                request_account,
                request_alias,
                request_generation,
                True,
            )
            if not self._accept_report(report, request_token, request_platform):
                if report.status == "stale":
                    if self._align_to_active_session():
                        ui.notify(report.message, type="warning")
                    return
                if report.status == "busy":
                    if request_token == self._refresh_token and self.platform == request_platform:
                        ui.notify(report.message, type="warning")
                    return
                if request_token != self._refresh_token or self.platform != request_platform:
                    return
                if not self._align_to_active_session():
                    return
                ui.notify("刷新结果已过期，未回填页面；已保留现有数据。", type="warning")
                return
            if report.status == "ok":
                ui.notify(report.message, type="positive")
            elif report.status == "busy":
                ui.notify(report.message, type="warning")
            else:
                ui.notify(report.message, type="negative")
        finally:
            self.refresh_button.enable()


def create_page(services: AppServices) -> None:
    @ui.page("/")
    def index() -> None:
        WorkbenchPage(services).build()
