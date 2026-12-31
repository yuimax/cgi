from __future__ import annotations

import argparse
import csv
import io
import json
import sys
import urllib.request
from collections import defaultdict
from datetime import date, datetime
from pathlib import Path

def parse_date(raw: str) -> date:
    text = raw.strip()
    for fmt in ("%Y-%m-%d", "%Y/%m/%d"):
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    raise ValueError(f"Unsupported date format: {raw!r}")


def load_csv_bytes(url: str, timeout: float = 10.0) -> bytes:
    assert url is not None
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read()


def decode_csv(raw_bytes: bytes) -> str:
    for encoding in ("cp932", "utf-8-sig", "utf-8"):
        try:
            return raw_bytes.decode(encoding)
        except UnicodeDecodeError:
            continue
    raise UnicodeDecodeError("cp932", raw_bytes, 0, 1, "Failed to decode CSV")


def build_yearly_holidays(
    csv_text: str,
    target_years: set[int] | None = None,
) -> dict[int, dict[str, list[str]]]:
    grouped: dict[int, dict[str, list[str]]] = defaultdict(lambda: defaultdict(list))

    reader = csv.reader(io.StringIO(csv_text))
    header_skipped = False
    for row in reader:
        if not row or len(row) < 2:
            continue
        col0, col1 = row[0].strip(), row[1].strip()
        if not header_skipped:
            header_skipped = True
            if col0 in ("国民の祝日", "date") or not col0[:1].isdigit():
                continue

        d = parse_date(col0)
        if target_years is not None and d.year not in target_years:
            continue

        mm_dd = f"{d.month:02d}-{d.day:02d}"
        entry = f"国民の祝日: {col1}"
        if entry not in grouped[d.year][mm_dd]:
            grouped[d.year][mm_dd].append(entry)

    result: dict[int, dict[str, list[str]]] = {}
    for year in sorted(grouped):
        result[year] = {mm_dd: grouped[year][mm_dd] for mm_dd in sorted(grouped[year])}
    return result


def main(argv: list[str] | None = None) -> int:
    CSV_URL = "https://www8.cao.go.jp/chosei/shukujitsu/syukujitsu.csv"
    out_dir = Path("./data")

    try:
        raw_bytes = load_csv_bytes(CSV_URL, timeout=15.0)
        csv_text = decode_csv(raw_bytes)
        yearly_data = build_yearly_holidays(csv_text)

        dt_now = datetime.now()
        year_from = 2005    # 1955年から取得できるが、本スクリプトでは2005年以降を採用

        out_dir.mkdir(parents=True, exist_ok=True)
        for year, holidays in yearly_data.items():
            if year < year_from:
                continue
            out_path = out_dir / f"holiday_{year:04d}.json"
            if out_path.exists():
                print(f"[exists]: {out_path}")
            else:
                out_path.write_text(json.dumps(holidays, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
                print(f"[created]: {out_path} ({len(holidays)} dates)")

    except Exception as e:
        print(f"[ERROR]: {e}")


if __name__ == "__main__":
    main()
