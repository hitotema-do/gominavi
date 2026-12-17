"""「大型ごみ料金しらべ」のページ（app/oogata/index.html）を、data/oogata_fee.json から作る。

中身は市の「大型ごみ収集運搬料金品目別一覧表」と「大型ごみ収集の予約・排出方法」を写したもの（推測で書かない）。
料金表を直したら、build_data.py → build_item_pages.py → このスクリプトの順に実行する。

    python scripts/build_oogata_page.py
"""
import json
import re
from pathlib import Path

from build_item_pages import BASE, e, page

ROOT = Path(__file__).resolve().parent.parent
APP = ROOT / "app"
OUT = APP / "oogata"
URL = f"{BASE}oogata/"


def ymd(s):
    y, m, d = (int(x) for x in s.split("-"))
    return f"{y}年{m}月{d}日"


HEAD = """<style>
.lead { font-size: 15px; }
.find { position: sticky; top: 0; z-index: 2; background: var(--bg); padding: 8px 0; margin: 0 0 4px; }
.find input { width: 100%; font: inherit; font-size: 17px; padding: 12px 14px; border: 2px solid var(--accent); border-radius: 10px; background: var(--card); color: var(--ink); }
.hit { font-size: 13px; color: var(--sub); margin: 4px 0 0; min-height: 1.5em; }
.fees { width: 100%; border-collapse: collapse; margin: 0 0 8px; }
.fees th, .fees td { padding: 8px 0; border-bottom: 1px solid var(--line); vertical-align: top; }
.fees th { width: auto; font-weight: 400; padding-right: 10px; }
.fees th small { display: block; color: var(--sub); font-size: 13px; }
.fees td { text-align: right; white-space: nowrap; font-weight: 700; }
.fees td small { display: block; font-weight: 400; color: var(--sub); font-size: 13px; }
.grp[hidden], .fees tr[hidden] { display: none; }
.steps { counter-reset: s; list-style: none; padding: 0; }
.steps > li { position: relative; padding: 0 0 6px 40px; margin: 0 0 12px; }
.steps > li::before { counter-increment: s; content: counter(s); position: absolute; left: 0; top: 0; width: 28px; height: 28px; border-radius: 50%; background: var(--accent); color: var(--bg); font-weight: 700; text-align: center; line-height: 28px; }
.steps strong { display: block; }
.steps ul { margin: 4px 0 0; padding-left: 1.2em; font-size: 15px; }
.ex { font-size: 15px; }
</style>
<script type="application/ld+json">
{faq}
</script>"""

SCRIPT = """<script>
(function () {
  var q = document.getElementById("q"), hit = document.getElementById("hit");
  var rows = [].slice.call(document.querySelectorAll(".fees tr[data-k]"));
  var grps = [].slice.call(document.querySelectorAll(".grp"));
  // ひらがな・カタカナ、全角・半角、空白の違いを無視して比べる
  function norm(s) {
    return s.normalize("NFKC").toLowerCase().replace(/\\s+/g, "")
      .replace(/[\\u30a1-\\u30f6]/g, function (c) { return String.fromCharCode(c.charCodeAt(0) - 0x60); });
  }
  rows.forEach(function (r) { r._k = norm(r.getAttribute("data-k")); });
  function run() {
    var v = norm(q.value), n = 0;
    rows.forEach(function (r) { var ok = !v || r._k.indexOf(v) >= 0; r.hidden = !ok; if (ok) n++; });
    grps.forEach(function (g) { g.hidden = !!v && !g.querySelector("tr[data-k]:not([hidden])"); });
    hit.innerHTML = !v ? "" : n ? n + "件あります。"
      : "表に見つかりませんでした。表に品目名がないものは、下の「その他の品目」（大きさで250円〜1,250円）の料金です。";
    if (v && !n) { var o = document.getElementById("g-other"); o.hidden = false; o.querySelectorAll("tr").forEach(function (r) { r.hidden = false; }); }
  }
  q.addEventListener("input", run);
  var p = new URLSearchParams(location.search).get("q");
  if (p) { q.value = p; run(); }
})();
</script>"""


