from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Course:
    id: int
    account_id: int
    remote_course_id: str
    class_key: str
    name: str
    state: str | None
    teacher: str | None
    last_seen_at: str
