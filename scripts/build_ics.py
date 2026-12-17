"""ごみの日を、スマホのカレンダーに入れるためのファイル（.ics）を作る（100案の7位）。

app/data/ の収集日データ（アプリと同じもの）から、収集日のグループごとに1つ、
app/ics/<年度>/<区コード>-<グループ番号>.ics を作る。推測では書かない（データの日だけを入れる）。

- 年度ごとに別のフォルダにする。来年度はグループ番号の割り当てが変わることがあるため、
  去年のファイルを書き換えない（去年のファイルを登録した人に、別の町の日が出ないように）
- 1日1件の終日の予定にする（その日に大型ごみもあれば、名前を「・」でつなぐ）
- 年度の終わりの2週間前と最終日に、「4月からの分を登録し直して」のお知らせの予定を入れる（収集日ではない）
- build_data.py のあとに実行する

    python scripts/build_ics.py
"""
import datetime as dt
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
APP = ROOT / "app"
SITE = "https://hitotema-do.github.io/gominavi/"

# アプリの KINDS と同じ名前（カレンダーに出る名前）
NAMES = {
    "k": "可燃ごみ",
    "r": "リサイクルプラ・ペットボトル",
    "p": "その他プラ",
    "s": "資源ごみ・有害ごみ",
    "f": "不燃ごみ",
    "o": "大型ごみ（予約した人）",
}


def fold(line):
    """1行75バイトまで（カレンダーの決まり）。日本語の途中で切らない"""
    out, cur = [], b""
    for ch in line:
        b = ch.encode("utf-8")
        if len(cur) + len(b) > (75 if not out else 74):
            out.append(cur.decode("utf-8"))
            cur = b""
        cur += b
    out.append(cur.decode("utf-8"))
    return "\r\n ".join(out)


def text(s):
    return s.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")


def days_of(start, sched):
    """{日付: [種類の1文字, ...]}。アプリと同じ読み方（d の1文字＝その日の種類、o＝大型ごみの日の番号）"""
    out = {}
    for i, c in enumerate(sched["d"]):
        if c != "-":
            out.setdefault(start + dt.timedelta(i), []).append(c)
    for i in sched["o"]:
        out.setdefault(start + dt.timedelta(i), []).append("o")
    return dict(sorted(out.items()))


def build(ward, gid, sched, start, end, year, stamp, towns):
    fy = f"{start.year}年度"
    name = f"ごみの日 {ward['name']} {fy}（ゴミナビ）"
    town_note = "、".join(t["n"] for t in towns[:3]) + ("ほか" if len(towns) > 3 else "")
    desc = (f"広島市{ward['name']}（{town_note}）のごみの収集日です（{start:%Y/%m/%d}〜{end:%Y/%m/%d}）。"
            "広島市の収集日程表をもとにした非公式のものです。")
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//hitotema-do//gominavi//JA", "CALSCALE:GREGORIAN",
             "METHOD:PUBLISH", f"X-WR-CALNAME:{text(name)}", f"X-WR-CALDESC:{text(desc)}", "X-WR-TIMEZONE:Asia/Tokyo",
             "REFRESH-INTERVAL;VALUE=DURATION:P1D", "X-PUBLISHED-TTL:P1D"]
    ev_desc = text("朝8時30分までに出す（ゴミナビ）")
    for day, kinds in days_of(start, sched).items():
        nxt = day + dt.timedelta(1)
        lines += ["BEGIN:VEVENT",
                  f"UID:{year}-{ward['code']}-{gid}-{day:%Y%m%d}@hitotema-do.github.io",
                  f"DTSTAMP:{stamp}",
                  f"DTSTART;VALUE=DATE:{day:%Y%m%d}",
                  f"DTEND;VALUE=DATE:{nxt:%Y%m%d}",
                  f"SUMMARY:{text('・'.join(NAMES[k] for k in kinds))}",
                  f"DESCRIPTION:{ev_desc}",
                  "TRANSP:TRANSPARENT",
                  "END:VEVENT"]
    # 年度の終わりのお知らせ（このファイルは年度で終わるので、来年度の分を登録し直してもらう）。収集日ではない
    for day in (end - dt.timedelta(14), end):
        lines += ["BEGIN:VEVENT",
                  f"UID:{year}-{ward['code']}-{gid}-notice-{day:%Y%m%d}@hitotema-do.github.io",
                  f"DTSTAMP:{stamp}",
                  f"DTSTART;VALUE=DATE:{day:%Y%m%d}",
                  f"DTEND;VALUE=DATE:{day + dt.timedelta(1):%Y%m%d}",
                  f"SUMMARY:{text('【お知らせ】4月からのごみの日はゴミナビで登録し直してください')}",
                  f"DESCRIPTION:{text(f'このカレンダーは{end.month}月{end.day}日までの分です。新しい年度の分は、ゴミナビの町のページから登録できます：' + SITE + 'machi/?from=ics')}",
                  "TRANSP:TRANSPARENT",
                  "END:VEVENT"]
    lines.append("END:VCALENDAR")
    return "\r\n".join(fold(l) for l in lines) + "\r\n"


def main():
    W = json.loads((APP / "data" / "wards.json").read_text(encoding="utf-8"))
    year = W["year"]
    out = APP / "ics" / year
    out.mkdir(parents=True, exist_ok=True)
    for old in out.glob("*.ics"):
        old.unlink()
    count = 0
    for w in W["wards"]:
        data = json.loads((APP / "data" / f"{w['code']}.json").read_text(encoding="utf-8"))
        start, end = dt.date.fromisoformat(data["start"]), dt.date.fromisoformat(data["end"])
        stamp = f"{start:%Y%m%d}T000000Z"  # 作り直しても中身が変わらないよう、日付は年度の初日に固定
        for gid, sched in data["groups"].items():
            towns = sorted((t for t in w["towns"] if str(t["g"]) == gid), key=lambda t: t["y"])
            if not towns:
                continue
            (out / f"{w['code']}-{gid}.ics").write_text(build(w, gid, sched, start, end, year, stamp, towns), encoding="utf-8", newline="")
            count += 1
    print(f"カレンダー用のファイル {count} 個を作りました（{out}）")


if __name__ == "__main__":
    main()
