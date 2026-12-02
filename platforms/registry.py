from __future__ import annotations

from platforms.base import PlatformAdapter


class AdapterRegistry:
    def __init__(self, adapters: dict[str, PlatformAdapter]) -> None:
        self._adapters = dict(adapters)

    def get(self, platform: str) -> PlatformAdapter:
        try:
            return self._adapters[platform]
        except KeyError as exc:
            raise ValueError(f"未注册平台：{platform}") from exc

    def platforms(self) -> tuple[str, ...]:
        return tuple(self._adapters)
