#!/usr/bin/env python3
"""EDF6 エアレイダー専用スキル用ルックアップ。

使い方:
  python3 air_lookup.py mission <番号または名前> [--min B] [--top N]
      ミッションを特定し、Wiki URL、想定レベル、系統別に評価の高い
      カテゴリー（既定は B 以上、上位 N 件）を返す。
      番号は本編の数値 / "DLC1-05" 形式 / 名前 のいずれか。
  python3 air_lookup.py enemy <敵名> [--min B]
      敵に対する系統別・カテゴリー別の相性を評価順に返す。
  python3 air_lookup.py weapon <武器名またはカテゴリー名>
      個別武器なら台帳情報＋所属カテゴリーの敵相性（上位/下位）と
      ミッション評価の分布を、カテゴリー名なら所属武器一覧を返す。
  python3 air_lookup.py pool <ミッション番号または名前>
      いきなりINF縛りで「前のミッションまで」に取得可能な武器Lv上限を返す
      （本編はドロップ表INFERNO上限の累積最大値、DLCは本編最終ミッション分まで全所持想定）。

出力は JSON。status は exact / candidates / ambiguous / not_found。
exact 以外では自動確定せず、候補をユーザーに提示して確認すること（SKILL.md）。
評価の並び順: S+ > S > S- > A+ > A > A- > B+ > B > B- > C+ > C > C- > D+ > D > D-。
"""
import csv
import difflib
import json
import re
import sys
import unicodedata
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent / "tables"

ORDER = ["S+", "S", "S-", "A+", "A", "A-", "B+", "B", "B-",
         "C+", "C", "C-", "D+", "D", "D-"]
RANK = {r: len(ORDER) - i for i, r in enumerate(ORDER)}


def norm(s: str) -> str:
    s = unicodedata.normalize("NFKC", s or "")
    s = s.replace("†", "‡").replace("♰", "‡")
    # xlsx側の ‘ ’ 表記ゆれを吸収する
    s = s.replace("‘", "’")
    return re.sub(r"\s+", "", s).lower()


def bigrams(s: str) -> set:
    return {s[i:i + 2] for i in range(len(s) - 1)} if len(s) >= 2 else {s}


def similarity(a: str, b: str) -> float:
    ba, bb = bigrams(a), bigrams(b)
    jac = len(ba & bb) / len(ba | bb) if (ba | bb) else 0.0
    return (jac + difflib.SequenceMatcher(None, a, b).ratio()) / 2


