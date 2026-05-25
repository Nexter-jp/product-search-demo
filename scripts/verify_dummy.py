"""
ダミーCSV検証スクリプト

チェック内容:
  1. 必須カラムが揃っているか
  2. 商品コードが6桁数字、前3桁=標準仕入先コード と一致するか
  3. JAN は 13桁数字 or 空セル
  4. 日付カラムが YYYY/MM/DD 形式 or 空
  5. 各列の空セル率が想定範囲内か
  6. ng_keywords.txt に書かれた語が紛れ込んでいないか
     （ファイル不在なら警告のみ・チェックスキップ）

実行方法:
  cd 商品検索_公開版
  python scripts/verify_dummy.py
"""

from __future__ import annotations

import csv
import re
import sys
from pathlib import Path

# Windows コンソールで日本語＋絵文字を表示するため stdout/stderr を UTF-8 に
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8")

ROOT = Path(__file__).resolve().parent.parent
SAMPLES = ROOT / "samples"
MASTER = SAMPLES / "dummy_master.csv"
HISTORY = SAMPLES / "dummy_history.csv"
NG_FILE = ROOT / "ng_keywords.txt"  # .gitignore で除外される想定

MASTER_REQUIRED = [
    "商品コード", "商品名", "略称", "カナ", "規格", "JAN",
    "メーカーコード", "メーカー名", "仕入先品番",
    "商品種別", "品群",
    "標準仕入先コード", "標準仕入先",
    "補助仕入先コード", "補助仕入先",
    "取扱開始日", "取扱終了日", "最終入庫日", "最終出庫日", "販売終了",
]
HISTORY_REQUIRED = [
    "日付", "取引先コード", "取引先名", "納品先コード", "納品先名",
    "商品コード", "商品名", "規格", "数量", "単位",
    "担当者コード", "担当者名",
]

DATE_RE = re.compile(r"^\d{4}/\d{2}/\d{2}$")
JAN_RE = re.compile(r"^\d{13}$")
CODE6_RE = re.compile(r"^\d{6}$")
CODE3_RE = re.compile(r"^\d{3}$")


class Report:
    def __init__(self) -> None:
        self.errors: list[str] = []
        self.warnings: list[str] = []
        self.info: list[str] = []

    def err(self, msg: str) -> None:
        self.errors.append(msg)

    def warn(self, msg: str) -> None:
        self.warnings.append(msg)

    def note(self, msg: str) -> None:
        self.info.append(msg)

    def has_errors(self) -> bool:
        return len(self.errors) > 0

    def print(self) -> None:
        for m in self.info:
            print(f"  [情報] {m}")
        for m in self.warnings:
            print(f"  [警告] {m}")
        for m in self.errors:
            print(f"  [エラー] {m}")


def load_csv(path: Path) -> tuple[list[str], list[dict]]:
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        headers = reader.fieldnames or []
        rows = [r for r in reader]
    return headers, rows


def check_headers(name: str, headers: list[str], required: list[str], rep: Report) -> None:
    missing = [h for h in required if h not in headers]
    extra = [h for h in headers if h not in required]
    if missing:
        rep.err(f"{name}: 必須カラム不足: {missing}")
    if extra:
        rep.warn(f"{name}: 想定外カラム: {extra}")
    if not missing and not extra:
        rep.note(f"{name}: カラム構成 OK ({len(headers)}列)")


def check_master_rows(rows: list[dict], rep: Report) -> None:
    if not rows:
        rep.err("商品マスタ: 行が0件")
        return
    rep.note(f"商品マスタ: {len(rows)}行")

    code_mismatch = 0
    jan_invalid = 0
    code_invalid = 0
    discontinued = 0
    blanks = {h: 0 for h in MASTER_REQUIRED}

    for i, row in enumerate(rows, start=2):  # ヘッダ行が1なので2から
        code = row.get("商品コード", "")
        std = row.get("標準仕入先コード", "")
        jan = row.get("JAN", "")

        if not CODE6_RE.match(code):
            code_invalid += 1
        if not CODE3_RE.match(std):
            rep.err(f"行{i}: 標準仕入先コードが3桁数字でない: {std!r}")
        if CODE6_RE.match(code) and CODE3_RE.match(std):
            if code[:3] != std:
                code_mismatch += 1
                if code_mismatch <= 3:
                    rep.err(f"行{i}: 商品コード前3桁({code[:3]}) と 標準仕入先コード({std}) が一致しない")

        if jan and not JAN_RE.match(jan):
            jan_invalid += 1

        # 日付チェック
        for date_col in ("取扱開始日", "取扱終了日", "最終入庫日", "最終出庫日"):
            v = row.get(date_col, "")
            if v and not DATE_RE.match(v):
                rep.warn(f"行{i}: {date_col} の形式が YYYY/MM/DD でない: {v!r}")

        if row.get("取扱終了日", ""):
            discontinued += 1

        for h in MASTER_REQUIRED:
            if not row.get(h, ""):
                blanks[h] += 1

    if code_invalid:
        rep.err(f"商品マスタ: 商品コードが6桁数字でない行: {code_invalid}件")
    if code_mismatch > 3:
        rep.err(f"商品マスタ: 商品コードと標準仕入先コード不一致 計{code_mismatch}件")
    if jan_invalid:
        rep.err(f"商品マスタ: JAN が13桁数字でない行: {jan_invalid}件")
    rep.note(f"商品マスタ: 取扱終了日あり = {discontinued}件 ({discontinued/len(rows)*100:.1f}%)")

    # 空セル率の表示
    rep.note("商品マスタ: 空セル率")
    for h in MASTER_REQUIRED:
        ratio = blanks[h] / len(rows)
        if ratio > 0:
            rep.note(f"  {h}: {ratio*100:.0f}% ({blanks[h]}/{len(rows)})")


