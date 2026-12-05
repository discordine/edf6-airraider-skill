#!/usr/bin/env python3
"""EDF6_INFERNO.xlsx（エアレイダー相性表）→ CSV 変換スクリプト。

使い方:
  python3 convert_xlsx.py [xlsxパス] [出力先ディレクトリ]
  省略時: xlsx = ../source/EDF6_INFERNO.xlsx, 出力先 = ../tables/

出力:
  weapons.csv         個別武器台帳（系統, 世界, カテゴリー, Lv, 武器名, 評価, 備考, カテゴリー備考）
  enemy_matchups.csv  敵×カテゴリ相性（系統, 世界, 敵分類, 敵名, カテゴリー, 評価, 評価原文）
  mission_ratings.csv ミッション×カテゴリ評価（系統, 世界, 区分, 番号, ミッション名, 想定レベル, カテゴリー, 評価, 評価原文）

変換方針:
- キーは名前ではなく構造（シート内の区分＋番号／敵名）で持つ。シート間で行位置が
  ズレる箇所がある（バックパック/ビークルの敵表は1行多い、バックパックの
  ミッション表はDLC2途中に空行がある）ため、行番号での突合はしない。
- カテゴリー名は表ごとに表記が揺れるので CANON で正規化する。
- 評価は正規化値（S+〜D-、全角は半角化）と原文を両方残す。条件付き評価
  （例: D(④C+)）は正規化値=先頭の評価、原文に全文を残す。
- 原表の空白セルは「使用不可」の意（ユーザー確認済み 2026-12-05）。CSVには
  値のあるセルだけを収録するので、欠落＝使用不可として検索側で復元する。
"""
import csv
import re
import sys
import unicodedata
from pathlib import Path

import openpyxl

BASE = Path(__file__).resolve().parent.parent
XLSX = Path(sys.argv[1]) if len(sys.argv) > 1 else BASE / "source" / "EDF6_INFERNO.xlsx"
OUT = Path(sys.argv[2]) if len(sys.argv) > 2 else BASE / "tables"

# カテゴリー名の表記ゆれ正規化（左: xlsx内の表記 → 右: 正規名）
CANON = {
    "スプフォ射撃型": "スプフォ射撃",
    "ポータブル（機関砲系統）": "ポータブル（機関砲）",
    "戦列カプセル": "戦列",
    "リボカス": "リボカス系統",
    "デプスIV": "デプスクロウラーIV",
}

RATING_RE = re.compile(r"^([SABCD])[+-]?")


_CANON_NFKC = {unicodedata.normalize("NFKC", k): unicodedata.normalize("NFKC", v)
               for k, v in CANON.items()}


def canon(name: str) -> str:
    name = unicodedata.normalize("NFKC", name or "").strip()
    return _CANON_NFKC.get(name, name)


def norm_rating(raw):
    """評価原文 → 正規化評価。評価でない文字列（注記のみ等）は None。"""
    if raw is None:
        return None
    s = unicodedata.normalize("NFKC", str(raw)).strip()
    m = re.match(r"^([SABCD])([+-]?)", s)
    if not m:
        return None
    return m.group(1) + m.group(2)


def clean(v):
    if v is None:
        return ""
    if isinstance(v, float) and v.is_integer():
        return str(int(v))
    return str(v).strip()


# ---------------------------------------------------------------- weapons
# カテゴリー表: 1シートに複数ブロック（Lv列, 名前列, 評価列, 備考列）が横に並ぶ。
# カテゴリー見出し行 = 名前が文字列・Lvが数値でない・評価列が空か「評価」。
def parse_category_sheet(ws, blocks):
    """blocks: [(系統, 世界, lv列, 名前列, 評価列, 備考列)]"""
    items = []
    state = {i: {"cat": "", "cat_note": ""} for i in range(len(blocks))}
    for r in range(1, ws.max_row + 1):
        for i, (system, world, lc, nc, rc, dc) in enumerate(blocks):
            lv = ws.cell(r, lc).value
            name = ws.cell(r, nc).value
            rating = ws.cell(r, rc).value
            note = ws.cell(r, dc).value
            if isinstance(name, str) and name.strip() and not isinstance(lv, (int, float)):
                if name.strip().startswith("※"):
                    continue
                if rating in (None, "", "評価"):
                    state[i] = {"cat": canon(name), "cat_note": clean(note)}
                continue
            if isinstance(lv, (int, float)) and isinstance(name, str) and name.strip():
                items.append({
                    "系統": system, "世界": world,
                    "カテゴリー": state[i]["cat"],
                    "Lv": clean(lv), "武器名": name.strip(),
                    "評価": norm_rating(rating) or "",
                    "評価原文": clean(rating),
                    "備考": clean(note),
                    "カテゴリー備考": state[i]["cat_note"],
                })
    return items


