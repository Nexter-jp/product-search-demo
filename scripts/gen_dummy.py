"""
ダミーCSV生成スクリプト（商品検索アプリ 公開デモ版）

生成するファイル:
  - samples/dummy_master.csv  (商品マスタ 500行・20列)
  - samples/dummy_history.csv (納品実績 200行・13列)

設計方針:
  - 完全架空名のみ使用（実在企業・実在商品と無関係）
  - 商品コードは6桁数字、前3桁=仕入先コードの構造を維持
  - 標準仕入先コードと商品コード前3桁は整合
  - 約50行（10%）は取扱終了日を過去日付に設定
  - JAN は 13桁数字、約20%は空セル
  - 金額カラムは生成しない（公開版では完全除外）

実行方法:
  cd 商品検索_公開版
  python scripts/gen_dummy.py
"""

from __future__ import annotations

import csv
import random
import sys
from datetime import date, timedelta
from pathlib import Path

# Windows コンソールで日本語を表示するため stdout/stderr を UTF-8 に
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8")

# ---- 設定 ----
SEED = 42
MASTER_ROWS = 500
HISTORY_ROWS = 200
DISCONTINUED_RATIO = 0.10        # 取扱終了済みの割合
JAN_BLANK_RATIO = 0.20           # JAN 空セル率
AUX_SUPPLIER_BLANK_RATIO = 0.60  # 補助仕入先の空セル率
SPEC_BLANK_RATIO = 0.30          # 規格 空セル率
MAKER_PARTNUM_BLANK_RATIO = 0.40  # 仕入先品番 空セル率
DESTINATION_BLANK_RATIO = 0.25   # 納品先 空セル率

# ---- 出力先 ----
ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "samples"
OUT_DIR.mkdir(parents=True, exist_ok=True)
MASTER_PATH = OUT_DIR / "dummy_master.csv"
HISTORY_PATH = OUT_DIR / "dummy_history.csv"

# ---- カラム定義 ----
MASTER_HEADERS = [
    "商品コード", "商品名", "略称", "カナ", "規格", "JAN",
    "メーカーコード", "メーカー名", "仕入先品番",
    "商品種別", "品群",
    "標準仕入先コード", "標準仕入先",
    "補助仕入先コード", "補助仕入先",
    "取扱開始日", "取扱終了日", "最終入庫日", "最終出庫日", "販売終了",
]

HISTORY_HEADERS = [
    "日付", "取引先コード", "取引先名", "納品先コード", "納品先名",
    "商品コード", "商品名", "規格", "数量", "単位",
    "担当者コード", "担当者名",
]

# ---- 完全架空名のプール ----
# 仕入先（メーカー）名 — 全て「ダミー」「サンプル」「テスト」「架空」等の接頭辞付き
SUPPLIERS = [
    ("100", "ダミー食品株式会社",   "ダミーショクヒン"),
    ("110", "サンプル製菓株式会社", "サンプルセイカ"),
    ("120", "テスト商事株式会社",   "テストショウジ"),
    ("130", "架空産業株式会社",     "カクウサンギョウ"),
    ("140", "デモ食品工業株式会社", "デモショクヒンコウギョウ"),
    ("150", "ダミー製粉株式会社",   "ダミーセイフン"),
    ("160", "サンプル乳業株式会社", "サンプルニュウギョウ"),
    ("170", "テスト飲料株式会社",   "テストインリョウ"),
    ("180", "架空調味料株式会社",   "カクウチョウミリョウ"),
    ("190", "デモ冷凍株式会社",     "デモレイトウ"),
    ("210", "ダミー水産株式会社",   "ダミースイサン"),
    ("220", "サンプル農産株式会社", "サンプルノウサン"),
    ("230", "テスト菓子株式会社",   "テストカシ"),
    ("240", "架空製油株式会社",     "カクウセイユ"),
    ("250", "デモ麺業株式会社",     "デモメンギョウ"),
    ("310", "ダミー化学株式会社",   "ダミーカガク"),
    ("320", "サンプル日用品株式会社", "サンプルニチヨウヒン"),
    ("330", "テスト紙業株式会社",   "テストシギョウ"),
    ("340", "架空雑貨株式会社",     "カクウザッカ"),
    ("350", "デモ容器株式会社",     "デモヨウキ"),
]

