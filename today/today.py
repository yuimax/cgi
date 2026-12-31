#!/usr/local/bin/python --

from datetime import date, datetime
import json
from pathlib import Path
import io
import sys
import os

# for Python 3.8
from typing import Dict, List, Union


def get_day_info(
    target_date: Union[date, datetime, None] = None,
    anniversaries_path: Union[str, Path, None] = "anniversaries.json",
    yearly_pattern: str = "anniversaries_{year}.json",
) -> Dict[str, Union[str, List[str]]]:
    """日付から西暦表記・和暦年号・干支（読み付き）・記念日一覧を返す。"""

    # Python 3.10 以降ではtypingモジュールを使わずに次のシグネチャで関数宣言する
    #
    # def get_day_info(
    #    target_date: date | datetime | None = None,
    #    anniversaries_path: str | Path | None = "anniversaries.json",
    #    yearly_pattern: str = "anniversaries_{year}.json",
    # ) -> dict[str, str | list[str]]:

    if target_date is None:
        target = datetime.now().date()
    elif isinstance(target_date, datetime):
        target = target_date.date()
    else:
        target = target_date

    base_path = Path(anniversaries_path) if anniversaries_path is not None else None
    base_dir = base_path.parent if base_path is not None else Path(".")

    # 1. 月、日、曜日
    weekdays = ("月", "火", "水", "木", "金", "土", "日")
    mdate = f"{target.month}月{target.day}日({weekdays[target.weekday()]})"

    # 2. 西暦年
    western = f"{target.year}年"

    # 3. 和暦年号（明治・大正・昭和・平成・令和）
    wareki = _to_wareki(target)

    # 4. 年の干支（十干、十二支）
    eto = _to_eto(target.year)

    # 5. 年の納音
    nacchin = _to_nacchin(target.year)

    # 6. 祝日JSONから国民の祝日を取得
    holidays = _load_holidays(base_dir, target)

    # 7. 通年JSON + 西暦年別JSONから「今日は何の日」を取得
    anniversaries = _load_anniversaries(target, anniversaries_path, yearly_pattern)
    
    # 8. 月日からWikipediaのリンクを取得
    wikipedia = _get_wikipedia_link(target.month, target.day)

    return {
        "mdate": mdate,
        "western": western,
        "wareki": wareki,
        "eto": eto,
        "nacchin": nacchin,
        "holidays": holidays,
        "anniversaries": anniversaries,
        "wikipedia": wikipedia,
    }

def _load_holidays(base_dir: Path, target: date) -> List[str]:
    json_path = base_dir / f"holiday_{target.year:04d}.json"
    key = f"{target.month:02d}-{target.day:02d}"
    return _load_json_entries(json_path, key)
    

def _get_wikipedia_link(month: int, day: int) -> str:
    url = f"https://ja.wikipedia.org/wiki/{month}%E6%9C%88{day}%E6%97%A5"
    text =  f"{month}月{day}日"
    return f'<a href="{url}">{text}</a>'


def _load_json_entries(path: Union[Path, None], key: str) -> List[str]:
    """指定JSONから対象キー（MM-DD）の記念日リストを安全に読み込む。"""
    if path is None or not path.exists():
        return []

    with path.open(encoding="utf-8") as f:
        data = json.load(f)

    if not isinstance(data, dict):
        return []

    entries = data.get(key, [])
    if isinstance(entries, list):
        return [str(item) for item in entries]
    return []


def _load_anniversaries(
    target: date,
    anniversaries_path: Union[str, Path, None],
    yearly_pattern: str,
) -> List[str]:
    # Python 3.10 以降ではtypingモジュールを使わずに次のシグネチャで関数宣言する
    #
    # def _load_anniversaries(
    #     target: date,
    #     anniversaries_path: str | Path | None,
    #     yearly_pattern: str,
    # ) -> list[str]:

    """通年JSONと西暦年別JSONを検索し、重複を除いて結合する。"""
    key = f"{target.month:02d}-{target.day:02d}"

    base_path = Path(anniversaries_path) if anniversaries_path is not None else None
    base_dir = base_path.parent if base_path is not None else Path(".")

    # 西暦年を含むファイル名（例: ./anniversaries_2026.json）
    yearly_filename = yearly_pattern.format(year=target.year)
    yearly_path = base_dir / yearly_filename

    combined = _load_json_entries(base_path, key) + _load_json_entries(yearly_path, key)

    # 順序を維持したまま重複排除
    return list(dict.fromkeys(combined))

