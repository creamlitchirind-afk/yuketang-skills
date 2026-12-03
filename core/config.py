from __future__ import annotations

import os
import tempfile
from dataclasses import dataclass
from pathlib import Path

APP_NAME = "自用课程工作台"
DEFAULT_PLATFORM = "changjiang_yuketang"
PLATFORM_KEYS = ("changjiang_yuketang", "chaoxing")
PLATFORM_LABELS = {
    "changjiang_yuketang": "长江雨课堂",
    "chaoxing": "学习通",
}


@dataclass(frozen=True)
class Settings:
    data_dir: Path
    demo_db: Path
    real_db: Path
    log_dir: Path
    host: str = "127.0.0.1"
    port: int = 8765
    yuketang_real: bool = False
    yuketang_profile_dir: Path = Path()
    yuketang_headless: bool = True
    yuketang_account_key: str = "changjiang:3612"
    yuketang_alias: str = "长江雨课堂账号"

    @property
    def db_path(self) -> Path:
        return self.real_db if self.yuketang_real else self.demo_db

    @classmethod
    def from_env(cls, data_dir: str | Path | None = None) -> "Settings":
        simulation = os.environ.get("NICEGUI_USER_SIMULATION") == "true"
        if data_dir is None and simulation:
            base = Path(tempfile.mkdtemp(prefix="course-workbench-test-"))
        else:
            raw = data_dir or os.environ.get("COURSE_WORKBENCH_DATA_DIR")
            if raw:
                base = Path(raw)
            else:
                local_appdata = os.environ.get("LOCALAPPDATA")
                base = Path(local_appdata) / APP_NAME if local_appdata else Path.home() / f".{APP_NAME}"
        host = os.environ.get("COURSE_WORKBENCH_HOST", "127.0.0.1")
        port = int(os.environ.get("COURSE_WORKBENCH_PORT", "8765"))
        if host not in {"127.0.0.1", "localhost", "::1"}:
            raise ValueError("课程工作台只允许监听回环地址")
        if not 1024 <= port <= 65535:
            raise ValueError("端口必须在 1024–65535 之间")
        data_dir = base / "data"
        log_dir = base / "logs"
        data_dir.mkdir(parents=True, exist_ok=True)
        log_dir.mkdir(parents=True, exist_ok=True)
        real_value = os.environ.get("COURSE_WORKBENCH_YUKETANG_REAL")
        if real_value is None:
            yuketang_real = not simulation
        else:
            yuketang_real = real_value.lower() in {"1", "true", "yes", "on"}
        return cls(
            data_dir=data_dir,
            demo_db=data_dir / "demo_mock.sqlite3",
            real_db=data_dir / "real.sqlite3",
            log_dir=log_dir,
            host=host,
            port=port,
            yuketang_real=yuketang_real,
            yuketang_profile_dir=base / "browser-profile" / "edge",
            yuketang_headless=os.environ.get("COURSE_WORKBENCH_YUKETANG_HEADLESS", "1")
            .lower()
            not in {"0", "false", "no", "off"},
            yuketang_account_key=os.environ.get(
                "COURSE_WORKBENCH_YUKETANG_ACCOUNT_KEY", "changjiang:3612"
            ),
            yuketang_alias=os.environ.get(
                "COURSE_WORKBENCH_YUKETANG_ALIAS", "长江雨课堂账号"
            ),
        )
