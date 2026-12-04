from __future__ import annotations

import asyncio
import contextlib
import os
from dataclasses import replace

import httpx2
from nicegui import core, ui
from nicegui.testing.general import nicegui_reset_globals, prepare_simulation
from nicegui.testing.user import User

from core.logger import configure_logger
from platforms.mock import MockAdapter
from platforms.registry import AdapterRegistry
from services.session import SessionManager
from services.sync import SyncService
from ui.shell import AppServices, WorkbenchPage

from .conftest import PLATFORM

CHAOXING = "chaoxing"


@contextlib.asynccontextmanager
async def _simulate(pages: dict[str, object]):
    with nicegui_reset_globals():
        os.environ["NICEGUI_USER_SIMULATION"] = "true"
        try:
            prepare_simulation()
            ui.run(storage_secret="test-secret")
            for path, builder in pages.items():
                ui.page(path)(builder)
            async with core.app.router.lifespan_context(core.app):
                transport = httpx2.ASGITransport(core.app)
                async with httpx2.AsyncClient(
                    transport=transport, base_url="http://test"
                ) as first:
                    async with httpx2.AsyncClient(
                        transport=transport, base_url="http://test"
                    ) as second:
                        yield User(first), User(second)
        finally:
            os.environ.pop("NICEGUI_USER_SIMULATION", None)


def _services(settings, db) -> AppServices:
    adapters = {PLATFORM: MockAdapter(PLATFORM), CHAOXING: MockAdapter(CHAOXING)}
    registry = AdapterRegistry(adapters)
    session = SessionManager()
    sync = SyncService(db, session, registry, configure_logger(settings.log_dir))
    return AppServices(
        settings=replace(settings, yuketang_real=False),
        db=db,
        session=session,
        sync=sync,
        accounts={
            PLATFORM: ("demo-student", "演示学生（长江）"),
            CHAOXING: ("demo-student", "演示学生（学习通）"),
        },
    )


def _page_factory(services: AppServices, built: dict[str, list[WorkbenchPage]]):
    def make_builder(key: str):
        def build_page() -> None:
            page = WorkbenchPage(services)
            page.build()
            built.setdefault(key, []).append(page)

        return build_page

    return {
        "/page-a": make_builder("a"),
        "/page-b": make_builder("b"),
    }


async def _wait_for(predicate, timeout: float = 5.0) -> None:
    async with asyncio.timeout(timeout):
        while not predicate():
            await asyncio.sleep(0.01)


async def test_platform_select_tracks_switch_from_another_page(db, settings):
    services = _services(settings, db)
    built: dict[str, list[WorkbenchPage]] = {}

    async with _simulate(_page_factory(services, built)) as (user_a, user_b):
        await user_a.open("/page-a")
        await user_b.open("/page-b")
        page_a = built["a"][-1]
        page_b = built["b"][-1]

        assert page_a.platform_select.value == PLATFORM
        assert page_b.platform_select.value == PLATFORM

        with user_b:
            page_b.platform_select.set_value(CHAOXING)
        assert page_b.platform == CHAOXING
        assert page_b.platform_select.value == CHAOXING
        generation_after_switch = services.session.current().generation

        # 甲页发起刷新：拿不到当前代号，sync 返回 stale，页面应同步到学习通并更新选择框
        user_a.find(marker="refresh").click()
        await _wait_for(
            lambda: page_a.platform == CHAOXING
            and page_a.platform_select.value == CHAOXING
        )
        assert "学习通" in page_a.account_label.text
        assert page_a.last_report is None
        assert page_a.courses == []
        # 同步只改页面，不应额外切换会话
        assert services.session.current().generation == generation_after_switch

        await _wait_for(lambda: page_a.refresh_button.enabled)
        user_a.find(marker="refresh").click()
        await _wait_for(lambda: page_a.last_report is not None)
        assert page_a.last_report.status == "ok"
        assert len(page_a.courses) == 2
        assert page_a.platform_select.value == CHAOXING
        chaoxing_id = db.account_id(CHAOXING, "demo-student")
        assert db.counts(chaoxing_id) == {"courses": 2, "activities": 3, "tasks": 2}

        # 手动切回长江后刷新，数据与选择框都应恢复
        with user_a:
            page_a.platform_select.set_value(PLATFORM)
        assert page_a.platform == PLATFORM
        assert services.session.current().platform == PLATFORM

        await _wait_for(lambda: page_a.refresh_button.enabled)
        user_a.find(marker="refresh").click()
        await _wait_for(
            lambda: page_a.last_report is not None and page_a.last_report.status == "ok"
        )
        assert page_a.platform_select.value == PLATFORM
        assert len(page_a.courses) == 3
        account_id = db.account_id(PLATFORM, "demo-student")
        assert db.counts(account_id) == {"courses": 3, "activities": 5, "tasks": 3}


