from __future__ import annotations

from datetime import datetime
from typing import Any

from nicegui import ui

from ui.theme import state_tone


def format_time(value: str | None, label: str = "平台未提供", short: bool = False) -> str:
    if not value:
        return label
    try:
        parsed = datetime.fromisoformat(value)
        if parsed.tzinfo is None:
            return parsed.strftime("%m-%d %H:%M" if short else "%Y-%m-%d %H:%M")
        parsed = parsed.astimezone()
        return parsed.strftime("%m-%d %H:%M" if short else "%Y-%m-%d %H:%M")
    except ValueError:
        return value


def activity_rows(activities: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [
        {
            "id": item["id"],
            "title": item["title"],
            "kind": item.get("raw_type") or item.get("kind") or "未知",
            "state": item.get("state") or "未知",
            "time": (
                f"{format_time(item.get('starts_at'), '未提供', short=True)} → "
                f"{format_time(item.get('ends_at'), '未提供', short=True)}"
            ),
        }
        for item in activities
    ]


def task_rows(tasks: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [
        {
            "id": item["id"],
            "title": item["title"],
            "status": item.get("status") or "未知",
            "due": format_time(item.get("due_at"), short=True),
        }
        for item in tasks
    ]


def render_course_list(
    courses: list[dict[str, Any]],
    selected: tuple[str, str] | None,
    on_select,
    search_text: str = "",
) -> None:
    if not courses:
        with ui.element("div").classes("cw-empty"):
            ui.icon("inbox").classes("cw-empty-icon")
            ui.label("暂无课程").classes("cw-empty-title")
            ui.label("请先刷新，或检查当前账号是否已登录。").classes("cw-empty-hint")
        return

    query = search_text.strip().lower()
    visible = [
        course
        for course in courses
        if not query
        or query in (course.get("name") or "").lower()
        or query in (course.get("teacher") or "").lower()
    ]
    if not visible:
        with ui.element("div").classes("cw-empty"):
            ui.icon("search_off").classes("cw-empty-icon")
            ui.label("没有匹配的课程").classes("cw-empty-title")
            ui.label("换个关键词试试。").classes("cw-empty-hint")
        return

    for course in visible:
        key = (course["remote_course_id"], course["class_key"])
        active = key == selected
        classes = "cw-course-item" + (" is-active" if active else "")
        with ui.element("div").classes(classes) as item:
            with ui.element("div").classes("cw-course-main"):
                ui.label(course["name"]).classes("cw-course-name")
                ui.label(
                    f"{course.get('teacher') or '教师未知'} · {course.get('activity_count', 0)} 活动 · "
                    f"班次 {course['class_key']}"
                ).classes("cw-course-meta")
            count = int(course.get("open_task_count") or 0)
            pill_class = "cw-count-pill" + (" is-hot" if count else "")
            ui.label(str(count)).classes(pill_class).tooltip("未完成待办")
        item.on("click", lambda _event, key=key: on_select(key))


def _empty_section(title: str, hint: str) -> None:
    with ui.element("div").classes("cw-empty"):
        ui.icon("inbox").classes("cw-empty-icon")
        ui.label(title).classes("cw-empty-title")
        ui.label(hint).classes("cw-empty-hint")


def render_course_detail(
    course: dict[str, Any],
    activities: list[dict[str, Any]],
    tasks: list[dict[str, Any]],
) -> None:
    with ui.element("div").classes("cw-panel-head"):
        with ui.element("div").classes("min-w-0"):
            ui.label(course["name"]).classes("cw-course-title")
            ui.label(
                f"{course.get('teacher') or '教师未知'} · 班次 {course['class_key']}"
            ).classes("cw-course-sub")
        state = course.get("state") or "未知"
        ui.label(state).classes(f"cw-chip cw-chip--{state_tone(state)}")

    with ui.element("div").classes("cw-section"):
        with ui.element("div").classes("cw-section-head"):
            ui.label("课堂活动").classes("cw-section-title")
            ui.label(f"{len(activities)} 条").classes("cw-section-count")
        if activities:
            ui.table(
                columns=[
                    {"name": "title", "label": "活动", "field": "title", "align": "left"},
                    {"name": "kind", "label": "类型", "field": "kind", "align": "left"},
                    {"name": "state", "label": "状态", "field": "state", "align": "left"},
                    {"name": "time", "label": "时间", "field": "time", "align": "left"},
                ],
                rows=activity_rows(activities),
                row_key="id",
                pagination=8,
            ).classes("cw-table cw-table--activities").props("flat separator=horizontal")
        else:
            _empty_section("暂无活动", "该课程暂无活动，或对应分区刷新失败。")

    with ui.element("div").classes("cw-section"):
        with ui.element("div").classes("cw-section-head"):
            ui.label("作业与待办").classes("cw-section-title")
            ui.label(f"{len(tasks)} 项").classes("cw-section-count")
        if tasks:
            ui.table(
                columns=[
                    {"name": "title", "label": "事项", "field": "title", "align": "left"},
                    {"name": "status", "label": "状态", "field": "status", "align": "left"},
                    {"name": "due", "label": "截止", "field": "due", "align": "left"},
                ],
                rows=task_rows(tasks),
                row_key="id",
                pagination=8,
            ).classes("cw-table cw-table--tasks").props("flat separator=horizontal")
        else:
            _empty_section("暂无待办", "该课程暂无待办，或对应分区刷新失败。")


def render_all_tasks(rows: list[dict[str, Any]]) -> None:
    with ui.element("div").classes("cw-section-head"):
        ui.label("全部事项").classes("cw-section-title")
        ui.label(f"{len(rows)} 项").classes("cw-section-count")
    if not rows:
        _empty_section("暂无待办", "未提供截止时间的事项会显示“平台未提供”。")
        return
    with ui.element("div").classes("cw-task-list"):
        for row in rows:
            status = row.get("status") or "未知"
            with ui.element("div").classes("cw-task"):
                with ui.element("div").classes("cw-task-head"):
                    ui.label(row["title"]).classes("cw-task-title")
                    ui.label(status).classes(f"cw-chip cw-chip--{state_tone(status)}")
                with ui.element("div").classes("cw-task-meta"):
                    ui.label(row.get("course") or "课程未知").classes("cw-task-course")
                    ui.label(f"截止 {row.get('due') or '平台未提供'}").classes("cw-task-due")
