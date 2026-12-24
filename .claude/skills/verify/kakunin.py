"""ゴミナビの画面の確認。使い方: python .claude/skills/verify/kakunin.py
スマホの幅で実際に動かし、だめな所があれば終了コード1で終わる。写真は一時フォルダに置く。
外への通信はすべて止める（数え係・アクセス解析に数えられないように）。
"""
import functools
import http.server
import json
import re
import sys
import tempfile
import threading
from datetime import date, datetime, timedelta
from pathlib import Path

from playwright.sync_api import sync_playwright

sys.stdout.reconfigure(encoding="utf-8")
APP = Path(__file__).resolve().parents[3] / "app"
OUT = Path(tempfile.mkdtemp(prefix="gominavi-kakunin-"))
KINDS = ["可燃ごみ", "リサイクルプラ・ペットボトル", "その他プラ", "資源ごみ・有害ごみ", "不燃ごみ"]
bad = []


def check(name, ok, detail=""):
    print(("よし　" if ok else "だめ　") + name + (f"：{detail}" if detail and not ok else ""))
    if not ok:
        bad.append(name)


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


class Server(http.server.ThreadingHTTPServer):
    def handle_error(self, *a):
        pass  # 画面を切り替えたときに読み込みが途中で切れるのは、いつものこと


server = Server(("127.0.0.1", 0), functools.partial(Quiet, directory=str(APP)))
threading.Thread(target=server.serve_forever, daemon=True).start()
BASE = f"http://127.0.0.1:{server.server_port}/"


def launch(p):
    for ch in (None, "msedge", "chrome"):
        try:
            return p.chromium.launch(channel=ch) if ch else p.chromium.launch()
        except Exception:
            continue
    sys.exit("ブラウザが見つかりません（SKILL.md の「ブラウザが見つからないと出たら」を見る）")


def new_page(b, when, errors):
    c = b.new_context(viewport={"width": 375, "height": 812}, locale="ja-JP", timezone_id="Asia/Tokyo",
                      service_workers="block")
    c.set_default_timeout(8000)
    c.route("**/*", lambda r: r.continue_() if r.request.url.startswith(BASE) else r.abort())
    g = c.new_page()
    g.clock.set_fixed_time(when)
    g.on("pageerror", lambda e: errors.append(str(e)))
    g.on("response", lambda r: errors.append(f"{r.status} {r.url}") if r.status >= 400 else None)
    return g


def overflow(g):
    return g.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth")


def ics_days(year, ward, group):
    """カレンダー用ファイルから、日付→ごみの種類（画面とは別のプログラムが作ったものなので、突き合わせになる）"""
    text = (APP / "ics" / year / f"{ward}-{group}.ics").read_text(encoding="utf-8").replace("\r", "").replace("\n ", "")
    out = {}
    for ev in text.split("BEGIN:VEVENT")[1:]:
        d, s = re.search(r"DTSTART;VALUE=DATE:(\d{8})", ev), re.search(r"SUMMARY:(.*)", ev)
        if d and s:
            out.setdefault(d[1], set()).update(k for k in KINDS if k in s[1])
    return out


