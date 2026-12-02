from __future__ import annotations

from nicegui import ui

from core.config import Settings
from core.db import Database
from core.logger import configure_logger
from platforms.mock import build_mock_adapters
from platforms.registry import AdapterRegistry
from services.session import SessionManager
from services.sync import SyncService
from ui.shell import AppServices, create_page


def main() -> None:
    settings = Settings.from_env()
    logger = configure_logger(settings.log_dir)
    db = Database(settings.demo_db)
    db.initialize()
    session = SessionManager()
    registry = AdapterRegistry(build_mock_adapters())
    sync = SyncService(db, session, registry, logger)
    create_page(AppServices(settings=settings, db=db, session=session, sync=sync))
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
