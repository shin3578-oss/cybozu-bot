# -*- coding: utf-8 -*-
"""サイボウズ掲示板の全投稿から「差出人・日時・コメント一覧」だけを取り出す（読み取りのみ・集計用）。

2026-12-03 院長指示：掲示板のコメントで誰が何回メンション（@宛先指定）したかを数える。
集計そのものは院長PCで行う。ここでは各投稿の見出し・差出人行・コメント一覧の画面テキストを
暗号化してログへ出すだけ（このリポジトリは公開＝ログは誰でも読めるため）。
鍵は dump_bulletin.py と同じ（秘密鍵は院長PCの _work/2026-11-16_医局の移転先探し/）。
サイボウズ側は一切変更しない（ログインして開くだけ）。
"""
import os
import re
import time
from playwright.sync_api import sync_playwright

import dump_bulletin as db  # 鍵の差し替え・一覧の集め方を借りる
base = db.base

MAX_VIEWS = int(os.environ.get("BULLETIN_MAX_VIEWS", "700"))
START = int(os.environ.get("BULLETIN_START", "0"))
TIME_BUDGET = int(os.environ.get("BULLETIN_MINUTES", "60")) * 60


def collect_views(page, index):
    """dump_bulletin.py と同じ幅優先で、全投稿のURLを同じ順に集める。"""
    seen_cat, queue = set(), [index]
    views, seen_view = [], set()
    while queue and len(seen_cat) < 120:
        url = queue.pop(0)
        if url in seen_cat:
            continue
        seen_cat.add(url)
        try:
            db.goto(page, url)
        except Exception as e:
            print("開けない一覧:", type(e).__name__)
            continue
        for l in db.links_of(page):
            h = l["h"]
            if "page=BulletinView" in h:
                key = re.sub(r"&(sp|Sp)=\d+", "", h)
                b = re.search(r"bid=(\d+)", key)
                b = b[1] if b else key
                if b not in seen_view:  # 「続きを見る」で同じ投稿が2回出るため bid で見る
                    seen_view.add(b)
                    views.append((l["t"], key))
            elif "page=BulletinIndex" in h and h not in seen_cat:
                queue.append(h)
    return views


def comment_part(body):
    """画面テキストから、見出し行・差出人行・コメント一覧以降だけを残す。"""
    keep = []
    lines = body.splitlines()
    for i, ln in enumerate(lines):
        if ln.startswith("差出人"):
            keep.append(ln)
    if "コメント一覧" in body:
        keep.append(body.split("コメント一覧", 1)[1].split("最新一覧へ", 1)[0])
    return "\n".join(keep)


def main():
    t0 = time.time()
    out = []
    pages_more = 0
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page()
        base.login(page)
        m = re.match(r"(https://[^/]+)", page.url)
        index = f"{m[1]}/o/ag.cgi?page=BulletinIndex"
        views = collect_views(page, index)
        print(f"投稿 {len(views)}件・今回 {START}件目から{MAX_VIEWS}件")
        done = 0
        for title, h in views[START:START + MAX_VIEWS]:
            if time.time() - t0 > TIME_BUDGET:
                out.append(f"##TIMEOUT {START + done}")
                break
            bid = re.search(r"bid=(\d+)", h)
            bid = bid[1] if bid else "?"
            try:
                db.goto(page, h)
                parts = [comment_part(page.inner_text("body"))]
                # コメントが多い投稿はページが分かれる。「次の◯件」のリンクを同じ投稿の中だけたどる
                seen = {h}
                for _ in range(30):
                    nxt = [l["h"] for l in db.links_of(page)
                           if re.search(r"次の\s*\d+\s*件", l["t"]) and f"bid={bid}" in l["h"] and l["h"] not in seen]
                    if not nxt:
                        break
                    seen.add(nxt[0])
                    pages_more += 1
                    db.goto(page, nxt[0])
                    parts.append(page.inner_text("body").split("コメント一覧", 1)[-1].split("最新一覧へ", 1)[0])
                out.append(f"##POST bid={bid}\t{title[:80]}\n" + "\n".join(parts))
            except Exception as e:
                out.append(f"##POST bid={bid}\t{title[:80]}\n##ERROR {type(e).__name__}")
            done += 1
        browser.close()
    text = "\n".join(out)
    print(f"読んだ投稿 {done}件・コメントの続きページ {pages_more}件・文字数 {len(text)}")
    base.encrypt_and_print("comments", text)


if __name__ == "__main__":
    main()
