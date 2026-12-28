#!/bin/sh

# dataディレクトリを作る
DATA_DIR="data"
mkdir -p "$DATA_DIR"

# 国立天文台のサイトから、2025年、2026年、2027年の二十四節気データを取得する
BASE_URL="https://eco.mtk.nao.ac.jp/koyomi/yoko"
python3 fetch-solar-terms.py "$BASE_URL/2025/rekiyou252.html" --output "$DATA_DIR/solar_terms_2025.json"
python3 fetch-solar-terms.py "$BASE_URL/2026/rekiyou262.html" --output "$DATA_DIR/solar_terms_2026.json"
python3 fetch-solar-terms.py "$BASE_URL/2027/rekiyou272.html" --output "$DATA_DIR/solar_terms_2027.json"
