"""住所から、ゴミナビの町（町名ごとのページ）を見つける。ゴミナビと保育園マップをつなぐため（100案の11位）。

同じ中身を gominavi と hoikuen-map の両方の scripts/ に置いている。直すときは両方を直す。
決めきれないときは None を返す（推測で結びつけない）:
- 「温品五丁目(3,21…番街区)」「温品町(県道西側)」のように、同じ町が道や番地で分かれている町
- 町名の直後が番地（数字）・「字」・「番」でないもの（「〇〇町」と「〇〇町△△」の取り違えを防ぐ）
"""
import re

_KAN = "〇一二三四五六七八九"


def _kan(n):
    n = int(n)
    if n < 10:
        return _KAN[n]
    t, o = divmod(n, 10)
    return ("" if t == 1 else _KAN[t]) + "十" + (_KAN[o] if o else "")


def _norm(address, ward):
    a = address.strip()
    if a.startswith("広島市"):
        a = a[3:]
    if not a.startswith(ward):
        return None
    a = a[len(ward):]
    a = re.sub(r"([0-9０-９]+)丁目", lambda m: _kan(m.group(1).translate(str.maketrans("０１２３４５６７８９", "0123456789"))) + "丁目", a)
    return a


def find_town(address, ward, towns):
    """address（例「広島市中区舟入幸町23-11」）、ward（「中区」）、towns（[{"id","n"}...]）→ 町 or None"""
    a = _norm(address, ward)
    if not a:
        return None
    # 「安佐町大字飯室」は「安佐町飯室」の町、「白木町大字三田」は「白木町」の町。両方の読み方で探す
    rests = {a.replace("大字", ""), a.replace("大字", "字")}
    hits = [t for t in towns for rest in rests
            if "(" not in t["n"] and "（" not in t["n"] and rest.startswith(t["n"])
            and (len(rest) == len(t["n"]) or re.match(r"[0-9０-９字番\-－]", rest[len(t["n"])]))]
    if not hits:
        return None
    return max(hits, key=lambda t: len(t["n"]))
