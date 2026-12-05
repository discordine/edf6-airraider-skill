# EDF6 エアレイダー専用スキル

EDF6のエアレイダー攻略専用Skill。既存のEDF全般用スキル（edf-guide）とは独立している。

## 中身
- `SKILL.md` — スキル本体（フロー、データの前提、禁止事項）
- `source/EDF6_INFERNO.xlsx` — 一次データの原本（エアレイダー相性表、最終更新 令和8年5月17日。オフラインINFERNO・AP2000〜3000想定の主観評価表）。**再配布不可**のためローカル保管のみ（.gitignore済み）。正規化後の成果物は CC-BY-SA（Author: @Ornstein000）
- `tables/` — xlsxから変換したCSVと、ミッション表・参照リンク・ドロップ表
  - weapons.csv（個別武器303件）/ enemy_matchups.csv（敵相性10,101件）/ mission_ratings.csv（ミッション評価19,158件、使用不可の明示行2,339件を含む）
  - EDF6_INFERNO_normalized.xlsx — 正規化版ワークブック（1行=1レコード、カテゴリー名統一、評価と原文を分離、使用不可を明示行化）
  - missions.csv（206件、Wiki URL付き）/ reference_pages.csv / drop_levels.csv
- `tools/air_lookup.py` — 検索（mission / enemy / weapon / pool）
- `tools/convert_xlsx.py` — xlsx→CSV変換（原本を差し替えて再実行すれば更新できる）

## インストール
`~/workspace/custom-skills/edf6-air-raider` → このディレクトリへのシンボリックリンク。

## ライセンス
- 本スキル（コード・ドキュメント）: GNU General Public License v3.0（LICENSE ファイル参照）
- 正規化後の相性データ（tables/ のCSV群・正規化xlsx）: CC-BY-SA、Author: @Ornstein000
- 原表 source/EDF6_INFERNO.xlsx は再配布不可のため、このリポジトリには含まれない（ローカル保管のみ）
