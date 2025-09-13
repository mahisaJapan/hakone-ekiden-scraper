#!/usr/bin/env python3
"""
箱根駅伝データ取得・アップロードスクリプト

このスクリプトは箱根駅伝公式サイトから以下のデータを取得します：
1. 1990年以降の大学別記録（総合、往路、復路）
2. 各区間の最高記録保持者（個人名含む）

データの制限事項：
- 個人選手の詳細記録（各大会での全選手の区間タイム等）は公開されていません
- 大学単位での記録のみ取得可能です
- 区間記録は各区間の最高記録保持者のみです

使用方法：
    pip install requests beautifulsoup4 pandas PyGithub
    export GITHUB_TOKEN=your_github_token
    python hakone_ekiden_scraper.py --repo username/repo-name --branch data-branch
"""

import requests
from bs4 import BeautifulSoup
import pandas as pd
import os
import sys
import argparse
import time
from datetime import datetime
from github import Github
import logging

# ログ設定
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# 定数
BASE_URL = "https://www.hakone-ekiden.jp"
RECORD_URL = f"{BASE_URL}/record"
NTV_RECORD_URL = "https://www.ntv.co.jp/hakone/record"
START_YEAR = 1990
START_TOURNAMENT = 66  # 1990年は第66回
CURRENT_YEAR = 2025
CURRENT_TOURNAMENT = 101  # 2025年は第101回

class HakoneEkidenScraper:
    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
        })
    
    def fetch_tournament_records(self):
        """1990年以降の大学別記録を取得"""
        logger.info("大学別記録の取得を開始します...")
        all_records = []
        
        for tournament_num in range(START_TOURNAMENT, CURRENT_TOURNAMENT + 1):
            year = START_YEAR + (tournament_num - START_TOURNAMENT)
            logger.info(f"第{tournament_num}回大会（{year}年）のデータを取得中...")
            
            try:
                url = f"{BASE_URL}/record/record02.php?tn={tournament_num}"
                response = self.session.get(url, timeout=10)
                response.raise_for_status()
                
                soup = BeautifulSoup(response.content, 'html.parser')
                records = self._parse_tournament_page(soup, tournament_num, year)
                all_records.extend(records)
                
                # サーバーへの負荷を軽減
                time.sleep(1)
                
            except Exception as e:
                logger.error(f"第{tournament_num}回大会のデータ取得に失敗: {e}")
                continue
        
        df = pd.DataFrame(all_records)
        logger.info(f"大学別記録の取得完了: {len(df)}件")
        return df
    
    def _parse_tournament_page(self, soup, tournament_num, year):
        """大会ページから記録データを解析"""
        records = []
        
        # テーブルを探す（複数のテーブル構造に対応）
        tables = soup.find_all('table')
        
        for table in tables:
            rows = table.find_all('tr')
            
            for row in rows[1:]:  # ヘッダー行をスキップ
                cells = row.find_all(['td', 'th'])
                
                if len(cells) >= 4:  # 最低限の列数をチェック
                    try:
                        # 順位、大学名、記録を抽出
                        rank_text = cells[0].get_text(strip=True)
                        university = cells[1].get_text(strip=True)
                        
                        # 記録データの抽出（サイト構造に応じて調整）
                        if len(cells) >= 6:
                            total_time = cells[2].get_text(strip=True)
                            outbound_time = cells[3].get_text(strip=True) if len(cells) > 3 else ""
                            return_time = cells[4].get_text(strip=True) if len(cells) > 4 else ""
                        else:
                            total_time = cells[2].get_text(strip=True)
                            outbound_time = ""
                            return_time = ""
                        
                        # 順位の数値化
                        try:
                            rank = int(rank_text.replace('位', '').replace('.', ''))
                        except:
                            continue
                        
                        if university and total_time:
                            records.append({
                                'tournament_number': tournament_num,
                                'year': year,
                                'rank': rank,
                                'university': university,
                                'total_time': total_time,
                                'outbound_time': outbound_time,
                                'return_time': return_time
                            })
                    
                    except Exception as e:
                        logger.debug(f"行の解析に失敗: {e}")
                        continue
        
        return records
    
    def fetch_section_records(self):
        """区間記録保持者を取得"""
        logger.info("区間記録の取得を開始します...")
        
        try:
            response = self.session.get(NTV_RECORD_URL, timeout=10)
            response.raise_for_status()
            
            soup = BeautifulSoup(response.content, 'html.parser')
            records = self._parse_section_records(soup)
            
            df = pd.DataFrame(records)
            logger.info(f"区間記録の取得完了: {len(df)}件")
            return df
            
        except Exception as e:
            logger.error(f"区間記録の取得に失敗: {e}")
            return pd.DataFrame()
    
    def _parse_section_records(self, soup):
        """区間記録ページから記録データを解析"""
        records = []
        
        # 区間記録のテーブルを探す
        tables = soup.find_all('table')
        
        for table in tables:
            rows = table.find_all('tr')
            
            for row in rows:
                cells = row.find_all(['td', 'th'])
                
                if len(cells) >= 3:
                    try:
                        section_text = cells[0].get_text(strip=True)
                        
                        # 区間番号の抽出
                        if '区' in section_text:
                            section_num = section_text.replace('区', '').strip()
                            
                            record_time = cells[1].get_text(strip=True)
                            runner_info = cells[2].get_text(strip=True)
                            
                            # 選手名と大学名の分離
                            if '（' in runner_info and '）' in runner_info:
                                runner_name = runner_info.split('（')[0].strip()
                                university = runner_info.split('（')[1].split('）')[0].strip()
                            else:
                                runner_name = runner_info
                                university = ""
                            
                            # 年度情報の抽出
                            year_info = ""
                            if len(cells) > 3:
                                year_info = cells[3].get_text(strip=True)
                            
                            records.append({
                                'section': section_num,
                                'record_time': record_time,
                                'runner_name': runner_name,
                                'university': university,
                                'year_info': year_info
                            })
                    
                    except Exception as e:
                        logger.debug(f"区間記録の行解析に失敗: {e}")
                        continue
        
        return records
    
    def save_to_csv(self, df, filename):
        """DataFrameをCSVファイルに保存"""
        try:
            df.to_csv(filename, index=False, encoding='utf-8-sig')
            logger.info(f"CSVファイルを保存しました: {filename}")
            return True
        except Exception as e:
            logger.error(f"CSVファイルの保存に失敗: {e}")
            return False
    
    def upload_to_github(self, file_path, repo_name, branch='main', commit_message=None):
        """GitHubにファイルをアップロード"""
        try:
            token = os.getenv('GITHUB_TOKEN')
            if not token:
                raise ValueError("GITHUB_TOKEN環境変数が設定されていません")
            
            g = Github(token)
            repo = g.get_repo(repo_name)
            
            with open(file_path, 'r', encoding='utf-8-sig') as file:
                content = file.read()
            
            filename = os.path.basename(file_path)
            
            if not commit_message:
                commit_message = f"箱根駅伝データ更新: {filename} ({datetime.now().strftime('%Y-%m-%d %H:%M:%S')})"
            
            try:
                # ファイルが存在する場合は更新
                file_info = repo.get_contents(filename, ref=branch)
                repo.update_file(filename, commit_message, content, file_info.sha, branch=branch)
                logger.info(f"GitHubファイルを更新しました: {filename}")
            except:
                # ファイルが存在しない場合は新規作成
                repo.create_file(filename, commit_message, content, branch=branch)
                logger.info(f"GitHubに新規ファイルを作成しました: {filename}")
            
            return True
            
        except Exception as e:
            logger.error(f"GitHubアップロードに失敗: {e}")
            return False

