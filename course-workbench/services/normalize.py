from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from platforms.base import ActivityPayload, CoursePayload, TaskPayload


def _text(value: Any) -> str | None:
    if not isinstance(value, str):
        return None
    value = value.strip()
    return value or None


def _optional_text(value: Any) -> tuple[str | None, bool]:
    if value is None:
        return None, True
    if not isinstance(value, str):
        return None, False
    return (value.strip() or None), True


def _timestamp(value: Any) -> tuple[str | None, bool]:
    if value is None:
        return None, True
    if not isinstance(value, str) or not value.strip():
        return None, False
    try:
        parsed = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    except ValueError:
        return None, False
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc).isoformat(), True


def validate_courses(items: list[CoursePayload] | tuple[CoursePayload, ...]) -> tuple[list[CoursePayload], tuple[str, ...]]:
    normalized: list[CoursePayload] = []
    missing: list[str] = []
    for index, item in enumerate(items):
        remote_id = _text(item.remote_course_id)
        class_key = _text(item.class_key)
        name = _text(item.name)
        state, state_ok = _optional_text(item.state)
        teacher, teacher_ok = _optional_text(item.teacher)
        if not remote_id:
            missing.append(f"courses[{index}].remote_course_id")
        if not class_key:
            missing.append(f"courses[{index}].class_key")
        if not name:
            missing.append(f"courses[{index}].name")
        if not state_ok:
            missing.append(f"courses[{index}].state")
        if not teacher_ok:
            missing.append(f"courses[{index}].teacher")
        if not missing:
            normalized.append(
                CoursePayload(
                    remote_course_id=remote_id,
                    class_key=class_key,
                    name=name,
                    state=state,
                    teacher=teacher,
                )
            )
    return normalized, tuple(missing)


def validate_activities(
    items: list[ActivityPayload] | tuple[ActivityPayload, ...],
) -> tuple[list[ActivityPayload], tuple[str, ...]]:
    normalized: list[ActivityPayload] = []
    missing: list[str] = []
    for index, item in enumerate(items):
        source_kind = _text(item.source_kind)
        source_id = _text(item.source_id)
        kind = _text(item.kind)
        title = _text(item.title)
        raw_type, raw_ok = _optional_text(item.raw_type)
        state, state_ok = _optional_text(item.state)
        starts_at, starts_ok = _timestamp(item.starts_at)
        ends_at, ends_ok = _timestamp(item.ends_at)
        if not source_kind:
            missing.append(f"activities[{index}].source_kind")
        if not source_id:
            missing.append(f"activities[{index}].source_id")
        if not kind:
            missing.append(f"activities[{index}].kind")
        if not title:
            missing.append(f"activities[{index}].title")
        if not raw_ok:
            missing.append(f"activities[{index}].raw_type")
        if not state_ok:
            missing.append(f"activities[{index}].state")
        if not starts_ok:
            missing.append(f"activities[{index}].starts_at")
        if not ends_ok:
            missing.append(f"activities[{index}].ends_at")
        if not missing:
            normalized.append(
                ActivityPayload(
                    source_kind=source_kind,
                    source_id=source_id,
                    kind=kind,
                    title=title,
                    raw_type=raw_type,
                    state=state,
                    starts_at=starts_at,
                    ends_at=ends_at,
                )
            )
    return normalized, tuple(missing)


def validate_tasks(
    items: list[TaskPayload] | tuple[TaskPayload, ...],
) -> tuple[list[TaskPayload], tuple[str, ...]]:
    normalized: list[TaskPayload] = []
    missing: list[str] = []
    for index, item in enumerate(items):
        source_kind = _text(item.source_kind)
        source_id = _text(item.source_id)
        title = _text(item.title)
        status = _text(item.status)
        due_at, due_ok = _timestamp(item.due_at)
        activity_source_id, activity_ok = _optional_text(item.activity_source_id)
        if not source_kind:
            missing.append(f"tasks[{index}].source_kind")
        if not source_id:
            missing.append(f"tasks[{index}].source_id")
        if not title:
            missing.append(f"tasks[{index}].title")
        if not status:
            missing.append(f"tasks[{index}].status")
        if not due_ok:
            missing.append(f"tasks[{index}].due_at")
        if not activity_ok:
            missing.append(f"tasks[{index}].activity_source_id")
        if not missing:
            normalized.append(
                TaskPayload(
                    source_kind=source_kind,
                    source_id=source_id,
                    title=title,
                    status=status,
                    due_at=due_at,
                    activity_source_id=activity_source_id,
                )
            )
    return normalized, tuple(missing)