# ---------------------------------------------------------------- enemy matchups
SECTIONS = {"主力級敵", "エイリアン", "ボス", "拠点級"}


def parse_enemy_sheet(ws, system, world):
    """戻り値: (評価行, 敵リスト[(敵分類, 敵名)], カテゴリー一覧)"""
    cats = [canon(ws.cell(1, c).value) for c in range(2, ws.max_column + 1)]
    rows = []
    enemies = []
    section = "主力級"
    for r in range(2, ws.max_row + 1):
        enemy = ws.cell(r, 1).value
        if isinstance(enemy, str) and enemy.strip() in SECTIONS:
            section = enemy.strip()
            continue
        if not isinstance(enemy, str) or not enemy.strip():
            continue
        enemies.append((section, enemy.strip()))
        for j, cat in enumerate(cats):
            raw = ws.cell(r, 2 + j).value
            rating = norm_rating(raw)
            if rating is None and (raw is None or str(raw).strip() == ""):
                continue
            rows.append({
                "系統": system, "世界": world, "敵分類": section,
                "敵名": enemy.strip(), "カテゴリー": cat,
                "評価": rating or "", "評価原文": clean(raw),
            })
    return rows, enemies, cats


# ---------------------------------------------------------------- mission ratings
def parse_mission_sheet(ws, system, world):
    """戻り値: (評価行, ミッションリスト[(区分, 番号, 名前, 想定レベル)], カテゴリー一覧)"""
    cats = [canon(ws.cell(1, c).value) for c in range(4, ws.max_column + 1)]
    rows = []
    missions = []
    division = "本編"
    for r in range(2, ws.max_row + 1):
        num = ws.cell(r, 1).value
        name = ws.cell(r, 2).value
        if isinstance(name, str) and name.strip() in ("DLC1", "DLC2"):
            division = name.strip()
            continue
        if not isinstance(num, (int, float)) or not isinstance(name, str) or not name.strip():
            continue
        level = clean(ws.cell(r, 3).value)
        # 原表の欠損: 想定レベル欄に評価値が混入している行（DLC2-32 等）は欠損として空にする
        if norm_rating(level) is not None and re.fullmatch(r"[SABCD][+-]?", unicodedata.normalize("NFKC", level)):
            level = ""
        key = f"{division}-{int(num):02d}" if division != "本編" else f"{int(num):02d}"
        missions.append((division, key, name.strip(), level))
        for j, cat in enumerate(cats):
            raw = ws.cell(r, 4 + j).value
            rating = norm_rating(raw)
            if rating is None and (raw is None or str(raw).strip() == ""):
                continue
            rows.append({
                "系統": system, "世界": world, "区分": division,
                "番号": key,
                "ミッション名": name.strip(), "想定レベル": level,
                "カテゴリー": cat,
                "評価": rating or "", "評価原文": clean(raw),
            })
    return rows, missions, cats


def write_csv(path, rows, fields):
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)
    print(f"{path.name}: {len(rows)} rows")


