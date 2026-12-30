import os
import re
import urllib.request
import datetime

def decode_bytes(raw_bytes: bytes) -> str:
    """バイト列を適切な文字コードでデコードし文字列として返す"""
    for encoding in ("utf-8", "cp932", "euc-jp"):
        try:
            return raw_bytes.decode(encoding)
        except UnicodeDecodeError:
            continue
    return raw_bytes.decode("utf-8", errors="replace")

def normalize_html(html: str) -> str:
    """xhtml(Shift_JIS)のタグをHTML(UTF-8)のタグに変換する"""
    html = re.sub(r'^\s*<\?xml\b[^>]*\?>\s*', '', html, flags=re.IGNORECASE)
    html = re.sub(r'<!DOCTYPE html.*?>\s*', "<!DOCTYPE html>\n", html, flags=re.IGNORECASE | re.DOTALL)
    html = re.sub(r'<html xmlns=.*>', '<html lang="ja">', html, flags=re.IGNORECASE)
    html = re.sub(r'<meta.*http-equiv="Content-Type".*>', '<meta charset="utf-8">', html, flags=re.IGNORECASE)
    return html

def fetch_rekiyou_pages(year_from: int, year_to: int):
    """国立天文台のサイトから暦要項のHTMLページを取得する"""
    out_dir = "./data"
    user_agent = "Mozilla/5.0 (compatible; KoyomiYokoFetcher/1.0)"
    timeout_seconds = 15.0

    # out_dirがなければ作成する
    os.makedirs(out_dir, exist_ok=True)

    # 2004年から2027年までの暦要項ページを取得する
    # 暦要項のHTMLは2004年から存在する（それ以前はPDFのみ）
    # 毎年2月ごろに、次の年の暦要項が発表される
    for year in range(year_from, year_to + 1):
        try:
            out_path = f"{out_dir}/koyomi_page_{year:04d}.html"
            url = f"https://eco.mtk.nao.ac.jp/koyomi/yoko/{year:04d}/rekiyou{year%100:02d}2.html"

            # すでにout_pathに取得済ならなにもしない
            if os.path.exists(out_path):
                print(f"[exists]: {out_path}")
                continue

            # HTMLを取得し、正規化する
            req = urllib.request.Request(url, headers={"User-Agent": user_agent})
            with urllib.request.urlopen(req, timeout=timeout_seconds) as resp:
                raw_bytes = resp.read()

            html = decode_bytes(raw_bytes)
            html = normalize_html(html)

            # HTMLをout_pathに保存する
            with open(out_path, "w", encoding="utf-8") as f:
                f.write(html)

            print(f"[created]: {out_path}")

        except Exception as e:
            print(f"[ERROR]: {e}")

if __name__ == "__main__":
    dt_now = datetime.datetime.now()
    year_from = 2004
    year_to = dt_now.year + 1 if dt_now.month >= 3 else dt_now.year
    fetch_rekiyou_pages(year_from, year_to)