async def test_late_report_after_round_trip_is_rejected(db, settings, monkeypatch):
    services = _services(settings, db)
    built: dict[str, list[WorkbenchPage]] = {}

    started = asyncio.Event()
    release = asyncio.Event()

    async def gated_io_bound(func, *args, **kwargs):
        result = await asyncio.to_thread(func, *args, **kwargs)
        started.set()
        await release.wait()
        return result

    monkeypatch.setattr("ui.shell.run.io_bound", gated_io_bound)

    async with _simulate(_page_factory(services, built)) as (user_a, user_b):
        await user_a.open("/page-a")
        await user_b.open("/page-b")
        page_a = built["a"][-1]
        page_b = built["b"][-1]

        # 甲页刷新在后台完成（数据已合法写入），但报告被暂缓回填
        user_a.find(marker="refresh").click()
        await asyncio.wait_for(started.wait(), timeout=5)
        assert db.counts(db.account_id(PLATFORM, "demo-student"))["courses"] == 3

        # 乙页完成 长江 -> 学习通 -> 长江 往返，会话代号已变化
        with user_b:
            page_b.platform_select.set_value(CHAOXING)
        with user_b:
            page_b.platform_select.set_value(PLATFORM)
        assert services.session.current().platform == PLATFORM

        release.set()
        await _wait_for(
            lambda: any("已过期" in message for message in user_a.notify.messages)
        )

        assert page_a.last_report is None
        assert "刷新完成。" not in user_a.notify.messages
        assert page_a.platform == PLATFORM
        assert page_a.platform_select.value == PLATFORM
        # 已提交的缓存保留，页面不展示成功来源
        assert db.counts(db.account_id(PLATFORM, "demo-student"))["courses"] == 3
        assert page_a.source_label.text == "尚未刷新"

        # 再次刷新应正常接收
        await _wait_for(lambda: page_a.refresh_button.enabled)
        user_a.find(marker="refresh").click()
        await _wait_for(
            lambda: page_a.last_report is not None and page_a.last_report.status == "ok"
        )
        assert page_a.last_report.generation == services.session.current().generation
        assert len(page_a.courses) == 3


async def test_confirmed_account_report_is_accepted(db, settings):
    services = _services(settings, db)
    adapter = services.sync.registry.get(PLATFORM)
    adapter.account_key = "changjiang:confirmed"
    adapter.alias = "已确认账号"
    services.accounts[PLATFORM] = ("changjiang:pending", "待确认账号")

    built: dict[str, list[WorkbenchPage]] = {}

    async with _simulate(_page_factory(services, built)) as (user_a, _user_b):
        await user_a.open("/page-a")
        page_a = built["a"][-1]
        assert page_a.account_key == "changjiang:pending"

        user_a.find(marker="refresh").click()
        await _wait_for(lambda: page_a.last_report is not None)

        assert page_a.last_report.status == "ok"
        assert page_a.account_key == "changjiang:confirmed"
        assert page_a.alias == "已确认账号"
        assert "已确认账号" in page_a.account_label.text
        assert page_a.account_keys[PLATFORM] == ("changjiang:confirmed", "已确认账号")
        assert len(page_a.courses) == 3
        assert db.account_id(PLATFORM, "changjiang:confirmed") is not None
        assert page_a.last_report.generation == services.session.current().generation
