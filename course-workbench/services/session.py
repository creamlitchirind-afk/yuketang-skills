from __future__ import annotations

import threading
from dataclasses import dataclass

from platforms.base import Scope


@dataclass
class ActiveSession:
    platform: str
    account_key: str
    alias: str
    generation: int
    login_status: str = "logged_in"


class SessionManager:
    """单用户、单活跃平台。切换平台会作废旧刷新代号。"""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._generation = 0
        self._active: ActiveSession | None = None

    def switch(self, platform: str, account_key: str, alias: str) -> Scope:
        with self._lock:
            self._generation += 1
            self._active = ActiveSession(
                platform=platform,
                account_key=account_key,
                alias=alias,
                generation=self._generation,
            )
            return self.current_scope()

    def ensure(self, platform: str, account_key: str, alias: str) -> Scope:
        with self._lock:
            if (
                self._active
                and self._active.platform == platform
                and self._active.account_key == account_key
            ):
                if self._active.alias != alias:
                    self._active.alias = alias
                return self.current_scope()
            return self.switch(platform, account_key, alias)

    def ensure_if_current(
        self, platform: str, account_key: str, alias: str, generation: int
    ) -> Scope | None:
        """只在活动会话仍是发出刷新时的平台、账号和代号时继续。"""
        with self._lock:
            active = self._active
            if (
                not active
                or active.platform != platform
                or active.account_key != account_key
                or active.generation != generation
            ):
                return None
            if active.alias != alias:
                active.alias = alias
            return self.current_scope()

    def current(self) -> ActiveSession | None:
        with self._lock:
            return self._active

    def current_scope(self) -> Scope:
        with self._lock:
            if self._active is None:
                raise RuntimeError("没有活动会话")
            return Scope(
                platform=self._active.platform,
                account_key=self._active.account_key,
                generation=self._active.generation,
                alias=self._active.alias,
            )

    def is_current(self, scope: Scope) -> bool:
        with self._lock:
            return bool(
                self._active
                and self._active.platform == scope.platform
                and self._active.account_key == scope.account_key
                and self._active.generation == scope.generation
            )

    def invalidate(self) -> None:
        with self._lock:
            self._generation += 1
            self._active = None