# 商品名のパーツ（架空の商品ジャンル）
PRODUCT_TEMPLATES = [
    # (商品種別, 品群, 商品名フォーマット, カナフォーマット, 規格候補, 単位)
    ("食品", "調味料", "サンプル醤油 {variant}",     "サンプルショウユ {variant}", ["500ml", "1L", "1.8L"], "本"),
    ("食品", "調味料", "ダミー味噌 {variant}",       "ダミーミソ {variant}",       ["500g", "750g", "1kg"], "個"),
    ("食品", "調味料", "テストソース {variant}",     "テストソース {variant}",     ["300ml", "500ml"], "本"),
    ("食品", "調味料", "架空ドレッシング {variant}", "カクウドレッシング {variant}", ["180ml", "250ml"], "本"),
    ("食品", "麺類",   "デモうどん {variant}",       "デモウドン {variant}",       ["3食入", "5食入"], "袋"),
    ("食品", "麺類",   "サンプルそば {variant}",     "サンプルソバ {variant}",     ["200g", "400g"], "袋"),
    ("食品", "麺類",   "ダミーパスタ {variant}",     "ダミーパスタ {variant}",     ["500g", "1kg"], "袋"),
    ("食品", "菓子",   "テストクッキー {variant}",   "テストクッキー {variant}",   ["12枚入", "18枚入"], "箱"),
    ("食品", "菓子",   "架空チョコレート {variant}", "カクウチョコレート {variant}", ["50g", "100g"], "枚"),
    ("食品", "菓子",   "デモせんべい {variant}",     "デモセンベイ {variant}",     ["8枚入", "16枚入"], "袋"),
    ("食品", "飲料",   "サンプル茶 {variant}",       "サンプルチャ {variant}",     ["350ml", "500ml", "2L"], "本"),
    ("食品", "飲料",   "ダミーコーヒー {variant}",   "ダミーコーヒー {variant}",   ["190g", "200g"], "缶"),
    ("食品", "飲料",   "テストジュース {variant}",   "テストジュース {variant}",   ["200ml", "1L"], "本"),
    ("食品", "冷凍",   "架空餃子 {variant}",         "カクウギョウザ {variant}",   ["12個入", "24個入"], "袋"),
    ("食品", "冷凍",   "デモピザ {variant}",         "デモピザ {variant}",         ["2枚入"], "袋"),
    ("食品", "冷凍",   "サンプル唐揚げ {variant}",   "サンプルカラアゲ {variant}", ["500g", "1kg"], "袋"),
    ("食品", "乳製品", "ダミー牛乳 {variant}",       "ダミーギュウニュウ {variant}", ["200ml", "500ml", "1L"], "本"),
    ("食品", "乳製品", "テストヨーグルト {variant}", "テストヨーグルト {variant}", ["100g", "400g"], "個"),
    ("食品", "加工食品", "架空ハム {variant}",       "カクウハム {variant}",       ["180g", "240g"], "パック"),
    ("食品", "加工食品", "デモソーセージ {variant}", "デモソーセージ {variant}",   ["120g", "200g"], "パック"),
    ("食品", "農産",   "サンプル米 {variant}",       "サンプルマイ {variant}",     ["2kg", "5kg", "10kg"], "袋"),
    ("食品", "農産",   "ダミー豆腐 {variant}",       "ダミートウフ {variant}",     ["300g", "400g"], "丁"),
    ("食品", "水産",   "テストかまぼこ {variant}",   "テストカマボコ {variant}",   ["180g", "240g"], "本"),
    ("日用品", "紙類", "架空ティッシュ {variant}",   "カクウティッシュ {variant}", ["5箱入"], "セット"),
    ("日用品", "紙類", "デモトイレット {variant}",   "デモトイレット {variant}",   ["12ロール"], "パック"),
    ("日用品", "紙類", "サンプルキッチン {variant}", "サンプルキッチン {variant}", ["2ロール"], "パック"),
    ("日用品", "洗剤", "ダミー洗剤 {variant}",       "ダミーセンザイ {variant}",   ["500g", "800g"], "本"),
    ("日用品", "洗剤", "テスト柔軟剤 {variant}",     "テストジュウナンザイ {variant}", ["600ml", "1L"], "本"),
    ("日用品", "容器", "架空ラップ {variant}",       "カクウラップ {variant}",     ["22cm×50m", "30cm×50m"], "本"),
    ("日用品", "容器", "デモホイル {variant}",       "デモホイル {variant}",       ["25cm×8m"], "本"),
    ("日用品", "容器", "サンプル弁当箱 {variant}",   "サンプルベントウバコ {variant}", ["10個入"], "セット"),
]

