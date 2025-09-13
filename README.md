# 箱根駅伝データスクレイパー v2.0

箱根駅伝公式サイトから記録データを取得し、GitHubリポジトリに保存するPythonスクリプトです。

## 新機能（v2.0）

- **個人記録取得**: record03.phpから各区間の選手名・タイム・順位を取得
- **体系的データ収集**: 1990年以降の全大会・全大学データを網羅的に収集
- **進捗表示**: tqdmを使用した詳細な進捗バー表示
- **エラーハンドリング**: 堅牢なエラー処理とリトライ機能
- **URLマッピング**: record03.phpの非対応的なtnパラメータに対応

## 取得可能なデータ

### 1. 大学別記録（hakone_university_records.csv）
- 1990年以降の各大会での大学別総合記録
- 総合順位、総合タイム、往路・復路タイム

### 2. 個人記録（hakone_individual_records.csv）**新機能**
- 各大会・各大学の10区間すべての選手記録
- 選手名、区間順位、区間タイム
- 1990年以降の全データを体系的に収集

### 3. 区間記録（hakone_section_records.csv）
- 各区間の最高記録保持者
- 記録保持者名、所属大学、記録年度

### 4. マッピングデータ（hakone_mapping_data.json）**新機能**
- tnパラメータと年度の対応関係
- 大学IDと大学名の対応関係
- データ取得時のメタデータ

## インストール

```bash
pip install -r requirements.txt
```

## 使用方法

### 基本的な使用方法

```bash
# 環境変数の設定
export GITHUB_TOKEN=your_github_token

# 全データの取得
python hakone_ekiden_scraper.py --repo username/repo-name --branch main

# 個人記録のみ取得
python hakone_ekiden_scraper.py --repo username/repo-name --individual-only

# ID発見処理をスキップ（高速化）
python hakone_ekiden_scraper.py --repo username/repo-name --skip-discovery
```

### オプション

- `--repo`: GitHubリポジトリ名（必須）
- `--branch`: アップロード先ブランチ（デフォルト: main）
- `--output-dir`: 出力ディレクトリ（デフォルト: 現在のディレクトリ）
- `--individual-only`: 個人記録のみ取得
- `--skip-discovery`: ID発見処理をスキップ

## 技術的詳細

### サイト構造調査結果

箱根駅伝公式サイトの詳細な構造調査により、以下が判明しました：

- **record02.php**: 大会別総合結果（tnパラメータは大会回数と直接対応）
- **record03.php**: 大学別詳細記録（tnパラメータは非対応的）
- **URLパラメータ**: tn（大会ID）とuid（大学ID）の組み合わせでアクセス

### データ取得アルゴリズム

1. **ID発見フェーズ**
   - record02.phpで大会情報とtnマッピングを発見
   - record03.phpで大学IDの範囲を探索

2. **データ取得フェーズ**
   - 各大会・各大学の組み合わせで個人記録を取得
   - 適切なレート制限でサーバー負荷を軽減

3. **データ処理フェーズ**
   - 取得データの正規化と検証
   - CSV形式での出力とGitHubアップロード

### エラーハンドリング

- ネットワークエラーの自動リトライ
- 存在しないURL組み合わせの適切な処理
- 部分的な失敗でも継続実行
- 詳細なログ出力

## データ形式

### 個人記録CSV

| 列名 | 説明 |
|------|------|
| tournament_number | 大会回数 |
| year | 開催年 |
| university_id | 大学ID |
| university_name | 大学名 |
| section | 区間番号（1-10） |
| section_rank | 区間順位 |
| runner_name | 選手名 |
| section_time | 区間タイム |

## 制限事項

- 公式サイトの構造変更により動作しなくなる可能性があります
- レート制限により取得に時間がかかります（全データで数時間）
- 一部の古い大会データは取得できない場合があります

## 更新履歴

### v2.0 (2025-09-13)
- record03.phpからの個人記録取得機能を追加
- 体系的なID発見機能を実装
- 進捗表示とエラーハンドリングを強化
- URLパラメータマッピング機能を追加

### v1.0
- 基本的な大学別記録取得機能
- 区間記録取得機能
- GitHubアップロード機能

## ライセンス

MIT License

## 注意事項

このスクリプトは教育・研究目的で作成されています。箱根駅伝公式サイトの利用規約を遵守し、適切な間隔でのアクセスを心がけてください。
