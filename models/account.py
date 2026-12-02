from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Account:
    id: int
    platform: str
    remote_account_key: str
    alias: str
    session_ref: str | None
    login_status: str
    last_seen_at: str | None
