from __future__ import annotations

from datetime import datetime
from typing import Any

from nicegui import ui


def format_time(value: str | None, label: str = "平台未提供") -> str:
    if not value:
        return label
    try:
        parsed = datetime.fromisoformat(value)
        if parsed.tzinfo is None:
            return parsed.strftime("%Y-%m-%d %H:%M")
        return parsed.astimezone().strftime("%Y-%m-%d %H:%M")
    except ValueError:
        return value


def activity_rows(activities: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [
        {
            "id": item["id"],
            "title": item["title"],
            "kind": item.get("raw_type") or item.get("kind") or "未知",
            "state": item.get("state") or "未知",
            "time": f"{format_time(item.get('starts_at'), '未提供')} → {format_time(item.get('ends_at'), '未提供')}",
        }
        for item in activities
    ]


def task_rows(tasks: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [
        {
            "id": item["id"],
            "title": item["title"],
            "status": item.get("status") or "未知",
            "due": format_time(item.get("due_at")),
        }
        for item in tasks
    ]


def render_course_list(
    courses: list[dict[str, Any]], selected: tuple[str, str] | None, on_select
) -> None:
    ui.label("课程").classes("text-subtitle2 text-grey-7")
    if not courses:
        ui.label("暂无课程，请先刷新。").classes("text-grey-6")
        return
    for course in courses:
        key = (course["remote_course_id"], course["class_key"])
        active = key == selected
        card = ui.card().classes(
            "w-full cursor-pointer p-3 "
            + ("bg-blue-50 border-l-4 border-blue-500" if active else "hover:bg-grey-1")
        )
        with card:
            ui.label(course["name"]).classes("font-medium")
            ui.label(
                f"{course.get('teacher') or '教师未知'} · {course.get('activity_count', 0)} 活动 · "
                f"{course.get('open_task_count', 0)} 待办"
            ).classes("text-xs text-grey-6")
        card.on("click", lambda _event, key=key: on_select(key))


def render_course_detail(course: dict[str, Any], activities: list[dict[str, Any]], tasks: list[dict[str, Any]]) -> None:
    with ui.row().classes("w-full items-center justify-between"):
        with ui.column().classes("gap-0"):
            ui.label(course["name"]).classes("text-h5")
            ui.label(
                f"{course.get('teacher') or '教师未知'} · {course.get('state') or '状态未知'} · "
                f"班次 {course['class_key']}"
            ).classes("text-sm text-grey-6")
        ui.badge(str(course.get("state") or "未知").upper()).props("color=blue-6")

    ui.label("课堂活动").classes("text-subtitle2 mt-4")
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
        ).classes("w-full")
    else:
        ui.label("该课程暂无活动，或对应分区刷新失败。").classes("text-grey-6")

    ui.label("作业与待办").classes("text-subtitle2 mt-5")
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
        ).classes("w-full")
    else:
        ui.label("该课程暂无待办，或对应分区刷新失败。").classes("text-grey-6")


def render_all_tasks(rows: list[dict[str, Any]]) -> None:
    ui.label("当前待办").classes("text-subtitle2 mt-4")
    if not rows:
        ui.label("暂无待办；未提供截止时间的事项会显示“平台未提供”。").classes("text-grey-6")
        return
    ui.table(
        columns=[
            {"name": "course", "label": "课程", "field": "course", "align": "left"},
            {"name": "title", "label": "事项", "field": "title", "align": "left"},
            {"name": "status", "label": "状态", "field": "status", "align": "left"},
            {"name": "due", "label": "截止", "field": "due", "align": "left"},
        ],
        rows=rows,
        row_key="id",
        pagination=10,
    ).classes("w-full")
