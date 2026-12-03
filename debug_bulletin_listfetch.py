# -*- coding: utf-8 -*-
"""調査用（2026-12-04）：掲示を1件ずつ開かずに、一覧の画面から差出人・日付と「確認しました」の一覧が取れるか確かめる。
開くと院長の未読が既読になるおそれがあるため。読み取りのみ・暗号化出力。
"""
import re
import time
from playwright.sync_api import sync_playwright

import dump_bulletin as db
base = db.base
JS = """async (u) => { const r = await fetch(u, {credentials: 'same-origin', headers: {'X-Requested-With': 'XMLHttpRequest'}}); return await r.text(); }"""


def main():
    out = []
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page()
        base.login(page)
        ag = re.match(r"(https://[^/]+)", page.url)[1] + "/o/ag.cgi"
        db.goto(page, f"{ag}?page=BulletinIndex")
        txt = page.inner_text("body")
        out.append("=== 一覧の本文（先頭）===\n" + txt[:3000])
        links = db.links_of(page)
        out.append("=== 一覧のリンク ===\n" + "\n".join(f"{l['t'][:40]} | {l['h']}" for l in links if "Bulletin" in l["h"])[:4000])
        # 一覧の表の1行目のHTML
        out.append("=== 表のHTML（先頭）===\n" + page.evaluate("() => { const t=[...document.querySelectorAll('tr')].filter(r=>r.innerHTML.includes('BulletinView')); return t.slice(0,3).map(r=>r.outerHTML).join('\\n----\\n'); }")[:5000])
        bids = []
        for l in links:
            m = re.search(r"page=BulletinView.*?bid=(\d+)", l["h"])
            if m and m[1] not in bids:
                bids.append(m[1])
        for bid in bids[:3]:
            u = f"{ag}?page=AjaxXHRBulletinSimpleReplyUsers&bid={bid}&frid=0&encoding=utf-8&rnd={int(time.time()*1000)}"
            h = page.evaluate(JS, u)
            out.append(f"=== 一覧から fetch bid={bid} ===\n" + ("拒否 " + h.split("ErrorCode,")[1][:6] if "ErrorCode," in h else re.sub(r"<[^>]+>", " ", h)[:400]))
        browser.close()
    base.encrypt_and_print("listfetch", "\n".join(out))


if __name__ == "__main__":
    main()
