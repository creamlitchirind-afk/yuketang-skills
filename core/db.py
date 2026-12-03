from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

from platforms.base import ActivityPayload, CoursePayload, TaskPayload

COURSE_KEY_SEP = "\x1f"


def course_key(remote_course_id: str, class_key: str) -> str:
    return f"{remote_course_id}{COURSE_KEY_SEP}{class_key}"


class Database:
    def __init__(self, path: Path) -> None:
        self.path = path

    @contextmanager
    def connect(self) -> Iterator[sqlite3.Connection]:
        connection = sqlite3.connect(self.path)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        try:
            yield connection
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def initialize(self) -> None:
        schema = (Path(__file__).resolve().parent.parent / "migrations" / "001_initial.sql").read_text(
            encoding="utf-8"
        )
        with self.connect() as connection:
            connection.executescript(schema)

    def ensure_account(
        self,
        platform: str,
        remote_account_key: str,
        alias: str,
        session_ref: str | None,
        login_status: str,
        seen_at: str,
    ) -> int:
        with self.connect() as connection:
            connection.execute(
                """
                INSERT INTO accounts
                    (platform, remote_account_key, alias, session_ref, login_status, last_seen_at)
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(platform, remote_account_key) DO UPDATE SET
                    alias = excluded.alias,
                    session_ref = excluded.session_ref,
                    login_status = excluded.login_status,
                    last_seen_at = excluded.last_seen_at
                """,
                (platform, remote_account_key, alias, session_ref, login_status, seen_at),
            )
            row = connection.execute(
                "SELECT id FROM accounts WHERE platform = ? AND remote_account_key = ?",
                (platform, remote_account_key),
            ).fetchone()
            assert row is not None
            return int(row["id"])

    def account_id(self, platform: str, remote_account_key: str) -> int | None:
        with self.connect() as connection:
            row = connection.execute(
                "SELECT id FROM accounts WHERE platform = ? AND remote_account_key = ?",
                (platform, remote_account_key),
            ).fetchone()
            return int(row["id"]) if row else None

    def latest_account_key(self, platform: str) -> str | None:
        with self.connect() as connection:
            row = connection.execute(
                """
                SELECT remote_account_key FROM accounts
                WHERE platform = ? AND login_status = 'logged_in'
                ORDER BY last_seen_at DESC, id DESC
                LIMIT 1
                """,
                (platform,),
            ).fetchone()
            return str(row["remote_account_key"]) if row else None

    def replace_courses(self, account_id: int, courses: list[CoursePayload], seen_at: str) -> None:
        with self.connect() as connection:
            existing = connection.execute(
                "SELECT id, remote_course_id, class_key FROM courses WHERE account_id = ?",
                (account_id,),
            ).fetchall()
            wanted = {(item.remote_course_id, item.class_key) for item in courses}
            for item in courses:
                connection.execute(
                    """
                    INSERT INTO courses
                        (account_id, remote_course_id, class_key, name, state, teacher, last_seen_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(account_id, remote_course_id, class_key) DO UPDATE SET
                        name = excluded.name,
                        state = excluded.state,
                        teacher = excluded.teacher,
                        last_seen_at = excluded.last_seen_at
                    """,
                    (
                        account_id,
                        item.remote_course_id,
                        item.class_key,
                        item.name,
                        item.state,
                        item.teacher,
                        seen_at,
                    ),
                )
            for row in existing:
                if (row["remote_course_id"], row["class_key"]) not in wanted:
                    connection.execute("DELETE FROM courses WHERE id = ?", (row["id"],))

    def course_id(self, account_id: int, remote_course_id: str, class_key: str) -> int | None:
        with self.connect() as connection:
            row = connection.execute(
                """
                SELECT id FROM courses
                WHERE account_id = ? AND remote_course_id = ? AND class_key = ?
                """,
                (account_id, remote_course_id, class_key),
            ).fetchone()
            return int(row["id"]) if row else None

    def replace_activities(
        self, course_id: int, activities: list[ActivityPayload], seen_at: str
    ) -> None:
        with self.connect() as connection:
            existing = connection.execute(
                "SELECT id, source_kind, source_id FROM activities WHERE course_id = ?",
                (course_id,),
            ).fetchall()
            wanted = {(item.source_kind, item.source_id) for item in activities}
            for item in activities:
                connection.execute(
                    """
                    INSERT INTO activities
                        (course_id, source_kind, source_id, kind, raw_type, title, state,
                         starts_at, ends_at, last_seen_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(course_id, source_kind, source_id) DO UPDATE SET
                        kind = excluded.kind,
                        raw_type = excluded.raw_type,
                        title = excluded.title,
                        state = excluded.state,
                        starts_at = excluded.starts_at,
                        ends_at = excluded.ends_at,
                        last_seen_at = excluded.last_seen_at
                    """,
                    (
                        course_id,
                        item.source_kind,
                        item.source_id,
                        item.kind,
                        item.raw_type,
                        item.title,
                        item.state,
                        item.starts_at,
                        item.ends_at,
                        seen_at,
                    ),
                )
            for row in existing:
                if (row["source_kind"], row["source_id"]) not in wanted:
                    connection.execute("DELETE FROM activities WHERE id = ?", (row["id"],))

    def replace_tasks(self, course_id: int, tasks: list[TaskPayload], seen_at: str) -> None:
        with self.connect() as connection:
            existing = connection.execute(
                "SELECT id, source_kind, source_id FROM tasks WHERE course_id = ?",
                (course_id,),
            ).fetchall()
            wanted = {(item.source_kind, item.source_id) for item in tasks}
            for item in tasks:
                activity_id = None
                if item.activity_source_id:
                    row = connection.execute(
                        "SELECT id FROM activities WHERE course_id = ? AND source_id = ?",
                        (course_id, item.activity_source_id),
                    ).fetchone()
                    activity_id = int(row["id"]) if row else None
                connection.execute(
                    """
                    INSERT INTO tasks
                        (course_id, source_kind, source_id, activity_id, title, status, due_at,
                         last_seen_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(course_id, source_kind, source_id) DO UPDATE SET
                        activity_id = excluded.activity_id,
                        title = excluded.title,
                        status = excluded.status,
                        due_at = excluded.due_at,
                        last_seen_at = excluded.last_seen_at
                    """,
                    (
                        course_id,
                        item.source_kind,
                        item.source_id,
                        activity_id,
                        item.title,
                        item.status,
                        item.due_at,
                        seen_at,
                    ),
                )
            for row in existing:
                if (row["source_kind"], row["source_id"]) not in wanted:
                    connection.execute("DELETE FROM tasks WHERE id = ?", (row["id"],))

    def record_sync(
        self,
        account_id: int,
        key: str,
        resource: str,
        status: str,
        attempt_at: str,
        success_at: str | None,
        error_code: str | None = None,
    ) -> None:
        with self.connect() as connection:
            connection.execute(
                """
                INSERT INTO sync_meta
                    (account_id, course_key, resource, last_success_at, last_attempt_at,
                     status, error_code)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(account_id, course_key, resource) DO UPDATE SET
                    last_success_at = COALESCE(excluded.last_success_at, sync_meta.last_success_at),
                    last_attempt_at = excluded.last_attempt_at,
                    status = excluded.status,
                    error_code = excluded.error_code
                """,
                (account_id, key, resource, success_at, attempt_at, status, error_code),
            )

    def counts(self, account_id: int | None) -> dict[str, int]:
        with self.connect() as connection:
            if account_id is None:
                return {"courses": 0, "activities": 0, "tasks": 0}
            row = connection.execute(
                """
                SELECT
                    (SELECT COUNT(*) FROM courses WHERE account_id = ?) AS courses,
                    (SELECT COUNT(*) FROM activities a
                     JOIN courses c ON c.id = a.course_id
                     WHERE c.account_id = ?) AS activities,
                    (SELECT COUNT(*) FROM tasks t
                     JOIN courses c ON c.id = t.course_id
                     WHERE c.account_id = ?) AS tasks
                """,
                (account_id, account_id, account_id),
            ).fetchone()
            assert row is not None
            return {key: int(row[key]) for key in ("courses", "activities", "tasks")}

    def last_success_at(self, account_id: int | None) -> str | None:
        if account_id is None:
            return None
        with self.connect() as connection:
            row = connection.execute(
                "SELECT MAX(last_success_at) AS value FROM sync_meta WHERE account_id = ?",
                (account_id,),
            ).fetchone()
            return str(row["value"]) if row and row["value"] else None

    def list_courses(self, platform: str, account_key: str) -> list[dict[str, Any]]:
        with self.connect() as connection:
            rows = connection.execute(
                """
                SELECT c.id, c.remote_course_id, c.class_key, c.name, c.state, c.teacher,
                       c.last_seen_at,
                       (SELECT COUNT(*) FROM activities a WHERE a.course_id = c.id) AS activity_count,
                       (SELECT COUNT(*) FROM tasks t WHERE t.course_id = c.id) AS task_count,
                       (SELECT COUNT(*) FROM tasks t
                        WHERE t.course_id = c.id AND t.status != '已完成') AS open_task_count
                FROM courses c
                JOIN accounts a ON a.id = c.account_id
                WHERE a.platform = ? AND a.remote_account_key = ?
                ORDER BY c.remote_course_id, c.class_key
                """,
                (platform, account_key),
            ).fetchall()
            return [dict(row) for row in rows]

    def course_detail(
        self, platform: str, account_key: str, remote_course_id: str, class_key: str
    ) -> dict[str, Any] | None:
        with self.connect() as connection:
            row = connection.execute(
                """
                SELECT c.* FROM courses c
                JOIN accounts a ON a.id = c.account_id
                WHERE a.platform = ? AND a.remote_account_key = ?
                  AND c.remote_course_id = ? AND c.class_key = ?
                """,
                (platform, account_key, remote_course_id, class_key),
            ).fetchone()
            return dict(row) if row else None

    def list_activities(self, course_id: int) -> list[dict[str, Any]]:
        with self.connect() as connection:
            rows = connection.execute(
                "SELECT * FROM activities WHERE course_id = ? ORDER BY starts_at IS NULL, starts_at, id",
                (course_id,),
            ).fetchall()
            return [dict(row) for row in rows]

    def list_tasks(self, course_id: int) -> list[dict[str, Any]]:
        with self.connect() as connection:
            rows = connection.execute(
                "SELECT * FROM tasks WHERE course_id = ? ORDER BY due_at IS NULL, due_at, id",
                (course_id,),
            ).fetchall()
            return [dict(row) for row in rows]

    def sync_meta(self, account_id: int) -> list[dict[str, Any]]:
        with self.connect() as connection:
            rows = connection.execute(
                """
                SELECT course_key, resource, last_success_at, last_attempt_at, status, error_code
                FROM sync_meta WHERE account_id = ?
                ORDER BY course_key, resource
                """,
                (account_id,),
            ).fetchall()
            return [dict(row) for row in rows]

    def all_courses(self) -> list[dict[str, Any]]:
        with self.connect() as connection:
            rows = connection.execute(
                "SELECT * FROM courses ORDER BY id"
            ).fetchall()
            return [dict(row) for row in rows]

    def all_tasks(self) -> list[dict[str, Any]]:
        with self.connect() as connection:
            rows = connection.execute(
                "SELECT * FROM tasks ORDER BY id"
            ).fetchall()
            return [dict(row) for row in rows]