def load_csv(name: str):
    path = BASE / name
    if not path.exists():
        return None
    with open(path, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def fuzzy(rows, key, query, top=5, threshold=0.30):
    q = norm(query)
    scored = []
    for r in rows:
        s = similarity(q, norm(r[key]))
        if s >= threshold:
            scored.append((round(s, 3), r))
    scored.sort(key=lambda x: -x[0])
    return [{"score": s, **r} for s, r in scored[:top]]


# ---------------------------------------------------------------- missions
def mission_lookup(query: str, top: int = 5):
    rows = load_csv("missions.csv")
    q = query.strip()
    m = re.fullmatch(r"(?i)(DLC[12])[-ー ]?(\d{1,2})", q)
    if m:
        num = f"{m.group(1).upper()}-{int(m.group(2)):02d}"
        hits = [r for r in rows if r["オン番号"] == num]
        return {"status": "exact" if hits else "not_found", "results": hits}
    if re.fullmatch(r"\d{1,3}", q):
        n = f"{int(q):02d}"
        hits = [r for r in rows if r["オン番号"] == n or r["オフ番号"] == n]
        seen, out = set(), []
        for h in hits:
            if h["URL"] not in seen:
                seen.add(h["URL"])
                out.append(h)
        return {"status": "exact" if len(out) == 1 else ("not_found" if not out else "ambiguous"),
                "results": out}
    qn = norm(q)
    exact = [r for r in rows if norm(r["ミッション名"]) == qn]
    if exact:
        return {"status": "exact", "results": exact}
    partial = [r for r in rows if qn in norm(r["ミッション名"]) or norm(r["ミッション名"]) in qn]
    if len(partial) == 1:
        return {"status": "exact", "via": "partial", "results": partial}
    if len(partial) > 1:
        return {"status": "ambiguous", "via": "partial", "results": partial}
    cands = fuzzy(rows, "ミッション名", q, top=top)
    return {"status": "candidates" if cands else "not_found", "results": cands}


def rating_entry(r):
    """評価エントリ。「評価原文」は「評価」と異なる場合だけ含める。"""
    e = {"カテゴリー": r["カテゴリー"], "評価": r["評価"]}
    if r["評価原文"] != r["評価"]:
        e["評価原文"] = r["評価原文"]
    return e


def all_categories(rows, system, world):
    return sorted({r["カテゴリー"] for r in rows
                   if r["系統"] == system and r["世界"] == world})


def mission_ratings_for(mission, min_rating="B", top=5):
    ratings = load_csv("mission_ratings.csv")
    div, num = mission["区分"], mission["オン番号"]
    mine = [r for r in ratings if r["区分"] == div and r["番号"] == num]
    levels = sorted({r["想定レベル"] for r in mine if r["想定レベル"]})
    groups = {}
    for r in mine:
        key = (r["系統"], r["世界"])
        groups.setdefault(key, []).append(r)
    systems = sorted({(r["系統"], r["世界"]) for r in ratings})
    out = {}
    unusable = {}
    for (system, world) in systems:
        rs = groups.get((system, world), [])
        # 使用不可は明示行（評価=使用不可）として収録されている
        ng = sorted(r["カテゴリー"] for r in rs if r["評価"] == "使用不可")
        if ng:
            unusable[f"{system}({world})"] = {"件数": len(ng), "代表例": ng[:5]}
        rs = [r for r in rs if RANK.get(r["評価"], 0) >= RANK[min_rating]]
        rs.sort(key=lambda r: -RANK.get(r["評価"], 0))
        out[f"{system}({world})"] = [rating_entry(r) for r in rs[:top]]
    return {"想定レベル": levels, "評価上位": out, "使用不可カテゴリー": unusable,
            "評価データあり": sorted(f"{s}({w})" for (s, w), rs in groups.items()
                                     if any(r["評価"] != "使用不可" for r in rs))}


def mission_cmd(query, min_rating, top):
    res = mission_lookup(query)
    if res["status"] != "exact":
        return res
    m = res["results"][0]
    info = mission_ratings_for(m, min_rating, top)
    return {"status": "exact", "mission": m, **info,
            "note": "評価上位は系統(世界)ごとに評価 " + min_rating + " 以上を表示。原表の空白は使用不可の意（ユーザー確認済み）で、使用不可カテゴリーに明示した"}


# ---------------------------------------------------------------- enemy
def enemy_cmd(query, min_rating, top=5):
    rows = load_csv("enemy_matchups.csv")
    enemies = sorted({r["敵名"] for r in rows})
    qn = norm(query)
    exact = [e for e in enemies if norm(e) == qn]
    if not exact:
        partial = [e for e in enemies if qn in norm(e)]
        if len(partial) == 1:
            exact = partial
        elif len(partial) > 1:
            return {"status": "ambiguous", "results": [{"敵名": e} for e in partial]}
        else:
            cands = fuzzy([{"敵名": e} for e in enemies], "敵名", query)
            return {"status": "candidates" if cands else "not_found", "results": cands}
    name = exact[0]
    mine = [r for r in rows if r["敵名"] == name]
    groups = {}
    for r in mine:
        groups.setdefault((r["系統"], r["世界"]), []).append(r)
    out = {}
    unusable = {}
    for (system, world) in sorted({(r["系統"], r["世界"]) for r in rows}):
        rs = groups.get((system, world), [])
        ng = sorted(r["カテゴリー"] for r in rs if r["評価"] == "使用不可")
        if ng:
            unusable[f"{system}({world})"] = ng
        good = [r for r in rs if RANK.get(r["評価"], 0) >= RANK[min_rating]]
        good.sort(key=lambda r: -RANK.get(r["評価"], 0))
        out[f"{system}({world})"] = [rating_entry(r) for r in good[:top]]
    return {"status": "exact", "敵名": name,
            "敵分類": sorted({r["敵分類"] for r in mine}),
            "相性上位": out, "使用不可カテゴリー": unusable,
            "note": f"評価 {min_rating} 以上のみ表示。原表の空白は使用不可の意（ユーザー確認済み）"}


# ---------------------------------------------------------------- weapon / category
def weapon_cmd(query):
    weapons = load_csv("weapons.csv")
    qn = norm(query)
    exact = [r for r in weapons if norm(r["武器名"]) == qn]
    cat_exact = [r for r in weapons if norm(r["カテゴリー"]) == qn]
    if not exact and not cat_exact:
        partial = [r for r in weapons if qn in norm(r["武器名"])]
        cat_partial = [r for r in weapons if qn in norm(r["カテゴリー"])]
        if len(partial) == 1 and not cat_partial:
            exact = partial
        elif partial or cat_partial:
            names = sorted({r["武器名"] for r in partial} | {r["カテゴリー"] for r in cat_partial})
            return {"status": "ambiguous",
                    "results": [{"候補": n} for n in names[:10]]}
        else:
            cands = fuzzy(weapons, "武器名", query)
            return {"status": "candidates" if cands else "not_found", "results": cands}
    if cat_exact and not exact:
        cat = cat_exact[0]["カテゴリー"]
        note = next((r["カテゴリー備考"] for r in cat_exact if r.get("カテゴリー備考")), "")
        members = sorted(cat_exact, key=lambda r: int(r["Lv"] or 0))
        return {"status": "exact", "種別": "カテゴリー", "カテゴリー": cat,
                "系統": cat_exact[0]["系統"], "世界": cat_exact[0]["世界"],
                "カテゴリー備考": note,
                "所属武器": [{"武器名": r["武器名"], "Lv": r["Lv"], "評価": r["評価"]}
                             for r in members]}
    w = dict(exact[0])
    if w.get("評価原文") == w.get("評価"):
        w.pop("評価原文", None)
    result = {"status": "exact", "種別": "個別武器", "武器": w}
    # 所属カテゴリーの敵相性（上位5/下位3）とミッション評価分布を付ける
    system = w["系統"]
    world = w["世界"] if system == "メイン武器" else "共通"
    all_emu = load_csv("enemy_matchups.csv")
    emu = [r for r in all_emu
           if r["系統"] == system and r["世界"] == world and r["カテゴリー"] == w["カテゴリー"]]
    # 機体名義の相性データがある場合はそちらを優先する（例: ネグリング自走ミサイルXEM は
    # 台帳ではネグリング枠に統合済みだが、相性は機体ごとに別評価になっている）
    own = [r for r in all_emu
           if r["系統"] == system and r["世界"] == world and r["カテゴリー"] == w["武器名"]]
    if own:
        emu = own
    emu_sorted = sorted(emu, key=lambda r: -RANK.get(r["評価"], 0))
    result["カテゴリー敵相性_上位"] = [
        {"敵名": r["敵名"], "評価": r["評価"]} for r in emu_sorted[:5]]
    result["カテゴリー敵相性_下位"] = [
        {"敵名": r["敵名"], "評価": r["評価"]} for r in emu_sorted[-3:]]
    mr = [r for r in load_csv("mission_ratings.csv")
          if r["系統"] == system and r["世界"] == world and r["カテゴリー"] == w["カテゴリー"]]
    dist = {}
    for r in mr:
        dist[r["評価"]] = dist.get(r["評価"], 0) + 1
    result["カテゴリーミッション評価分布"] = dict(
        sorted(dist.items(), key=lambda kv: -RANK.get(kv[0], 0)))
    return result


# ---------------------------------------------------------------- pool
def pool_cmd(query):
    drops = load_csv("drop_levels.csv")
    res = mission_lookup(query)
    if res["status"] != "exact":
        return {"status": res["status"], "note": "ミッションを先に特定してください", "detail": res}
    m = res["results"][0]

    def inf_hi(d):
        v = (d.get("INFERNO上限") or "").strip()
        return int(v) if v.isdigit() else None

    def row_key(d):
        # 進行順キー: 本編=(0, オフ番号), DLC1=(1, 番号), DLC2=(2, 番号)
        off = (d.get("オフ番号") or "").strip()
        if off.isdigit():
            return (0, int(off))
        if off.startswith("DLC"):
            pack, _, num = off.partition("-")
            if num.isdigit():
                return (int(pack[3:]), int(num))
        return None

    def target_key(m):
        if m["区分"] == "本編":
            off = (m.get("オフ番号") or "").strip()
            return (0, int(off)) if off.isdigit() else None
        on = (m.get("オン番号") or "").strip()  # 例: DLC2-36
        pack, _, num = on.partition("-")
        if pack.startswith("DLC") and num.isdigit():
            return (int(pack[3:]), int(num))
        return None

    tkey = target_key(m)
    if tkey is None:
        return {"status": "exact", "mission": m, "max_weapon_level": None,
                "note": "オフライン版のないミッションのためドロップ表にデータなし"}
    prev = [d for d in drops if row_key(d) is not None and row_key(d) < tkey]
    maxlv = max((v for v in (inf_hi(d) for d in prev) if v is not None), default=0)
    own = next((d for d in drops if row_key(d) == tkey), None)
    return {"status": "exact", "mission": m, "max_weapon_level": maxlv,
            "note": "対象ミッションより前のミッション（本編→DLC1→DLC2の順）のINFERNOドロップ上限の累積最大値",
            "mission_drop_inferno": {"下限": own["INFERNO下限"], "上限": own["INFERNO上限"]} if own else None}


def main():
    args = sys.argv[1:]
    if len(args) < 2:
        print(__doc__)
        sys.exit(1)
    kind, query = args[0], args[1]
    min_rating = "B"
    top = None
    if "--min" in args:
        min_rating = args[args.index("--min") + 1].upper()
    if "--top" in args:
        top = int(args[args.index("--top") + 1])
    if kind == "mission":
        out = mission_cmd(query, min_rating, top if top is not None else 3)
    elif kind == "enemy":
        out = enemy_cmd(query, min_rating, top if top is not None else 5)
    elif kind == "weapon":
        out = weapon_cmd(query)
    elif kind == "pool":
        out = pool_cmd(query)
    else:
        print(__doc__)
        sys.exit(1)
    print(json.dumps(out, ensure_ascii=False))


if __name__ == "__main__":
    main()
