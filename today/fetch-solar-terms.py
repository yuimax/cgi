from __future__ import annotations

import argparse
from collections import defaultdict
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import sys
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

# 二十四節気と雑節
SEKKI_LIST = {
"小寒": ("二十四節気", "しょうかん"),
"大寒": ("二十四節気", "だいかん"),
"立春": ("二十四節気", "りっしゅん"),
"雨水": ("二十四節気", "うすい"),
"啓蟄": ("二十四節気", "けいちつ"),
"春分": ("二十四節気", "しゅんぶん"),
"清明": ("二十四節気", "せいめい"),
"穀雨": ("二十四節気", "こくう"),
"立夏": ("二十四節気", "りっか"),
"小満": ("二十四節気", "しょうまん"),
"芒種": ("二十四節気", "ぼうしゅ"),
"夏至": ("二十四節気", "げし"),
"小暑": ("二十四節気", "しょうしょ"),
"大暑": ("二十四節気", "たいしょ"),
"立秋": ("二十四節気", "りっしゅう"),
"処暑": ("二十四節気", "しょしょ"),
"白露": ("二十四節気", "はくろ"),
"秋分": ("二十四節気", "しゅうぶん"),
"寒露": ("二十四節気", "かんろ"),
"霜降": ("二十四節気", "そうこう"),
"立冬": ("二十四節気", "りっとう"),
"小雪": ("二十四節気", "しょうせつ"),
"大雪": ("二十四節気", "たいせつ"),
"冬至": ("二十四節気", "とうじ"),
"土用": ("雑節", "どよう"),
"節分": ("雑節", "せつぶん"),
"彼岸": ("雑節", "ひがん"),
"八十八夜": ("雑節", "はちじゅうはちや"),
"入梅": ("雑節", "にゅうばい"),
"半夏生": ("雑節", "はんげしょう"),
"二百十日": ("雑節", "にひゃくとおか"),
}


class _NaoTableParser(HTMLParser):
    """暦要項HTMLの <table> 行を抽出するパーサー。"""

    def __init__(self) -> None:
        super().__init__()
        self.in_table = False
        self.in_row = False
        self.in_cell = False
        self.rows: list[list[str]] = []
        self._current_row: list[str] = []
        self._current_cell: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "table":
            self.in_table = True
        elif tag == "tr" and self.in_table:
            self.in_row = True
            self._current_row = []
        elif tag in ("td", "th") and self.in_row:
            self.in_cell = True
            self._current_cell = []

    def handle_data(self, data: str) -> None:
        if self.in_cell:
            self._current_cell.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag in ("td", "th") and self.in_cell:
            text = re.sub(r"\s+", " ", "".join(self._current_cell)).strip()
            self._current_row.append(text)
            self.in_cell = False
        elif tag == "tr" and self.in_row:
            if any(self._current_row):
                self.rows.append(self._current_row)
            self.in_row = False
        elif tag == "table" and self.in_table:
            self.in_table = False


def fetch_html_with_retry(
    url: str,
    *,
    timeout: float = 15.0,
    max_retries: int = 3,
    backoff_base: float = 1.0,
    user_agent: str = "Mozilla/5.0 (compatible; SolarTermsFetcher/1.0)",
) -> bytes:
    """タイムアウトと指数バックオフ付きリトライでURLからHTMLバイト列を取得する。"""
    req = Request(url, headers={"User-Agent": user_agent})
    last_error: Exception | None = None

    for attempt in range(max_retries + 1):
        try:
            with urlopen(req, timeout=timeout) as resp:
                return resp.read()
        except HTTPError as err:
            last_error = err
            # 429 や 5xx 系のみリトライ対象とする
            retryable = err.code == 429 or 500 <= err.code < 600
            if not retryable or attempt == max_retries:
                raise
        except (URLError, TimeoutError, OSError) as err:
            last_error = err
            if attempt == max_retries:
                raise

        wait_seconds = backoff_base * (2**attempt)
        print(
            f"[warn] 取得失敗 (試行 {attempt + 1}/{max_retries + 1}): {last_error} -> "
            f"{wait_seconds:.1f}秒後に再試行します",
            file=sys.stderr,
        )
        time.sleep(wait_seconds)

    raise RuntimeError(f"取得に失敗しました: {url}") from last_error


