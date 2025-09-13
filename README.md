# 箱根駅伝データ取得ツール

箱根駅伝公式サイトから利用可能なデータを取得し、CSV形式で保存してGitHubにアップロードするPythonスクリプトです。

## 取得可能なデータ

### 1. 大学別記録 (hakone_university_records.csv)
- **対象期間**: 1990年（第66回）〜2025年（第101回）
- **データ内容**:
  - 大会回数・年度
  - 順位
  - 大学名
  - 総合記録
  - 往路記録
  - 復路記録

### 2. 区間記録 (hakone_section_records.csv)
- **データ内容**:
  - 区間番号（1区〜10区）
  - 最高記録タイム
  - 記録保持者名
  - 所属大学
  - 記録樹立年度

## データの制限事項

⚠️ **重要**: このツールでは以下のデータは取得できません：
- 個人選手の詳細記録（各大会での全選手の区間タイム等）
- 選手の個別成績履歴
- 予選会の詳細記録

これらのデータは箱根駅伝公式サイトで公開されていないためです。

## セットアップ

### 1. 必要なライブラリのインストール

```bash
pip install requests beautifulsoup4 pandas PyGithub
```

### 2. GitHub Personal Access Tokenの設定

1. GitHubで Personal Access Token を作成
   - Settings → Developer settings → Personal access tokens → Tokens (classic)
   - `repo` スコープを選択

2. 環境変数に設定
```bash
export GITHUB_TOKEN=your_github_token_here
```

### 3. GitHubリポジトリの準備

データをアップロードするGitHubリポジトリを作成または準備してください。

## 使用方法

### 基本的な使用方法

```bash
python hakone_ekiden_scraper.py --repo username/repository-name
```

### オプション付きの使用方法

```bash
python hakone_ekiden_scraper.py \
  --repo username/repository-name \
  --branch data-branch \
  --output-dir ./data
```

### パラメータ説明

- `--repo`: GitHubリポジトリ名（必須）
  - 形式: `username/repository-name`
- `--branch`: アップロード先ブランチ（デフォルト: main）
- `--output-dir`: ローカル出力ディレクトリ（デフォルト: 現在のディレクトリ）

## 実行例

```bash
# 基本実行
export GITHUB_TOKEN=ghp_xxxxxxxxxxxxxxxxxxxx
python hakone_ekiden_scraper.py --repo myusername/hakone-data

# カスタムブランチとディレクトリ指定
python hakone_ekiden_scraper.py \
  --repo myusername/hakone-data \
  --branch hakone-records \
  --output-dir ./hakone_data
```

## 出力ファイル

実行後、以下のCSVファイルが生成されます：

1. **hakone_university_records.csv**
   ```csv
   tournament_number,year,rank,university,total_time,outbound_time,return_time
   66,1990,1,大東文化大学,11:14:05,5:32:43,5:41:22
   ...
   ```

2. **hakone_section_records.csv**
   ```csv
   section,record_time,runner_name,university,year_info
   1,1:00:40,吉居大和,中央大学,2022年 第98回
   ...
   ```

## エラーハンドリング

スクリプトには以下のエラーハンドリングが含まれています：

- ネットワークエラー時の再試行
- HTMLパース失敗時のスキップ
- GitHub API エラーの詳細表示
- 不正なデータ形式の除外

## 注意事項

### サイトへの配慮
- リクエスト間に1秒の間隔を設定
- 適切なUser-Agentヘッダーを使用
- タイムアウト設定でサーバー負荷を軽減

### データの精度
- サイト構造の変更により一部データが取得できない場合があります
- 古い大会のデータは情報が限定的な場合があります
- 定期的にスクリプトの動作確認を推奨します

## トラブルシューティング

### よくある問題

1. **GITHUB_TOKEN エラー**
   ```
   ValueError: GITHUB_TOKEN環境変数が設定されていません
   ```
   → 環境変数 `GITHUB_TOKEN` を正しく設定してください

2. **リポジトリアクセスエラー**
   ```
   github.GithubException.UnknownObjectException: 404
   ```
   → リポジトリ名が正しいか、アクセス権限があるか確認してください

3. **ネットワークエラー**
   ```
   requests.exceptions.ConnectionError
   ```
   → インターネット接続を確認し、しばらく時間をおいて再実行してください

### ログの確認

スクリプト実行時に詳細なログが出力されます：
```
2025-09-13 10:00:00 - INFO - 大学別記録の取得を開始します...
2025-09-13 10:00:01 - INFO - 第66回大会（1990年）のデータを取得中...
...
```

## ライセンス

このスクリプトはMITライセンスの下で公開されています。

## 免責事項

- このツールは教育・研究目的での使用を想定しています
- データの正確性については保証いたしません
- サイトの利用規約を遵守してご使用ください
- 商用利用の場合は事前に関係機関にご確認ください

## 更新履歴

- 2025-09-13: 初版リリース
  - 大学別記録取得機能
  - 区間記録取得機能
  - GitHub自動アップロード機能
