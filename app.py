from __future__ import annotations

from nicegui import ui

from core.config import Settings
from core.db import Database
from core.logger import configure_logger
from platforms.mock import MockAdapter, build_mock_adapters
from platforms.registry import AdapterRegistry
from platforms.yuketang import YuketangAdapter
from services.session import SessionManager
from services.sync import SyncService
from ui.shell import AppServices, create_page


def build_adapters(settings: Settings) -> dict:
    if not settings.yuketang_real:
        return build_mock_adapters()
    adapters = {
        "changjiang_yuketang": YuketangAdapter(
            settings.yuketang_profile_dir,
            headless=settings.yuketang_headless,
        ),
        "chaoxing": MockAdapter("chaoxing"),
    }
    return adapters


def build_accounts(settings: Settings) -> dict[str, tuple[str, str]]:
    return {
        "changjiang_yuketang": (
            settings.yuketang_account_key,
            settings.yuketang_alias,
        ),
        "chaoxing": ("demo-student", "演示学生（学习通）"),
    }


def main() -> None:
    settings = Settings.from_env()
    logger = configure_logger(settings.log_dir)
    db = Database(settings.demo_db)
    db.initialize()
    session = SessionManager()
    registry = AdapterRegistry(build_adapters(settings))
    sync = SyncService(db, session, registry, logger)
    create_page(
        AppServices(
            settings=settings,
            db=db,
            session=session,
            sync=sync,
            accounts=build_accounts(settings),
        )
    )
    ui.run(
        host=settings.host,
        port=settings.port,
        title="自用课程工作台",
        language="zh-CN",
        dark=None,
        reload=False,
        show=False,
        favicon="📚",
        show_welcome_message=False,
        uvicorn_logging_level="warning",
        tailwind=False,
    )


if __name__ == "__main__":
    main()
