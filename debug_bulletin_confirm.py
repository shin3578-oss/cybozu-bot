# -*- coding: utf-8 -*-
"""掲示の「確認しました ◯名」の画面の作りを調べる（読み取りのみ・調査用・2026-12-03）。
「◯名」を押すと出る一覧の HTML と、そのとき裏で呼ばれるURLを暗号化して出す。
「確認しました」ボタン自体は押さない（押すと院長の名前で確認が付くため）。
"""
import os
import re
import time
from playwright.sync_api import sync_playwright

import dump_bulletin as db
base = db.base

BID = os.environ.get("BULLETIN_BID", "10920")


def main():
    out = []
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page()
        base.login(page)
        m = re.match(r"(https://[^/]+)", page.url)
        reqs = []
        page.on("request", lambda r: reqs.append(r.method + " " + r.url))
        db.goto(page, f"{m[1]}/o/ag.cgi?page=BulletinView&bid={BID}")
        time.sleep(2)
        html = page.content()
        i = html.find("確認しました")
        out.append("=== 確認しましたの周り（前後）===\n" + html[max(0, i - 1500):i + 4000])
        # 「◯名」の部分（ボタンではなく人数）だけを押す
        cnt = page.locator("text=/^\\s*\\d+\\s*名\\s*$/")
        out.append(f"=== 「◯名」の要素 {cnt.count()}個 ===")
        if cnt.count():
            reqs.clear()
            cnt.first.click()
            time.sleep(3)
            out.append("=== 押したあとに呼ばれたURL ===\n" + "\n".join(reqs))
            out.append("=== 押したあとのURL ===\n" + page.url)
            out.append("=== 押したあとの画面テキスト（末尾）===\n" + page.inner_text("body")[-4000:])
        browser.close()
    base.encrypt_and_print("confirm_debug", "\n".join(out))


if __name__ == "__main__":
    main()
