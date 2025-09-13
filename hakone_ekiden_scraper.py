#!/usr/bin/env python3
"""
箱根駅伝データ取得・アップロードスクリプト

このスクリプトは箱根駅伝公式サイトから以下のデータを取得します：
1. 1990年以降の大学別記録（総合、往路、復路）
2. 各区間の最高記録保持者（個人名含む）
3. 各大会・各大学の個人選手記録（選手名・タイム・順位）

新機能（v2.0）：
- record03.phpから各区間の選手名・タイム・順位を取得
- 1990年以降の全大会・全大学データを体系的に収集
- 適切なエラーハンドリングと進捗表示機能

使用方法：
    pip install requests beautifulsoup4 pandas PyGithub tqdm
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
from tqdm import tqdm
import json
import re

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

# tn パラメータマッピング（調査結果に基づく）
# record02.php（大会別総合結果）では直接対応
# record03.php（大学別詳細）では非対応的なマッピング
TN_MAPPING_RECORD03 = {
    # 調査結果から判明した対応関係
    68: 1992,   # 第68回 → 1992年
    70: 1994,   # 第70回 → 1994年
    71: 1995,   # 第71回 → 1995年
    76: 2000,   # 第76回 → 2000年
    78: 2002,   # 第78回 → 2002年
    101: 2022,  # 第98回 → 2022年（非対応的）
    103: 2024,  # 第100回 → 2024年（非対応的）
    104: 2025,  # 第101回 → 2025年（非対応的）
}

# 確認済み大学ID（uid）
KNOWN_UNIVERSITY_IDS = {
    11: "青山学院大学",
    18: "国士舘大学",
    19: "駒澤大学",
    25: "大東文化大学",
    27: "中央学院大学",
    31: "東海大学",
    38: "日本大学",
}

class HakoneEkidenScraper:
    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
        })
        self.tn_mapping = {}  # record02とrecord03のtnマッピング
        self.university_ids = {}  # 大学名とIDのマッピング
    
    def discover_tn_mapping(self):
        """record02.phpとrecord03.phpのtnパラメータマッピングを発見"""
        logger.info("tnパラメータマッピングを調査中...")
        
        # record02.phpで基本的な大会情報を取得
        for tournament_num in tqdm(range(START_TOURNAMENT, CURRENT_TOURNAMENT + 1), 
                                 desc="大会情報調査"):
            try:
                url = f"{BASE_URL}/record/record02.php?tn={tournament_num}"
                response = self.session.get(url, timeout=10)
                
                if response.status_code == 200:
                    soup = BeautifulSoup(response.content, 'html.parser')
                    year = self._extract_year_from_page(soup, tournament_num)
                    if year and year >= START_YEAR:
                        self.tn_mapping[tournament_num] = year
                
                time.sleep(0.5)  # レート制限
                
            except Exception as e:
                logger.debug(f"第{tournament_num}回大会の調査に失敗: {e}")
                continue
        
        logger.info(f"tnマッピング発見完了: {len(self.tn_mapping)}件")
    
    def discover_university_ids(self):
        """大学IDの範囲を発見"""
        logger.info("大学ID範囲を調査中...")
        
        # 既知のIDから開始して範囲を拡張
        test_tn = 104  # 最新の大会で確認
        
        for uid in tqdm(range(1, 100), desc="大学ID調査"):
            try:
                url = f"{BASE_URL}/record/record03.php?tn={test_tn}&uid={uid}"
                response = self.session.get(url, timeout=10)
                
                if response.status_code == 200:
                    soup = BeautifulSoup(response.content, 'html.parser')
                    university_name = self._extract_university_name(soup)
                    
                    if university_name:
                        self.university_ids[uid] = university_name
                        logger.debug(f"発見: uid={uid} → {university_name}")
                
                time.sleep(0.3)  # レート制限
                
            except Exception as e:
                logger.debug(f"uid={uid}の調査に失敗: {e}")
                continue
        
        logger.info(f"大学ID発見完了: {len(self.university_ids)}件")
    
    def _extract_year_from_page(self, soup, tournament_num):
        """ページから年度を抽出"""
        try:
            # タイトルや見出しから年度を抽出
            title_elements = soup.find_all(['title', 'h1', 'h2', 'h3'])
            
            for element in title_elements:
                text = element.get_text()
                # 年度パターンを検索
                year_match = re.search(r'(\d{4})年|第(\d+)回.*(\d{4})', text)
                if year_match:
                    year = int(year_match.group(1) or year_match.group(3))
                    if 1990 <= year <= 2025:
                        return year
            
            # フォールバック: 大会回数から推定
            estimated_year = START_YEAR + (tournament_num - START_TOURNAMENT)
            if 1990 <= estimated_year <= 2025:
                return estimated_year
                
        except Exception as e:
            logger.debug(f"年度抽出に失敗: {e}")
        
        return None
    
    def _extract_university_name(self, soup):
        """ページから大学名を抽出"""
        try:
            # 大学名を含む可能性のある要素を検索
            elements = soup.find_all(['h1', 'h2', 'h3', 'title', 'td', 'th'])
            
            for element in elements:
                text = element.get_text(strip=True)
                if '大学' in text and len(text) < 50:  # 大学名らしいテキスト
                    # 不要な文字を除去
                    university_name = re.sub(r'第\d+回|箱根駅伝|\d{4}年|記録', '', text).strip()
                    if university_name and '大学' in university_name:
                        return university_name
                        
        except Exception as e:
            logger.debug(f"大学名抽出に失敗: {e}")
        
        return None
    
    def fetch_tournament_records(self):
        """1990年以降の大学別記録を取得"""
        logger.info("大学別記録の取得を開始します...")
        all_records = []
        
        for tournament_num in tqdm(range(START_TOURNAMENT, CURRENT_TOURNAMENT + 1), 
                                 desc="大学別記録取得"):
            year = START_YEAR + (tournament_num - START_TOURNAMENT)
            logger.debug(f"第{tournament_num}回大会（{year}年）のデータを取得中...")
            
            try:
                url = f"{BASE_URL}/record/record02.php?tn={tournament_num}"
                response = self.session.get(url, timeout=10)
                response.raise_for_status()
                
                soup = BeautifulSoup(response.content, 'html.parser')
                records = self._parse_tournament_page(soup, tournament_num, year)
                all_records.extend(records)
                
                time.sleep(1)  # サーバーへの負荷を軽減
                
            except Exception as e:
                logger.error(f"第{tournament_num}回大会のデータ取得に失敗: {e}")
                continue
        
        df = pd.DataFrame(all_records)
        logger.info(f"大学別記録の取得完了: {len(df)}件")
        return df
    
    def fetch_individual_records(self):
        """record03.phpから個人記録を取得（新機能）"""
        logger.info("個人記録の取得を開始します...")
        
        # まず大学IDを発見
        if not self.university_ids:
            self.discover_university_ids()
        
        all_individual_records = []
        
        # 各大会・各大学の組み合わせで個人記録を取得
        for tournament_num in tqdm(range(START_TOURNAMENT, CURRENT_TOURNAMENT + 1), 
                                 desc="個人記録取得（大会）"):
            year = START_YEAR + (tournament_num - START_TOURNAMENT)
            
            for uid, university_name in tqdm(self.university_ids.items(), 
                                           desc=f"第{tournament_num}回({year}年)", 
                                           leave=False):
                try:
                    # record03.phpのtnマッピングを試行
                    tn_values_to_try = [tournament_num]
                    
                    # 既知のマッピングがあれば追加
                    if tournament_num in TN_MAPPING_RECORD03:
                        mapped_year = TN_MAPPING_RECORD03[tournament_num]
                        tn_values_to_try.append(mapped_year - START_YEAR + START_TOURNAMENT)
                    
                    for tn_value in tn_values_to_try:
                        url = f"{BASE_URL}/record/record03.php?tn={tn_value}&uid={uid}"
                        response = self.session.get(url, timeout=10)
                        
                        if response.status_code == 200:
                            soup = BeautifulSoup(response.content, 'html.parser')
                            records = self._parse_individual_records(
                                soup, tournament_num, year, uid, university_name
                            )
                            
                            if records:  # データが取得できた場合
                                all_individual_records.extend(records)
                                break  # 成功したらループを抜ける
                    
                    time.sleep(0.5)  # レート制限
                    
                except Exception as e:
                    logger.debug(f"個人記録取得失敗 - 第{tournament_num}回 {university_name}: {e}")
                    continue
        
        df = pd.DataFrame(all_individual_records)
        logger.info(f"個人記録の取得完了: {len(df)}件")
        return df
    
    def _parse_individual_records(self, soup, tournament_num, year, uid, university_name):
        """record03.phpページから個人記録を解析"""
        records = []
        
        try:
            # 10区間の記録テーブルを探す
            tables = soup.find_all('table')
            
            for table in tables:
                rows = table.find_all('tr')
                
                for row in rows:
                    cells = row.find_all(['td', 'th'])
                    
                    if len(cells) >= 4:  # 区間、順位、選手、記録
                        try:
                            section_text = cells[0].get_text(strip=True)
                            rank_text = cells[1].get_text(strip=True)
                            runner_text = cells[2].get_text(strip=True)
                            time_text = cells[3].get_text(strip=True)
                            
                            # 区間番号の抽出
                            section_match = re.search(r'(\d+)区', section_text)
                            if not section_match:
                                continue
                            
                            section_num = int(section_match.group(1))
                            
                            # 順位の抽出
                            rank_match = re.search(r'(\d+)', rank_text)
                            if rank_match:
                                rank = int(rank_match.group(1))
                            else:
                                rank = None
                            
                            # 記録時間の検証
                            if not re.search(r'\d+:\d+', time_text):
                                continue
                            
                            records.append({
                                'tournament_number': tournament_num,
                                'year': year,
                                'university_id': uid,
                                'university_name': university_name,
                                'section': section_num,
                                'section_rank': rank,
                                'runner_name': runner_text.strip(),
                                'section_time': time_text.strip()
                            })
                            
                        except Exception as e:
                            logger.debug(f"個人記録行の解析に失敗: {e}")
                            continue
            
        except Exception as e:
            logger.debug(f"個人記録ページの解析に失敗: {e}")
        
        return records
    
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
    
    def save_mapping_data(self, filename):
        """マッピングデータをJSONファイルに保存"""
        try:
            mapping_data = {
                'tn_mapping': self.tn_mapping,
                'university_ids': self.university_ids,
                'last_updated': datetime.now().isoformat()
            }
            
            with open(filename, 'w', encoding='utf-8') as f:
                json.dump(mapping_data, f, ensure_ascii=False, indent=2)
            
            logger.info(f"マッピングデータを保存しました: {filename}")
            return True
        except Exception as e:
            logger.error(f"マッピングデータの保存に失敗: {e}")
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
    parser = argparse.ArgumentParser(description='箱根駅伝データ取得・アップロードツール v2.0')
    parser.add_argument('--repo', required=True, help='GitHubリポジトリ名 (例: username/repo-name)')
    parser.add_argument('--branch', default='main', help='アップロード先ブランチ (デフォルト: main)')
    parser.add_argument('--output-dir', default='.', help='出力ディレクトリ (デフォルト: 現在のディレクトリ)')
    parser.add_argument('--individual-only', action='store_true', help='個人記録のみ取得')
    parser.add_argument('--skip-discovery', action='store_true', help='ID発見処理をスキップ')
    
    args = parser.parse_args()
    
    scraper = HakoneEkidenScraper()
    
    try:
        logger.info("=== 箱根駅伝データ取得開始 v2.0 ===")
        
        # ID発見処理（スキップオプションがない場合）
        if not args.skip_discovery:
            scraper.discover_tn_mapping()
            scraper.discover_university_ids()
            
            # マッピングデータを保存
            mapping_file = os.path.join(args.output_dir, 'hakone_mapping_data.json')
            scraper.save_mapping_data(mapping_file)
        
        # 個人記録のみの場合
        if args.individual_only:
            individual_records = scraper.fetch_individual_records()
            
            if not individual_records.empty:
                individual_csv = os.path.join(args.output_dir, 'hakone_individual_records.csv')
                scraper.save_to_csv(individual_records, individual_csv)
                scraper.upload_to_github(individual_csv, args.repo, args.branch)
        
        else:
            # 大学別記録の取得
            university_records = scraper.fetch_tournament_records()
            
            if not university_records.empty:
                university_csv = os.path.join(args.output_dir, 'hakone_university_records.csv')
                scraper.save_to_csv(university_records, university_csv)
                scraper.upload_to_github(university_csv, args.repo, args.branch)
            
            # 個人記録の取得（新機能）
            individual_records = scraper.fetch_individual_records()
            
            if not individual_records.empty:
                individual_csv = os.path.join(args.output_dir, 'hakone_individual_records.csv')
                scraper.save_to_csv(individual_records, individual_csv)
                scraper.upload_to_github(individual_csv, args.repo, args.branch)
            
            # 区間記録の取得
            section_records = scraper.fetch_section_records()
            
            if not section_records.empty:
                section_csv = os.path.join(args.output_dir, 'hakone_section_records.csv')
                scraper.save_to_csv(section_records, section_csv)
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
