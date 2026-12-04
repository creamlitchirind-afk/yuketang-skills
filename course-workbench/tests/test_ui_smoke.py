from __future__ import annotations

import pytest
from nicegui import ui


@pytest.mark.nicegui_main_file("app.py")
async def test_page_opens_and_refresh_renders_demo_data(user):
    await user.open("/")
    await user.should_see("自用课程工作台")
    await user.should_see("长江雨课堂")
    await user.should_see("尚未刷新")

    user.find(marker="refresh").click()
    await user.should_see("数据结构与算法")
    await user.should_see("课堂活动")
    await user.should_see("作业与待办")
    await user.should_see("演示数据")
    tables = user.find(kind=ui.table).elements
    assert any(
        row.get("title") == "二叉树作业"
        for table in tables
        for row in table.rows
    )
