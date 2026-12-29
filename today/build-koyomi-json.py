"""国立天文台の暦要項HTMLから二十四節気・七十二候JSONを生成するCLI"""

from __future__ import annotations

import argparse
import json
import re
import datetime
from dataclasses import dataclass
from datetime import date, timedelta
from html.parser import HTMLParser
from pathlib import Path


@dataclass(frozen=True)
class TermEntry:
    solar_date: date
    name: str
    longitude: int | None
    time_str: str
    is_zassetsu: bool


SEKKI_YOMI: dict[str, str] = {
    "小寒": "しょうかん",
    "大寒": "だいかん",
    "立春": "りっしゅん",
    "雨水": "うすい",
    "啓蟄": "けいちつ",
    "春分": "しゅんぶん",
    "清明": "せいめい",
    "穀雨": "こくう",
    "立夏": "りっか",
    "小満": "しょうまん",
    "芒種": "ぼうしゅ",
    "夏至": "げし",
    "小暑": "しょうしょ",
    "大暑": "たいしょ",
    "立秋": "りっしゅう",
    "処暑": "しょしょ",
    "白露": "はくろ",
    "秋分": "しゅうぶん",
    "寒露": "かんろ",
    "霜降": "そうこう",
    "立冬": "りっとう",
    "小雪": "しょうせつ",
    "大雪": "たいせつ",
    "冬至": "とうじ",
}

ZASSETSU_YOMI: dict[str, str] = {
    "節分": "せつぶん",
    "彼岸": "ひがん",
    "八十八夜": "はちじゅうはちや",
    "入梅": "つゆいり",
    "半夏生": "はんげしょう",
    "二百十日": "にひゃくとおか",
    "土用": "どよう",
}

KOU_KIND: tuple[str, str, str] = ("初候", "次候", "末候")

KOU_BY_SEKKI: dict[str, tuple[str, str, str]] = {
    "立春": (
        "東風解凍(はるかぜこおりをとく)",
        "黄鶯睍睆(うぐいすなく)",
        "魚上氷(うおこおりをいずる)",
    ),
    "雨水": (
        "土脉潤起(つちのしょううるおいおこる)",
        "霞始靆(かすみはじめてたなびく)",
        "草木萌動(そうもくめばえいずる)",
    ),
    "啓蟄": (
        "蟄虫啓戸(すごもりむしとをひらく)",
        "桃始笑(ももはじめてさく)",
        "菜虫化蝶(なむしちょうとなる)",
    ),
    "春分": (
        "雀始巣(すずめはじめてすくう)",
        "桜始開(さくらはじめてひらく)",
        "雷乃発声(かみなりすなわちこえをはっす)",
    ),
    "清明": (
        "玄鳥至(つばめきたる)",
        "鴻雁北(こうがんかえる)",
        "虹始見(にじはじめてあらわる)",
    ),
    "穀雨": (
        "葭始生(あしはじめてしょうず)",
        "霜止出苗(しもやみてなえいづる)",
        "牡丹華(ぼたんはなさく)",
    ),
    "立夏": (
        "蛙始鳴(かわずはじめてなく)",
        "蚯蚓出(みみずいずる)",
        "竹笋生(たけのこしょうず)",
    ),
    "小満": (
        "蚕起食桑(かいこおきてくわをはむ)",
        "紅花栄(べにばなさかう)",
        "麦秋至(むぎのときいたる)",
    ),
    "芒種": (
        "蟷螂生(かまきりしょうず)",
        "腐草為蛍(くされたるくさほたるとなる)",
        "梅子黄(うめのみきばむ)",
    ),
    "夏至": (
        "乃東枯(なつかれくさかるる)",
        "菖蒲華(あやめはなさく)",
        "半夏生(はんげしょうず)",
    ),
    "小暑": (
        "温風至(あつかぜいたる)",
        "蓮始開(はすはじめてひらく)",
        "鷹乃学習(たかすなわちわざをならう)",
    ),
    "大暑": (
        "桐始結花(きりはじめてはなをむすぶ)",
        "土潤溽暑(つちうるおうてむしあつし)",
        "大雨時行(たいうときどきふる)",
    ),
    "立秋": (
        "涼風至(すずかぜいたる)",
        "寒蝉鳴(ひぐらしなく)",
        "蒙霧升降(ふかききりまとう)",
    ),
    "処暑": (
        "綿柎開(わたのはなしべひらく)",
        "天地始粛(てんちはじめてさむし)",
        "禾乃登(こくものすなわちみのる)",
    ),
    "白露": (
        "草露白(くさのつゆしろし)",
        "鶺鴒鳴(せきれいなく)",
        "玄鳥去(つばめさる)",
    ),
    "秋分": (
        "雷乃収声(かみなりすなわちこえをおさむ)",
        "蟄虫坏戸(むしかくれてとをふさぐ)",
        "水始涸(みずはじめてかるる)",
    ),
    "寒露": (
        "鴻雁来(こうがんきたる)",
        "菊花開(きくのはなひらく)",
        "蟋蟀在戸(きりぎりすとにあり)",
    ),
    "霜降": (
        "霜始降(しもはじめてふる)",
        "霎時施(こさめときどきふる)",
        "楓蔦黄(もみじつたきばむ)",
    ),
    "立冬": (
        "山茶始開(つばきはじめてひらく)",
        "地始凍(ちはじめてこおる)",
        "金盞香(きんせんかさく)",
    ),
    "小雪": (
        "虹蔵不見(にじかくれてみえず)",
        "朔風払葉(きたかぜこのはをはらう)",
        "橘始黄(たちばなはじめてきばむ)",
    ),
    "大雪": (
        "閉塞成冬(そらさむくふゆとなる)",
        "熊蟄穴(くまあなにこもる)",
        "鱖魚群(さけのうおむらがる)",
    ),
    "冬至": (
        "乃東生(なつかれくさしょうず)",
        "麋角解(さわしかのつのおつる)",
        "雪下出麦(ゆきわたりてむぎいづる)",
    ),
    "小寒": (
        "芹乃栄(せりすなわちさかう)",
        "水泉動(しみずあたたかをふくむ)",
        "雉始雊(きじはじめてなく)",
    ),
    "大寒": (
        "款冬華(ふきのはなさく)",
        "水沢腹堅(さわみずこおりつめる)",
        "鶏始乳(にわとりとやにつく)",
    ),
}


class KoyomiTableParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.in_cell = False
        self.is_td = False
        self.cell_class = ""
        self.buf: list[str] = []
        self.current_row: list[tuple[str, str]] = []
        self.rows: list[list[tuple[str, str]]] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attr_map = {k: (v or "") for k, v in attrs}
        if tag == "tr":
            self.current_row = []
        elif tag in ("td", "th"):
            self.in_cell = True
            self.is_td = tag == "td"
            self.cell_class = attr_map.get("class", "")
            self.buf = []

    def handle_data(self, data: str) -> None:
        if self.in_cell:
            self.buf.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag in ("td", "th") and self.in_cell:
            text = re.sub(r"\s+", " ", "".join(self.buf)).strip()
            if self.is_td:
                self.current_row.append((self.cell_class, text))
            self.in_cell = False
            self.is_td = False
        elif tag == "tr" and self.current_row:
            self.rows.append(self.current_row)
            self.current_row = []


def parse_koyomi_html(path_base:str, year: int) -> list[TermEntry]:
    html_path = Path(f"{path_base}_page_{year:04d}.html")
    parser = KoyomiTableParser()
    parser.feed(html_path.read_text(encoding="utf-8"))

    date_re = re.compile(r"(\d{1,2})月(\d{1,2})日")
    entries: list[TermEntry] = []

    for row in parser.rows:
        if len(row) < 3:
            continue
        cls, name = row[0]
        if not name:
            continue
        m_date = date_re.search(row[2][1])
        if not m_date:
            continue
        lon_text = row[1][1]
        lon = int(re.sub(r"\D", "", lon_text)) if re.search(r"\d", lon_text) else None
        time_str = row[3][1] if len(row) >= 4 else ""
        is_zassetsu = "zasetu" in cls
        entries.append(
            TermEntry(
                solar_date=date(year, int(m_date.group(1)), int(m_date.group(2))),
                name=name,
                longitude=lon,
                time_str=time_str,
                is_zassetsu=is_zassetsu,
            )
        )

    entries = sorted(entries, key=lambda e: (e.solar_date, e.is_zassetsu))
    return entries


def build_json(all_entries: list[TermEntry], year: int, zassetsu: bool = False) -> dict[str, list[str]]:
    result: dict[str, list[str]] = {}

    def add(mmdd: str, value: str) -> None:
        bucket = result.setdefault(mmdd, [])
        if value not in bucket:
            bucket.append(value)

    for entry in all_entries:
        if entry.is_zassetsu:
            if zassetsu:
                yomi = ZASSETSU_YOMI.get(entry.name)
                label = f"{entry.name}({yomi})" if yomi else entry.name
                add(entry.solar_date.strftime("%m-%d"), f"雑節: {label}")
            continue

        yomi = SEKKI_YOMI.get(entry.name)
        label = f"{entry.name}({yomi})" if yomi else entry.name
        if entry.solar_date.year == year:
            add(entry.solar_date.strftime("%m-%d"), f"二十四節気: {label}")

        kou_triple = KOU_BY_SEKKI.get(entry.name)
        if kou_triple:
            for idx, kou in enumerate(kou_triple):
                kou_date = entry.solar_date + timedelta(days=idx * 5)
                if kou_date.year == year:
                    add(kou_date.strftime("%m-%d"), f"七十二候: [{entry.name} {KOU_KIND[idx]}] {kou}")

    return dict(sorted(result.items()))


def main() -> None:
    # コマンドラインを解析する
    parser = argparse.ArgumentParser(
        description="国立天文台の暦要項HTMLから二十四節気七十二候のJSONを作成します")
    args = parser.parse_args()

    dt_now = datetime.datetime.now()
    year_from = 2005
    year_to = dt_now.year + 1 if dt_now.month >= 3 else year_to

    path_base = "data/koyomi"
    for year in range(year_from, year_to + 1):
        # (year-1)年度の二十四節気と、year年度の二十四節気を得る。結果には雑節も含まれる。
        last_entries = parse_koyomi_html(path_base, year - 1)
        year_entries = parse_koyomi_html(path_base, year)

        # (year-1)年度の最後の1要素(冬至)と、year年度の全要素を結合する。25節気+雑節になる。
        all_entries = last_entries[-1:] + year_entries
        
        # 25節気から75候を算出してデータに追加し、
        # それらの中からyear年に属するデータのみ採用する。
        data = build_json(all_entries, year, zassetsu=True)

        # 結果をJSONファイルに出力する
        json_text = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
        output_json_path = Path(f"{path_base}_db_{year:04d}.json")
        output_json_path.write_text(json_text, encoding="utf-8")

        # レポート出力
        str_path = str(output_json_path).replace("\\", "/")
        print(f"[CREATED]: {str_path} ({len(data)} entries)")

if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print(f"[ERROR]: {e}")