VARIANTS = ["A", "B", "C", "甲", "乙", "丙", "標準", "業務用", "家庭用", "特選", "新", "薄口", "濃口", "辛口", "甘口"]

# 取引先・納品先（完全架空）
CUSTOMERS = [
    ("1001", "サンプル商店"),
    ("1002", "ダミーマート"),
    ("1003", "テストストア"),
    ("1004", "架空フード"),
    ("1005", "デモ食品センター"),
    ("1006", "サンプルキッチン"),
    ("1007", "ダミーレストラン"),
    ("1008", "テストホテル"),
    ("1009", "架空ケータリング"),
    ("1010", "デモ食堂"),
    ("1011", "サンプル給食"),
    ("1012", "ダミー弁当"),
    ("1013", "テスト惣菜"),
    ("1014", "架空カフェ"),
    ("1015", "デモベーカリー"),
]

DESTINATIONS = [
    ("01", "サンプル本店"),
    ("02", "ダミー支店"),
    ("03", "テスト営業所"),
    ("04", "架空工場"),
    ("05", "デモ倉庫"),
    ("06", "サンプル東支店"),
    ("07", "ダミー西支店"),
    ("08", "テスト南支店"),
    ("09", "架空北支店"),
    ("10", "デモ中央店"),
]

# 担当者名（完全架空・全員「テスト 太郎」で統一）
# ※ 業務改善デモとしての公開のため、実在しうる氏名を完全排除
STAFF = [
    ("S01", "テスト 太郎"),
    ("S02", "テスト 太郎"),
    ("S03", "テスト 太郎"),
    ("S04", "テスト 太郎"),
    ("S05", "テスト 太郎"),
    ("S06", "テスト 太郎"),
    ("S07", "テスト 太郎"),
    ("S08", "テスト 太郎"),
    ("S09", "テスト 太郎"),
    ("S10", "テスト 太郎"),
]

def fmt_date(d: date) -> str:
    return f"{d.year}/{d.month:02d}/{d.day:02d}"


def random_date_between(start: date, end: date, rng: random.Random) -> date:
    delta = (end - start).days
    return start + timedelta(days=rng.randint(0, max(0, delta)))


def generate_master(rng: random.Random) -> tuple[list[dict], dict]:
    """商品マスタを生成。戻り値: (行リスト, 商品コード→属性の辞書)"""
    today = date.today()
    rows: list[dict] = []
    product_index: dict[str, dict] = {}
    used_codes: set[str] = set()
    discontinued_target = int(MASTER_ROWS * DISCONTINUED_RATIO)
    discontinued_count = 0

    # 商品コードをユニークに、各仕入先ごとに分散して生成
    while len(rows) < MASTER_ROWS:
        supplier = rng.choice(SUPPLIERS)
        std_code, std_name, _ = supplier
        # 後ろ3桁をユニークに
        for _ in range(50):
            tail = rng.randint(1, 999)
            code = f"{std_code}{tail:03d}"
            if code not in used_codes:
                used_codes.add(code)
                break
        else:
            continue

        template = rng.choice(PRODUCT_TEMPLATES)
        category, group, name_fmt, kana_fmt, specs, _unit = template
        variant = rng.choice(VARIANTS)
        product_name = name_fmt.format(variant=variant)
        kana = kana_fmt.format(variant=variant)
        abbrev = product_name.replace("株式会社", "(株)")[:12]

        spec = "" if rng.random() < SPEC_BLANK_RATIO else rng.choice(specs)
        jan = "" if rng.random() < JAN_BLANK_RATIO else f"{rng.randint(4900000000000, 4999999999999)}"
        maker_code = f"{rng.randint(1000, 99999)}"
        maker_name = std_name  # 仕入先=メーカーの想定（小規模商品マスタの簡易化）
        maker_partnum = "" if rng.random() < MAKER_PARTNUM_BLANK_RATIO else f"P{rng.randint(1000, 99999)}"

        # 補助仕入先（空セル率高）
        if rng.random() < AUX_SUPPLIER_BLANK_RATIO:
            aux_code, aux_name = "", ""
        else:
            aux = rng.choice([s for s in SUPPLIERS if s[0] != std_code])
            aux_code, aux_name = aux[0], aux[1]

        # 取扱開始日: 過去10年〜1年前
        start_d = random_date_between(today - timedelta(days=365 * 10), today - timedelta(days=30), rng)
        # 最終入庫・出庫日: 取扱開始以降、空セル率10%
        last_in = "" if rng.random() < 0.1 else fmt_date(random_date_between(start_d, today, rng))
        last_out = "" if rng.random() < 0.1 else fmt_date(random_date_between(start_d, today, rng))

        # 取扱終了日: 約10%を過去日付に設定（残り行数に対する残り目標の比率で確率調整）
        end_d_str = ""
        is_discontinued = False
        need = discontinued_target - discontinued_count
        remain = MASTER_ROWS - len(rows)
        if need > 0 and rng.random() < need / max(1, remain):
            end_d = random_date_between(start_d + timedelta(days=30), today - timedelta(days=1), rng)
            end_d_str = fmt_date(end_d)
            is_discontinued = True
            discontinued_count += 1

        sales_end = "1" if is_discontinued and rng.random() < 0.4 else ""

        row = {
            "商品コード": code,
            "商品名": product_name,
            "略称": abbrev,
            "カナ": kana,
            "規格": spec,
            "JAN": jan,
            "メーカーコード": maker_code,
            "メーカー名": maker_name,
            "仕入先品番": maker_partnum,
            "商品種別": category,
            "品群": group,
            "標準仕入先コード": std_code,
            "標準仕入先": std_name,
            "補助仕入先コード": aux_code,
            "補助仕入先": aux_name,
            "取扱開始日": fmt_date(start_d),
            "取扱終了日": end_d_str,
            "最終入庫日": last_in,
            "最終出庫日": last_out,
            "販売終了": sales_end,
        }
        rows.append(row)
        product_index[code] = {
            "name": product_name,
            "spec": spec,
            "unit": _unit,
            "is_discontinued": is_discontinued,
            "start_date": start_d,
        }

    return rows, product_index


