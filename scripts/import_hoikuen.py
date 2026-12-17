"""保育園マップ（hoikuen-map）から、園の名前・住所・ページ番号を写してくる（100案の11位）。

町のページの「この町にある保育園・こども園」に使う。空きの人数は写さない（毎月変わるので、保育園マップで見てもらう）。
保育園マップのリポジトリがとなりのフォルダにある前提。違う場所なら引数で渡す。

    python scripts/import_hoikuen.py [../hoikuen-map]
    python scripts/build_town_pages.py
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
src = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT.parent / "hoikuen-map"
js = (src / "web" / "data.js").read_text(encoding="utf-8")
info = json.loads(re.search(r"window.DATA_INFO = (\{.*?\});", js).group(1))
fac = json.loads(re.search(r"window.FACILITIES = (\[.*\]);", js, re.S).group(1))
ids = json.loads((src / "data" / "en_ids.json").read_text(encoding="utf-8"))["en"]

out = []
for f in fac:
    reg = ids.get(f"{f['ward']}|{f['name']}")
    if not reg:
        raise SystemExit(f"園の番号がありません：{f['ward']} {f['name']}（保育園マップで build_facility_pages.py を先に動かす）")
    addrs = [f["address"]] + ([f["over3"]["address"]] if f.get("over3") else [])
    out.append({"id": reg["id"], "name": f["name"], "type": f["type"], "ward": f["ward"], "addresses": addrs})
out.sort(key=lambda x: x["id"])
dst = ROOT / "data" / "hoikuen_facilities.json"
dst.write_text(json.dumps({"asOf": info["asOf"], "facilities": out}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
print(f"{len(out)} 施設を写しました（{info['asOf']}時点、{dst}）")