def main():
    parser = argparse.ArgumentParser(description='箱根駅伝データ取得・アップロードツール')
    parser.add_argument('--repo', required=True, help='GitHubリポジトリ名 (例: username/repo-name)')
    parser.add_argument('--branch', default='main', help='アップロード先ブランチ (デフォルト: main)')
    parser.add_argument('--output-dir', default='.', help='出力ディレクトリ (デフォルト: 現在のディレクトリ)')
    
    args = parser.parse_args()
    
    scraper = HakoneEkidenScraper()
    
    try:
        # 大学別記録の取得
        logger.info("=== 箱根駅伝データ取得開始 ===")
        university_records = scraper.fetch_tournament_records()
        
        if not university_records.empty:
            university_csv = os.path.join(args.output_dir, 'hakone_university_records.csv')
            scraper.save_to_csv(university_records, university_csv)
            
            # GitHubにアップロード
            scraper.upload_to_github(university_csv, args.repo, args.branch)
        
        # 区間記録の取得
        section_records = scraper.fetch_section_records()
        
        if not section_records.empty:
            section_csv = os.path.join(args.output_dir, 'hakone_section_records.csv')
            scraper.save_to_csv(section_records, section_csv)
            
            # GitHubにアップロード
            scraper.upload_to_github(section_csv, args.repo, args.branch)
        
        logger.info("=== データ取得・アップロード完了 ===")
        
    except KeyboardInterrupt:
        logger.info("処理が中断されました")
        sys.exit(1)
    except Exception as e:
        logger.error(f"予期しないエラーが発生しました: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()