def main():
    fee = json.loads((ROOT / "data" / "oogata_fee.json").read_text(encoding="utf-8"))
    table = fee["table"]

    # 検索の言い換え：ゴミナビの品目名から、その品目が結びついている表の行に名前を足す
    extra = {}
    for name, m in fee["items"].items():
        word = re.sub(r"[()（）]", " ", name)
        for key in m["t"]:
            n, _, s = key.partition("|")
            for i, r in enumerate(table):
                hit = r["g"].startswith("その他の品目") if key == "*" else (r["n"] == n and (not s or r.get("s") == s))
                if hit:
                    extra.setdefault(i, set()).add(word)

    groups = []
    for i, r in enumerate(table):
        if not groups or groups[-1][0] != r["g"]:
            groups.append((r["g"], []))
        groups[-1][1].append((i, r))

    body = ['  <p class="crumb"><a href="../">広島市ゴミナビ</a> ＞ 大型ごみ料金しらべ</p>',
            "  <h1>広島市の大型ごみ（粗大ごみ）料金しらべ</h1>",
            '  <p class="lead">捨てたいものの名前を入れると、1個あたりの手数料が分かります。'
            f'広島市の「<a href="{fee["source"]}" rel="noopener">大型ごみ収集運搬料金品目別一覧表</a>」'
            f'（{ymd(fee["updated"])}更新）をもとに、ひとてま堂がまとめました（{ymd(fee["checked"])}確認）。</p>',
            '  <div class="find"><input id="q" type="search" placeholder="例：ソファー、たんす、自転車" aria-label="品目名で探す" enterkeyhint="search">'
            '<p class="hit" id="hit" role="status"></p></div>']

    for g, rows in groups:
        gid = ' id="g-other"' if g.startswith("その他の品目") else ""
        kaden = g.startswith("家電")
        body.append(f'  <section class="grp"{gid}><h2>{e(g)}</h2>')
        if kaden:
            body.append('  <p class="small">市に収集を頼むときは、手数料のほかに家電リサイクル料金がかかります。'
                        'お店に引き取ってもらう、自分で指定の場所に持ち込む方法もあります。</p>')
        body.append('  <table class="fees">')
        for i, r in rows:
            k = " ".join([r["n"], r.get("s", ""), *sorted(extra.get(i, []))])
            sub = f'<small>{e(r["s"])}</small>' if r.get("s") else ""
            rec = f'<small>＋リサイクル料金 {e(r["r"])}</small>' if r.get("r") else ""
            body.append(f'    <tr data-k="{e(k)}"><th>{e(r["n"])}{sub}</th><td>{r["f"]:,}円{rec}</td></tr>')
        body.append("  </table>")
        if kaden:
            body.append(f'  <p class="small">{e(fee["recycle_note"])}。</p>')
        body.append("  </section>")

    body += [
        "  <h2>大きさの測り方</h2>",
        "  <p>げた箱・食器棚・本棚・たんす・物置などは、<strong>正面から見た幅と高さを足した長さ</strong>で料金が決まります。"
        "たとえば幅90cm・高さ180cmの食器棚は、合計2.7mなので1,000円です。予約の前に測っておきましょう。</p>",
        "  <h2>出し方（予約から収集まで）</h2>",
        '  <ol class="steps">',
        "    <li><strong>大型ごみ受付センターに予約する</strong><ul>"
        '<li><a href="https://ogatagomi.city.hiroshima.lg.jp/eco/view/hiroshima/top.html" rel="noopener">インターネット</a>・LINE（ウェブチャット）は24時間受付。収集日の5日前まで</li>'
        "<li>電話 0570-082530 または 082-544-5300（平日9時〜18時）。収集日の3日前まで</li>"
        "<li>締め切りは、土日祝などの休みを除いて数えます。年末年始（12月29日〜1月3日）と8月6日は電話受付がお休み</li>"
        "<li>1回に予約できるのは10点まで（同じ品目は5点まで）、手数料の合計3,000円までです（家電リサイクルの対象は1点1,000円として数えます）</li>"
        "<li>予約のときに、収集日・出す場所・手数料・受付番号を教えてもらえます</li></ul></li>",
        "    <li><strong>手数料を払う</strong><ul>"
        "<li>市内のコンビニやスーパーなどで納付券（シール）を買います。納付券は250円と1,000円の2種類。領収証は収集が終わるまでとっておきます</li>"
        "<li>インターネット・LINEで予約した人は、キャッシュレス払いもできます</li></ul></li>",
        "    <li><strong>収集日の朝8時30分までに出す</strong><ul>"
        "<li>納付券に受付番号か名前を書いて貼り、予約のときに決めた場所に出します</li>"
        "<li>キャッシュレス払いの人は、受付番号（4けた）と収集日を書いた紙（A5〜A4くらい。裏紙でも可）をテープで貼ります</li>"
        "<li>火事のおそれがあるので、収集日より前の日には出さないでください</li>"
        "<li>追加・取り消しは、収集日の前日（休みを除く）の18時までに受付センターへ</li></ul></li>",
        "  </ol>",
        '  <div class="box ex"><p><strong>例：3人掛けのソファーと、1人用のソファーを出すとき</strong></p>'
        "<p>1,250円＋500円＝1,750円 → 1,000円の納付券1枚と、250円の納付券3枚</p>"
        '<p class="small">納付券は、それぞれの大型ごみに貼ります。金額が足りないと収集されません。</p></div>',
        "  <h2>知っておくと便利なこと</h2>",
        "  <ul>",
        "    <li>自分で持ち込むと、処分は無料です：安佐南工場 大型ごみ破砕処理施設（安佐南区伴北四丁目3990／082-848-1114）。土日祝・年末年始・8月6日は休み</li>",
        "    <li>家庭用パソコンとディスプレイは、市では回収しません</li>",
        "    <li>生活保護などを受けている世帯は、手数料が免除になる制度があります</li>",
        "    <li>あなたの町の大型ごみの収集日は、ゴミナビで町名を選ぶと分かります</li>",
        "  </ul>",
        '  <p><a class="btn" href="../?from=oogata">ゴミナビで大型ごみの日を見る</a></p>',
        f'  <p class="small">出典：広島市「<a href="{fee["source"]}" rel="noopener">大型ごみ収集運搬料金品目別一覧表</a>」'
        f'「<a href="{fee["how_source"]}" rel="noopener">大型ごみ収集の予約・排出方法</a>」（どちらも{ymd(fee["updated"])}更新）。'
        "料金が変わることがあります。予約のときに受付センターで確かめてください。</p>",
        SCRIPT,
    ]

    def ans(names):
        rs = [r for r in table if r["n"] in names]
        return "、".join(f'{r["n"]}' + (f'（{r["s"]}）' if r.get("s") else "") + f'は{r["f"]:,}円' for r in rs)

    faq = {
        "@context": "https://schema.org", "@type": "FAQPage",
        "mainEntity": [
            {"@type": "Question", "name": "広島市の大型ごみ（粗大ごみ）の料金はいくらですか？",
             "acceptedAnswer": {"@type": "Answer", "text": "品目と大きさで決まり、1個250円〜1,250円です。エアコン・テレビ・冷蔵庫・洗濯機など家電リサイクル法の対象は、市が収集すると1台3,000円（ほかにリサイクル料金）です。"}},
            {"@type": "Question", "name": "ソファーを大型ごみに出すといくらですか？",
             "acceptedAnswer": {"@type": "Answer", "text": ans({"いす（ソファー）"}) + "です。"}},
            {"@type": "Question", "name": "大型ごみの手数料はどうやって払いますか？",
             "acceptedAnswer": {"@type": "Answer", "text": "大型ごみ受付センターで予約したあと、市内のコンビニやスーパーなどで納付券（250円・1,000円）を買って貼ります。インターネットやLINEで予約した場合は、キャッシュレス払いもできます。"}},
        ],
    }
    head = HEAD.replace("{faq}", json.dumps(faq, ensure_ascii=False, indent=1))

    OUT.mkdir(exist_ok=True)
    html = page(
        "広島市の粗大ごみ（大型ごみ）料金一覧｜品目別の手数料と出し方｜広島市ゴミナビ",
        "広島市の大型ごみ（粗大ごみ）の手数料を、品目名から調べられます。ソファー500円〜1,250円、自転車500円、たんすは大きさで500円〜1,250円など。予約のしかた、納付券の買い方、出し方もまとめました（非公式）。",
        URL, "\n".join(body), head)
    # 数え係のページ名（「index」だと品目一覧と見分けられないため。町名ページ・年末年始のページと同じやり方）
    counter_page = 'var page = decodeURIComponent(location.pathname.split("/").pop().replace(/\\.html$/, "")) || "index";'
    assert counter_page in html
    (OUT / "index.html").write_text(html.replace(counter_page, 'var page = "大型ごみ料金";', 1), encoding="utf-8")

    # サイトマップに足す（品目ページの作り直しでも残る）
    sm = APP / "sitemap.xml"
    t = sm.read_text(encoding="utf-8")
    if URL not in t:
        t = t.replace("</urlset>", f"  <url>\n    <loc>{URL}</loc>\n  </url>\n</urlset>")
        sm.write_text(t, encoding="utf-8")
        sm.with_suffix(".txt").write_text("\n".join(re.findall(r"<loc>(.*?)</loc>", t)) + "\n", encoding="utf-8")
    print(f"大型ごみ料金しらべ：{len(table)} 行 → {OUT / 'index.html'}")


if __name__ == "__main__":
    main()
