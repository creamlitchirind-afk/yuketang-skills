from __future__ import annotations

import logging

import pytest

from core.config import Settings
from core.db import Database
from core.logger import configure_logger
from platforms.mock import MockAdapter
from platforms.registry import AdapterRegistry
from services.session import SessionManager
from services.sync import SyncService

pytest_plugins = ["nicegui.testing.user_plugin"]

PLATFORM = "changjiang_yuketang"
ACCOUNT = "demo-student"
ALIAS = "演示学生（长江）"


@pytest.fixture
def settings(tmp_path) -> Settings:
    return Settings.from_env(tmp_path)


@pytest.fixture
def db(settings: Settings) -> Database:
    database = Database(settings.demo_db)
    database.initialize()
    return database


@pytest.fixture
def session() -> SessionManager:
    return SessionManager()


@pytest.fixture
def adapters() -> dict[str, MockAdapter]:
    return {
        "changjiang_yuketang": MockAdapter("changjiang_yuketang"),
        "chaoxing": MockAdapter("chaoxing"),
    }


@pytest.fixture
def registry(adapters: dict[str, MockAdapter]) -> AdapterRegistry:
    return AdapterRegistry(adapters)


@pytest.fixture
def logger(settings: Settings) -> logging.Logger:
    return configure_logger(settings.log_dir)


@pytest.fixture
def sync(db: Database, session: SessionManager, registry: AdapterRegistry, logger: logging.Logger) -> SyncService:
    return SyncService(db, session, registry, logger)
