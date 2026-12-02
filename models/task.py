from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Task:
    id: int
    course_id: int
    source_kind: str
    source_id: str
    activity_id: int | None
    title: str
    status: str
    due_at: str | None
    last_seen_at: str