def main():
    wb = openpyxl.load_workbook(XLSX, data_only=True)
    OUT.mkdir(parents=True, exist_ok=True)

    weapons = []
    weapons += parse_category_sheet(wb["メイン武器カテゴリー"], [
        ("メイン武器", "通常", 1, 2, 3, 4),
        ("メイン武器", "荒廃", 6, 7, 8, 9),
    ])
    weapons += parse_category_sheet(wb["バックパックカテゴリー"], [
        ("バックパック", "共通", 1, 2, 3, 4),
        ("バックパック", "共通", 6, 7, 8, 9),
    ])
    weapons += parse_category_sheet(wb["ビークルカテゴリー"], [
        ("ビークル", "共通", 1, 2, 3, 4),
        ("ビークル", "共通", 6, 7, 8, 9),
        ("ビークル", "共通", 11, 12, 13, 14),
    ])
    # weapons.csv の書き出しは、枠の統合（ミッション評価のパース後）まで遅らせる

    # 敵相性: 使用不可（原表の空白）を明示行として展開する
    matchups = []
    for sheet, system, world in [
        ("敵相性メイン武器", "メイン武器", "通常"),
        ("敵相性メイン武器(荒廃世界)", "メイン武器", "荒廃"),
        ("敵相性バックパック", "バックパック", "共通"),
        ("敵相性ビークルｌ", "ビークル", "共通"),
    ]:
        rows, enemies, cats = parse_enemy_sheet(wb[sheet], system, world)
        have = {(r["敵名"], r["カテゴリー"]) for r in rows}
        for section, enemy in enemies:
            for cat in cats:
                if (enemy, cat) not in have:
                    rows.append({
                        "系統": system, "世界": world, "敵分類": section,
                        "敵名": enemy, "カテゴリー": cat,
                        "評価": "使用不可", "評価原文": "",
                    })
        matchups += rows

    # ミッション評価: 使用不可（原表の空白）を明示行として展開する
    ratings = []
    mission_universe = {}
    parsed = []
    for sheet, system, world in [
        ("メイン武器ミッション評価", "メイン武器", "通常"),
        ("メイン武器（荒廃）ミッション評価 ", "メイン武器", "荒廃"),
        ("バックパックミッション評価 ", "バックパック", "共通"),
        ("ミッションビークル評価", "ビークル", "共通"),
    ]:
        rows, missions, cats = parse_mission_sheet(wb[sheet], system, world)
        parsed.append((rows, missions, cats, system, world))
        for div, key, name, level in missions:
            cur = mission_universe.setdefault((div, key), {"名前": name, "想定レベル": ""})
            if level and not cur["想定レベル"]:
                cur["想定レベル"] = level
    for rows, missions, cats, system, world in parsed:
        have = {(r["区分"], r["番号"], r["カテゴリー"]) for r in rows}
        for (div, key), info in mission_universe.items():
            for cat in cats:
                if (div, key, cat) not in have:
                    rows.append({
                        "系統": system, "世界": world, "区分": div, "番号": key,
                        "ミッション名": info["名前"], "想定レベル": info["想定レベル"],
                        "カテゴリー": cat, "評価": "使用不可", "評価原文": "",
                    })
        ratings += rows

    # 枠の統合（ユーザー指示 2026-12-05、一般ルール）: 台帳で独立カテゴリーになっているが
    # ミッション評価に列が無い武器は、同系統・同世界で「カテゴリー名の接頭辞になる親カテゴリー」が
    # ミッション評価に存在する場合、その親カテゴリー（枠）に統合する。
    # 例: ネグリング自走ミサイルXEM → ネグリング（枠の最上位機。敵相性は機体ごとに評価が
    # 異なるため、相性側は XEM 名義の行をそのまま残す）。
    # 親カテゴリーが無いもの（例: キャリバン）は統合先が無いので対象外。
    rating_cats = {(system, world, cat)
                   for _rows, _missions, cats, system, world in parsed for cat in cats}
    cat_notes = {}
    for w in weapons:
        cat_notes.setdefault((w["系統"], w["世界"], w["カテゴリー"]), w["カテゴリー備考"])
    weapon_cats = {(w["系統"], w["世界"], w["カテゴリー"]) for w in weapons}
    merges = {}
    for (s, wd, cat) in sorted(weapon_cats - rating_cats):
        parents = [c for (s2, wd2, c) in rating_cats
                   if s2 == s and wd2 == wd and c != cat and cat.startswith(c)]
        if parents:
            merges[(s, wd, cat)] = max(parents, key=len)
    for w in weapons:
        key = (w["系統"], w["世界"], w["カテゴリー"])
        if key in merges:
            parent = merges[key]
            w["カテゴリー"] = parent
            w["カテゴリー備考"] = cat_notes.get((key[0], key[1], parent), w["カテゴリー備考"])
    for (s, wd, cat), parent in sorted(merges.items()):
        print(f"枠の統合: {cat} → {parent}")

    write_csv(OUT / "weapons.csv", weapons,
              ["系統", "世界", "カテゴリー", "Lv", "武器名", "評価", "評価原文", "備考", "カテゴリー備考"])
    write_csv(OUT / "enemy_matchups.csv", matchups,
              ["系統", "世界", "敵分類", "敵名", "カテゴリー", "評価", "評価原文"])
    write_csv(OUT / "mission_ratings.csv", ratings,
              ["系統", "世界", "区分", "番号", "ミッション名", "想定レベル", "カテゴリー", "評価", "評価原文"])

    write_normalized_xlsx(OUT, weapons, matchups, ratings)


