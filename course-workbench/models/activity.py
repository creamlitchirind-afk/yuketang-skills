from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Activity:
    id: int
    course_id: int
    source_kind: str
    source_id: str
    kind: str
    raw_type: str | None
    title: str
    state: str | None
    starts_at: str | None
    ends_at: str | None
    last_seen_at: str
