from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Generic, Literal, TypeVar

AdapterStatus = Literal[
    "complete",
    "empty",
    "partial",
    "login_required",
    "timeout",
    "schema_change",
    "unsupported",
]
OK_STATUSES = frozenset({"complete", "empty"})


@dataclass(frozen=True)
class Scope:
    platform: str
    account_key: str
    generation: int
    alias: str


@dataclass(frozen=True)
class SessionResult:
    status: Literal["logged_in", "login_required", "unavailable", "unsupported"]
    account_key: str | None = None
    alias: str | None = None
    error_code: str | None = None


@dataclass(frozen=True)
class CoursePayload:
    remote_course_id: str
    class_key: str
    name: str
    state: str | None = None
    teacher: str | None = None


@dataclass(frozen=True)
class ActivityPayload:
    source_kind: str
    source_id: str
    kind: str
    title: str
    raw_type: str | None = None
    state: str | None = None
    starts_at: str | None = None
    ends_at: str | None = None


@dataclass(frozen=True)
class TaskPayload:
    source_kind: str
    source_id: str
    title: str
    status: str
    due_at: str | None = None
    activity_source_id: str | None = None


T = TypeVar("T")


@dataclass(frozen=True)
class AdapterResult(Generic[T]):
    status: AdapterStatus
    items: tuple[T, ...] = field(default_factory=tuple)
    error_code: str | None = None
    missing_fields: tuple[str, ...] = ()


class PlatformAdapter(ABC):
    platform: str

    @abstractmethod
    def restore_session(self, scope: Scope) -> SessionResult:
        raise NotImplementedError

    @abstractmethod
    def list_courses(self, scope: Scope) -> AdapterResult[CoursePayload]:
        raise NotImplementedError

    @abstractmethod
    def list_activities(self, scope: Scope, course: CoursePayload) -> AdapterResult[ActivityPayload]:
        raise NotImplementedError

    @abstractmethod
    def list_tasks(self, scope: Scope, course: CoursePayload) -> AdapterResult[TaskPayload]:
        raise NotImplementedError

    def close(self, scope: Scope) -> None:
        return None
