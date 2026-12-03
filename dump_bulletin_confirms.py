# -*- coding: utf-8 -*-
"""掲示板の全投稿について「確認しました」を押した人の一覧を取り出す（読み取りのみ・集計用・2026-12-03 院長指示）。
「◯名」を押したときに画面が呼ぶ一覧（AjaxXHRBulletinSimpleReplyUsers）を、投稿ごとに読むだけ。
「確認しました」ボタンは押さない。結果は暗号化してログへ（このリポジトリは公開のため）。
"""
import os
import re
import time
from playwright.sync_api import sync_playwright

import dump_bulletin as db
import dump_bulletin_comments as dc
base = db.base

TIME_BUDGET = int(os.environ.get("BULLETIN_MINUTES", "60")) * 60
LIMIT = int(os.environ.get("BULLETIN_MAX_VIEWS", "100000"))
START = int(os.environ.get("BULLETIN_START", "0"))
JS = """async (u) => { const r = await fetch(u, {credentials: 'same-origin', headers: {'X-Requested-With': 'XMLHttpRequest'}}); return await r.text(); }"""


def main():
    t0 = time.time()
    out, ng = [], 0
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page()
        base.login(page)
        m = re.match(r"(https://[^/]+)", page.url)
        ag = f"{m[1]}/o/ag.cgi"
        views = dc.collect_views(page, f"{ag}?page=BulletinIndex")
        print(f"投稿 {len(views)}件")
        for n, (title, h) in enumerate(views[START:START + LIMIT]):
            if time.time() - t0 > TIME_BUDGET:
                out.append(f"##TIMEOUT {n}")
                break
            bid = re.search(r"bid=(\d+)", h)
            if not bid:
                continue
            bid = bid[1]
            try:
                # 画面と同じく、投稿の画面を開いた状態から呼ぶ（外から直接呼ぶと 10103 で拒否された）
                db.goto(page, h)
                u = f"{ag}?page=AjaxXHRBulletinSimpleReplyUsers&bid={bid}&frid=0&encoding=utf-8&rnd={int(time.time()*1000)}"
                body = page.evaluate(JS, u)
                if "ErrorCode,10103" in body:  # それでも拒否されたら「◯名」を押して出る一覧を読む
                    c = page.locator("[id^=simpleReplyUserCount-bulletin-]")
                    if c.count():
                        c.first.click()
                        time.sleep(1.2)
                        body = "##CLICK\n" + page.inner_text("body").split("サイボウズ Office", 1)[0]
                    else:
                        body = "##NONE"
            except Exception as e:
                ng += 1
                out.append(f"##POST bid={bid}\n##ERROR {type(e).__name__}")
                continue
            out.append(f"##POST bid={bid}\n{body}")
        browser.close()
    text = "\n".join(out)
    print(f"読んだ投稿 {len(out)}件・失敗 {ng}件・文字数 {len(text)}")
    base.encrypt_and_print("confirms", text)


if __name__ == "__main__":
    main()