def _to_wareki(target: date) -> str:
    """日付を和暦年号文字列に変換する（明治〜令和）。"""
    eras = (
        (date(2019, 5, 1), "令和", 2019),
        (date(1989, 1, 8), "平成", 1989),
        (date(1926, 12, 25), "昭和", 1926),
        (date(1912, 7, 30), "大正", 1912),
        (date(1873, 1, 1), "明治", 1873),
    )

    for start_date, name, start_year in eras:
        if target >= start_date:
            era_year = target.year - start_year + 1
            year_label = "元" if era_year == 1 else str(era_year)
            return f"{name}{year_label}年"

    if target >= date(1868, 9, 8):
        era_year = target.year - 1868 + 1
        year_label = "元" if era_year == 1 else str(era_year)
        return f"明治{year_label}年"

    return "明治より前"


def _to_eto(year: int) -> str:
    """西暦年から干支（漢字＋読み）を返す。"""
    stems = (
        ("甲", "きのえ"),
        ("乙", "きのと"),
        ("丙", "ひのえ"),
        ("丁", "ひのと"),
        ("戊", "つちのえ"),
        ("己", "つちのと"),
        ("庚", "かのえ"),
        ("辛", "かのと"),
        ("壬", "みずのえ"),
        ("癸", "みずのと"),
    )
    branches = (
        ("子", "ね"),
        ("丑", "うし"),
        ("寅", "とら"),
        ("卯", "う"),
        ("辰", "たつ"),
        ("巳", "み"),
        ("午", "うま"),
        ("未", "ひつじ"),
        ("申", "さる"),
        ("酉", "とり"),
        ("戌", "いぬ"),
        ("亥", "い"),
    )

    stem_kanji, stem_yomi = stems[(year - 4) % 10]
    branch_kanji, branch_yomi = branches[(year - 4) % 12]
    return f"{stem_kanji}{branch_kanji}({stem_yomi}{branch_yomi})"


def _to_nacchin(year: int) -> str:
    """西暦年から納音（漢字＋読み）を返す。"""
    nacchins = (
        ("海中金", "かいちゅうきん"),
        ("爐中火", "ろちゅうか"),
        ("大林木", "たいりんぼく"),
        ("路傍土", "ろぼうど"),
        ("釼鋒金", "じんぼうきん"),
        ("山頭火", "さんとうか"),
        ("澗下水", "かんかすい"),
        ("城頭土", "じょうとうど"),
        ("白鑞金", "はくろうきん"),
        ("楊柳木", "ようりゅうぼく"),
        ("井泉水", "せいせんすい"),
        ("屋上土", "おくじょうど"),
        ("霹靂火", "へきれきか"),
        ("松柏木", "しょうはくぼく"),
        ("長流水", "ちょうりゅうすい"),
        ("沙中金", "さちゅうきん"),
        ("山下火", "さんげか"),
        ("平地木", "へいちぼく"),
        ("壁上土", "へきじょうど"),
        ("金箔金", "きんぱくきん"),
        ("覆燈火", "ふくとうか"),
        ("天河水", "てんがすい"),
        ("大駅土", "たいえきど"),
        ("釵釧金", "さいせんきん"),
        ("桑柘木", "そうしゃくもく"),
        ("大溪水", "だいけいすい"),
        ("沙中土", "さちゅうど"),
        ("天上火", "てんじょうか"),
        ("柘榴木", "ざくろぼく"),
        ("大海水", "たいかいすい"),
    )

    nacchin_kanji, nacchin_yomi = nacchins[((year - 4) % 60) // 2]
    return f"{nacchin_kanji}({nacchin_yomi})"


def get_date(date_str: str) -> datetime:
    try:
        return datetime.fromisoformat(date_str)
    except:
        return datetime.now()

def make_li_elements(days: List[str]) -> str:
    return "" if len(days) == 0 else "<li>" + "</li>\n<li>".join(days) + "</li>\n"

if __name__ == "__main__":
    dt = get_date(os.environ.get("QUERY_STRING")) 
    info = get_day_info(dt,
        anniversaries_path="data/anniversaries.json",
        yearly_pattern="koyomi_db_{year}.json",
        )

    anniv_info = make_li_elements(info["anniversaries"])
    holiday_info = make_li_elements(info["holidays"])

    HTML = f"""
Content-Type: text/html; charset=utf-8

<!DOCTYPE html>
<html lang="ja">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<link rel="stylesheet" href="../lib/style.css">
<title>今日は何の日</title>
</head>
<body>
<div id="main">
<h2 class="title">今日は何の日</h2>
<ul>
<li>西暦: {info["western"]} {info["mdate"]}</li>
<li>和暦: {info["wareki"]} {info["mdate"]}</li>
<li>今年の干支: {info["eto"]}</li>
<li>今年の納音: {info["nacchin"]}</li>
{holiday_info}{anniv_info}<li>Wikipedia: {info["wikipedia"]}</li>
</ul>
</div>
</body>
</html>
""".lstrip()


sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
print(HTML)
