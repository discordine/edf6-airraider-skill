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

## データの素性メモ（保守者向け）

スキル実行時の前提・ルールは `SKILL.md` が正。ここには静的な素性情報だけを置く。

- 一次データの原表は `source/EDF6_INFERNO.xlsx`（最終更新 令和8年5月17日）で、`tools/convert_xlsx.py` でCSV化した。使用許可取得済み（2026-12-05）
- 評価は S+〜D- の15段階。約100件に条件付き評価があり、CSVには正規化した「評価」と「評価原文」を両方保持している
- `enemy_matchups.csv`（10,101件）: 敵（113〜114種、分類=主力級/エイリアン/ボス/拠点級）×カテゴリーの相性。原表は全セルに値がある完全マトリクス
- `mission_ratings.csv`（19,158件）: ミッション（本編147＋DLC1 19＋DLC2 40＝206件）×カテゴリーの評価と想定レベル。使用不可の明示行2,339件を含む
- `EDF6_INFERNO_normalized.xlsx`: CSV群を1ワークブックにまとめた正規化版（シート: 個別武器／敵相性／ミッション評価／ミッション一覧／参照ページ／説明）
- 原表の既知の欠損: DLC2-32の想定レベル欄に評価値が混入していたため、その行の想定レベルは欠損として処理済み（他系統の値で補う）
- `missions.csv` は edf-guide 側のEDF6ミッション表のコピー（このスキルの中だけで完結させるため同梱）
- ミッション名の突合は番号（区分＋番号）をキーにする。原表とWikiで名前が1件だけ違う（本編96: 原表「怪鳥撃滅作戦」／Wiki「怪鳥撃滅計画」）

## インストール
`~/workspace/custom-skills/edf6-air-raider` → このディレクトリへのシンボリックリンク。

## ライセンス
- 本スキル（コード・ドキュメント）: GNU General Public License v3.0（LICENSE ファイル参照）
- 正規化後の相性データ（tables/ のCSV群・正規化xlsx）: CC-BY-SA、Author: @Ornstein000
- 原表 source/EDF6_INFERNO.xlsx は再配布不可のため、このリポジトリには含まれない（ローカル保管のみ）