def decode_html(raw_bytes: bytes) -> str:
    """HTMLバイト列を適切な文字コードでデコードする。"""
    for encoding in ("utf-8", "cp932", "euc-jp"):
        try:
            return raw_bytes.decode(encoding)
        except UnicodeDecodeError:
            continue
    return raw_bytes.decode("utf-8", errors="replace")


def infer_year_from_html_or_url(html_text: str, url: str) -> int | None:
    """HTML本文またはURLから西暦年を推定する。"""
    # 例: 令和 9年(2027)暦要項
    m = re.search(r"\((\d{4})\)暦要項", html_text)
    if m:
        return int(m.group(1))

    # 例: /yoko/2027/rekiyou272.html
    m_url = re.search(r"/yoko/(\d{4})/", url)
    if m_url:
        return int(m_url.group(1))

    return None


def parse_nao_solar_terms_html(html_text: str) -> dict[str, list[str]]:
    """暦要項HTMLから二十四節気・雑節を抽出し、MM-DD -> [表記 , ...] の辞書を返す。"""
    parser = _NaoTableParser()
    parser.feed(html_text)

    grouped: dict[str, list[str]] = defaultdict(list)
    date_pattern = re.compile(r"^(\d{1,2})月\s*(\d{1,2})日$")
    time_pattern = re.compile(r"^(\d{1,2})時\s*(\d{1,2})分$")

    for row in parser.rows:
        if len(row) < 3:
            continue

        name = row[0].strip()
        if not name or name in ("名称", "太陽黄経", "中央標準時"):
            continue

        date_match = None
        time_str = ""
        for cell in row[1:]:
            m = date_pattern.match(cell)
            if m:
                date_match = m
                continue
            tm = time_pattern.match(cell)
            if tm:
                hh = int(tm.group(1))
                mm = int(tm.group(2))
                time_str = f"{hh:02d}:{mm:02d}"

        if not date_match:
            continue

        month = int(date_match.group(1))
        day = int(date_match.group(2))
        key = f"{month:02d}-{day:02d}"

        kind, yomi = SEKKI_LIST[name]
        label = f"{kind}: {name}({yomi})"
        if label not in grouped[key]:
            grouped[key].append(label)

    return {k: grouped[k] for k in sorted(grouped.keys())}


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="国立天文台の暦要項URLから二十四節気・雑節JSONを生成します。"
    )
    parser.add_argument("url", help="暦要項ページのURL（例: https://eco.mtk.nao.ac.jp/koyomi/yoko/2027/rekiyou272.html）")
    parser.add_argument("-y", "--year", type=int, help="西暦年（省略時はHTMLまたはURLから自動推定）")
    parser.add_argument("-o", "--output", type=Path, help="出力JSONパス（省略時は solar_terms_<year>.json）")
    parser.add_argument("--timeout", type=float, default=15.0, help="リクエストタイムアウト秒数（既定: 15.0）")
    parser.add_argument("--retries", type=int, default=3, help="最大リトライ回数（既定: 3）")
    parser.add_argument("--backoff", type=float, default=1.0, help="リトライ待機基準秒数（既定: 1.0）")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_arg_parser().parse_args(argv)

    try:
        raw_bytes = fetch_html_with_retry(
            args.url,
            timeout=args.timeout,
            max_retries=args.retries,
            backoff_base=args.backoff,
        )
    except Exception as exc:
        print(f"[error] URLの取得に失敗しました: {exc}", file=sys.stderr)
        return 1

    html_text = decode_html(raw_bytes)
    year = args.year or infer_year_from_html_or_url(html_text, args.url)
    if year is None:
        print("[error] 西暦年を特定できませんでした。--year を指定してください。", file=sys.stderr)
        return 1

    data = parse_nao_solar_terms_html(html_text)
    if not data:
        print("[error] 二十四節気・雑節データを抽出できませんでした。", file=sys.stderr)
        return 1

    output_path = args.output or Path(f"solar_terms_{year}.json")
    output_path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
    text = re.sub(r"\[\s+([^\[\]{}]+?)\s+\]", lambda m: "[" + re.sub(r"\s*,\s*", ", ", m.group(1).strip()) + "]", text)
    output_path.write_text(text, encoding="utf-8")
    print(f"Generated: {output_path} ({len(data)} dates)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