def main():
    wards = json.loads((APP / "data/wards.json").read_text(encoding="utf-8"))
    year, wards = wards["year"], wards["wards"]
    span = json.loads((APP / "data" / f"{wards[0]['code']}.json").read_text(encoding="utf-8"))
    start, end = date.fromisoformat(span["start"]), date.fromisoformat(span["end"])
    at = lambda d: f"{d.isoformat()}T10:00:00+09:00"
    today = min(max(date.today(), start), end)

    with sync_playwright() as p:
        b = launch(p)

        # 1. はじめての人の流れ
        err = []
        g = new_page(b, at(today), err)
        g.goto(BASE)
        g.locator("#wards button").first.wait_for()
        check("区のボタンが8つ", g.locator("#wards button").count() == 8)
        g.screenshot(path=OUT / "1_ku.png")
        g.locator("#wards button").first.click()
        g.locator("#towns button").first.click()
        g.locator("#days .day").first.wait_for()
        check("町を選ぶと、明日・あさってが出る", g.locator("#days .day").count() >= 2)
        check("1週間の予定が7日分", g.locator("#week .wd").count() == 7)
        check("トップがはみ出していない", overflow(g) <= 0, f"{overflow(g)}px")
        g.screenshot(path=OUT / "2_top.png", full_page=True)
        g.reload()
        g.locator("#days .day").first.wait_for()
        check("開き直しても、選んだ町を覚えている", g.locator("#setup").is_hidden())
        for q, want in [("傘", "不燃ごみ"), ("電池", "有害ごみ"), ("粗大ごみ", "大型ごみ"), ("ほげほげ", "見つかりません")]:
            g.fill("#q", q)
            g.wait_for_timeout(300)
            check(f"「{q}」で検索", want in g.inner_text("#results"), g.inner_text("#results")[:60])
            check(f"「{q}」の結果がはみ出していない", overflow(g) <= 0, f"{overflow(g)}px")
            if q == "傘":
                g.screenshot(path=OUT / "3_kensaku.png")
        g.click("#clear")
        g.click("#openCal")
        check("月のカレンダーが出る", g.locator("#cal .c .n").count() >= 28)
        g.screenshot(path=OUT / "4_calendar.png")
        g.click("#closeCal")
        g.click("#lang")
        g.wait_for_timeout(300)
        en = g.inner_text("#main")
        check("英語に切り替わる", "Tomorrow" in en and "明日" not in en)
        check("英語でもはみ出していない", overflow(g) <= 0, f"{overflow(g)}px")
        g.screenshot(path=OUT / "5_english.png", full_page=True)
        check("流れの中でエラーが出ていない", not err, " / ".join(err[:3]))
        g.context.close()

        # 2. 8区×大事な日で、画面の収集日とカレンダー用ファイルを突き合わせる
        days = {"今日": today, "年末": date(start.year, 12, 28), "年始": date(start.year + 1, 1, 2),
                "年度の終わり": end - timedelta(days=6)}
        for label, d in days.items():
            err, miss = [], []
            g = new_page(b, at(d), err)
            for w in wards:
                t = w["towns"][len(w["towns"]) // 2]
                g.goto(BASE)
                g.evaluate("localStorage.clear()")
                g.goto(f"{BASE}?area={w['code']}-{t['id']}")
                g.locator("#week .wd").first.wait_for()
                want = ics_days(year, w["code"], t["g"])
                shown = g.locator("#week .wd .sr-only").all_inner_texts()
                if len(shown) != 7:
                    miss.append(f"{w['name']} {len(shown)}日分しかない")
                for i, text in enumerate(shown):
                    x = d + timedelta(days=i)
                    have = {k for k in KINDS if k in text}
                    if x > end:
                        continue
                    if f"{x.month}月{x.day}日" not in text or have != want.get(x.strftime("%Y%m%d"), set()):
                        miss.append(f"{w['name']} {t['n']} {text}")
            check(f"8区の収集日が合う（{label} {d}）", not miss and not err, " / ".join((miss + err)[:3]))
            g.screenshot(path=OUT / f"6_{d}.png", full_page=True)
            g.context.close()

        # 3. ほかのページ
        first = lambda f: next(x.name for x in sorted((APP / f).glob("*.html")) if x.name != "index.html")
        pages = ["about.html", "privacy.html", "contact.html", "hitotema.html", "hikkoshi/", "nenmatsu/", "oogata/",
                 "gomi/", "gomi/" + first("gomi"), "machi/", "machi/" + first("machi")]
        for path in pages:
            err = []
            g = new_page(b, at(today), err)
            g.goto(BASE + path)
            o = overflow(g)
            check(f"ページ {path}", o <= 0 and not err and bool(g.locator("h1").count()), f"はみ出し{o}px {err[:2]}")
            g.screenshot(path=OUT / f"7_{re.sub(r'[^a-z0-9]+', '_', path)}.png")
            g.context.close()
        b.close()

    print(f"\n写真の置き場：{OUT}")
    print(f"だめ {len(bad)}件：" + "、".join(bad) if bad else "すべてよし")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