def generate_history(rng: random.Random, product_index: dict) -> list[dict]:
    """納品実績を生成。商品マスタの商品コードと整合。"""
    today = date.today()
    six_months_ago = today - timedelta(days=180)
    active_codes = [c for c, p in product_index.items() if not p["is_discontinued"]]

    rows: list[dict] = []
    for _ in range(HISTORY_ROWS):
        code = rng.choice(active_codes)
        prod = product_index[code]
        cust_code, cust_name = rng.choice(CUSTOMERS)
        if rng.random() < DESTINATION_BLANK_RATIO:
            dest_code, dest_name = "", ""
        else:
            dest_code, dest_name = rng.choice(DESTINATIONS)
        staff_code, staff_name = rng.choice(STAFF)
        d = random_date_between(six_months_ago, today, rng)
        qty = rng.randint(1, 100)
        unit = prod["unit"]

        rows.append({
            "日付": fmt_date(d),
            "取引先コード": cust_code,
            "取引先名": cust_name,
            "納品先コード": dest_code,
            "納品先名": dest_name,
            "商品コード": code,
            "商品名": prod["name"],
            "規格": prod["spec"],
            "数量": str(qty),
            "単位": unit,
            "担当者コード": staff_code,
            "担当者名": staff_name,
        })

    # 日付の新しい順に並べる
    rows.sort(key=lambda r: r["日付"], reverse=True)
    return rows


def write_csv(path: Path, headers: list[str], rows: list[dict]) -> None:
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=headers, quoting=csv.QUOTE_MINIMAL)
        writer.writeheader()
        for row in rows:
            writer.writerow(row)


def main() -> None:
    rng = random.Random(SEED)
    print(f"商品マスタを生成中... ({MASTER_ROWS}行)")
    master_rows, product_index = generate_master(rng)
    write_csv(MASTER_PATH, MASTER_HEADERS, master_rows)
    print(f"  → {MASTER_PATH.relative_to(ROOT)}")
    discontinued = sum(1 for p in product_index.values() if p["is_discontinued"])
    print(f"    （うち取扱終了: {discontinued}行）")

    print(f"納品実績を生成中... ({HISTORY_ROWS}行)")
    history_rows = generate_history(rng, product_index)
    write_csv(HISTORY_PATH, HISTORY_HEADERS, history_rows)
    print(f"  → {HISTORY_PATH.relative_to(ROOT)}")

    print()
    print("完了。商品検索.html にドラッグ＆ドロップして動作確認してください。")


if __name__ == "__main__":
    main()