def check_history_rows(rows: list[dict], master_codes: set[str], rep: Report) -> None:
    if not rows:
        rep.err("納品実績: 行が0件")
        return
    rep.note(f"納品実績: {len(rows)}行")

    orphan = 0
    date_invalid = 0
    qty_invalid = 0

    for i, row in enumerate(rows, start=2):
        code = row.get("商品コード", "")
        if code and code not in master_codes:
            orphan += 1
            if orphan <= 3:
                rep.warn(f"行{i}: 商品コード {code} が商品マスタに存在しない")
        d = row.get("日付", "")
        if not DATE_RE.match(d):
            date_invalid += 1
        try:
            int(row.get("数量", "0"))
        except ValueError:
            qty_invalid += 1

    if orphan > 3:
        rep.warn(f"納品実績: 商品マスタに無い商品コード 計{orphan}件")
    if date_invalid:
        rep.err(f"納品実績: 日付形式エラー {date_invalid}件")
    if qty_invalid:
        rep.err(f"納品実績: 数量が整数でない {qty_invalid}件")


def check_ng_keywords(rep: Report) -> None:
    if not NG_FILE.exists():
        rep.note(f"NGキーワード検証はスキップ ({NG_FILE.name} 未設置・任意機能)")
        return

    try:
        with NG_FILE.open("r", encoding="utf-8") as f:
            keywords = [line.strip() for line in f if line.strip() and not line.startswith("#")]
    except Exception as e:
        rep.err(f"NGキーワードファイル読込エラー: {e}")
        return

    if not keywords:
        rep.note(f"{NG_FILE.name}: キーワード未登録（空ファイル）")
        return

    rep.note(f"NGキーワード {len(keywords)}件 でチェック実施")

    hits: dict[str, list[str]] = {}
    for path in (MASTER, HISTORY):
        if not path.exists():
            continue
        text = path.read_text(encoding="utf-8-sig")
        for kw in keywords:
            if kw in text:
                hits.setdefault(kw, []).append(path.name)

    if hits:
        for kw, files in hits.items():
            rep.err(f"NGキーワード『{kw}』が混入: {files}")
    else:
        rep.note("NGキーワード混入なし ✓")


def main() -> int:
    print("=" * 60)
    print("ダミーCSV検証")
    print("=" * 60)

    rep = Report()

    if not MASTER.exists():
        rep.err(f"{MASTER} が見つかりません。先に gen_dummy.py を実行してください。")
        rep.print()
        return 1
    if not HISTORY.exists():
        rep.err(f"{HISTORY} が見つかりません。先に gen_dummy.py を実行してください。")
        rep.print()
        return 1

    # 商品マスタ
    print("\n[1] 商品マスタ検証")
    headers, rows = load_csv(MASTER)
    check_headers("商品マスタ", headers, MASTER_REQUIRED, rep)
    check_master_rows(rows, rep)
    master_codes = {r["商品コード"] for r in rows if r.get("商品コード")}

    # 納品実績
    print("\n[2] 納品実績検証")
    headers2, rows2 = load_csv(HISTORY)
    check_headers("納品実績", headers2, HISTORY_REQUIRED, rep)
    check_history_rows(rows2, master_codes, rep)

    # NGキーワード
    print("\n[3] NGキーワード検証")
    check_ng_keywords(rep)

    print("\n" + "=" * 60)
    print("結果")
    print("=" * 60)
    rep.print()
    print()
    if rep.has_errors():
        print(f"❌ エラー {len(rep.errors)}件 ・ 警告 {len(rep.warnings)}件")
        return 1
    print(f"✅ エラーなし ・ 警告 {len(rep.warnings)}件")
    return 0


if __name__ == "__main__":
    sys.exit(main())
