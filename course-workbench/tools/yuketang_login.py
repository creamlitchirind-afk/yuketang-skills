from __future__ import annotations

import argparse
import os
import sys
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

APP_NAME = "自用课程工作台"


def default_profile_dir() -> Path:
    local = os.environ.get("LOCALAPPDATA")
    base = Path(local) / APP_NAME if local else Path.home() / f".{APP_NAME}"
    return base / "browser-profile" / "edge"


def course_list_api(page) -> dict:
    return page.evaluate(
        """async () => {
            const r = await fetch('/v2/api/web/courses/list?identity=2', {
                credentials: 'include',
                signal: AbortSignal.timeout(8000),
            });
            let body = null;
            try { body = await r.json(); } catch (e) { body = null; }
            return {
                status: r.status,
                ok: !!(body && body.data),
                errcode: body && body.errcode,
                errmsg: body && body.errmsg,
            };
        }"""
    )


def safe_course_list_api(page) -> dict:
    try:
        return course_list_api(page)
    except Exception as exc:
        return {"status": 0, "ok": False, "errmsg": f"{type(exc).__name__}: {str(exc)[:120]}"}


def main() -> int:
    parser = argparse.ArgumentParser(description="打开长江雨课堂的专用持久化浏览器配置")
    parser.add_argument("--profile", default=str(default_profile_dir()))
    parser.add_argument("--timeout", type=int, default=300)
    parser.add_argument("--url", default="https://changjiang.yuketang.cn/v2/web/index")
    args = parser.parse_args()

    profile = Path(args.profile).expanduser().resolve()
    profile.mkdir(parents=True, exist_ok=True)
    print(f"PROFILE {profile}", flush=True)

    with sync_playwright() as p:
        context = p.chromium.launch_persistent_context(
            user_data_dir=str(profile),
            channel="msedge",
            headless=False,
            viewport=None,
            locale="zh-CN",
        )
        try:
            page = context.pages[0] if context.pages else context.new_page()
            page.goto(args.url, wait_until="load", timeout=30000)
            page.wait_for_timeout(2500)
            print(f"TITLE {page.title()}", flush=True)
            print(f"URL {page.url}", flush=True)
            print("请在打开的 Edge 窗口中完成长江雨课堂登录；登录成功后本脚本会自动退出。", flush=True)

            deadline = time.monotonic() + args.timeout
            while time.monotonic() < deadline:
                if page.is_closed():
                    print("BROWSER_CLOSED", flush=True)
                    return 3
                result = safe_course_list_api(page)
                if result.get("status") == 200 and result.get("ok"):
                    print(f"LOGIN_OK status={result['status']}", flush=True)
                    return 0
                print(
                    "WAITING_LOGIN "
                    f"url={page.url} status={result.get('status')} "
                    f"errcode={result.get('errcode')} "
                    f"errmsg={str(result.get('errmsg') or '')[:100]}",
                    flush=True,
                )
                page.wait_for_timeout(8000)
            print("LOGIN_TIMEOUT", flush=True)
            return 2
        finally:
            context.close()


if __name__ == "__main__":
    sys.exit(main())