def write_normalized_xlsx(out_dir, weapons, matchups, ratings):
    """正規化済みワークブックを生成する（1行=1レコード、キー列統一）。"""
    from openpyxl import Workbook
    from openpyxl.styles import Font

    wb = Workbook()

    def fill(ws, fields, rows):
        ws.append(fields)
        for c in ws[1]:
            c.font = Font(bold=True)
        for r in rows:
            ws.append([r.get(f, "") for f in fields])
        ws.freeze_panes = "A2"
        ws.auto_filter.ref = ws.dimensions

    ws = wb.active
    ws.title = "個別武器"
    fill(ws, ["系統", "世界", "カテゴリー", "Lv", "武器名", "評価", "評価原文", "備考", "カテゴリー備考"], weapons)
    fill(wb.create_sheet("敵相性"),
         ["系統", "世界", "敵分類", "敵名", "カテゴリー", "評価", "評価原文"], matchups)
    fill(wb.create_sheet("ミッション評価"),
         ["系統", "世界", "区分", "番号", "ミッション名", "想定レベル", "カテゴリー", "評価", "評価原文"], ratings)

    # ミッション一覧・参照ページは同梱CSVがあれば取り込む
    for csv_name, sheet_name in [("missions.csv", "ミッション一覧"), ("reference_pages.csv", "参照ページ")]:
        path = out_dir / csv_name
        if path.exists():
            with open(path, encoding="utf-8") as f:
                rd = list(csv.reader(f))
            ws = wb.create_sheet(sheet_name)
            for row in rd:
                ws.append(row)
            for c in ws[1]:
                c.font = Font(bold=True)
            ws.freeze_panes = "A2"
            ws.auto_filter.ref = ws.dimensions

    ws = wb.create_sheet("説明")
    notes = [
        ["EDF6 エアレイダー相性表（正規化版）"],
        ["一次データ: source/EDF6_INFERNO.xlsx（最終更新 令和8年5月17日）。原表は再配布不可"],
        ["本正規化版のライセンス: CC-BY-SA（Author: @Ornstein000）"],
        ["想定条件: オフライン / INFERNO / AP2000〜3000程度。評価は作成者の主観による。"],
        ["正規化の内容:"],
        ["- 1行=1レコードのロング形式に統一し、複数ブロックの横並びレイアウトを解消"],
        ["- カテゴリー名の表記ゆれを正規名に統一（例: スプフォ射撃型→スプフォ射撃、戦列カプセル→戦列）"],
        ["- 評価は正規化値（S+〜D-）と原文（条件付き評価の注記を含む）を分離"],
        ["- 原表の空白セルは「使用不可」の意（ユーザー確認済み）。明示行として 評価=使用不可 で展開済み"],
        ["- ミッションのキーは区分＋番号（本編は番号、DLCは DLC1-01 形式）。名前の突合は番号で行う"],
        ["- ビークル「キャリバン」は原表の敵相性・ミッション評価に列自体がないため、個別武器シートにのみ存在する"],
        ["- 台帳で独立カテゴリーだがミッション評価に列が無い武器は、接頭辞になる親カテゴリー（枠）に統合（例: ネグリング自走ミサイルXEM→ネグリング。敵相性は機体ごとに異なるため名義の行を保持）"],
        ["再生成: python3 tools/convert_xlsx.py"],
    ]
    for row in notes:
        ws.append(row)
    path = out_dir / "EDF6_INFERNO_normalized.xlsx"
    wb.save(path)
    print(f"{path.name}: written")


if __name__ == "__main__":
    main()
