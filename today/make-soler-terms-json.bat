@echo off
setlocal

REM dataディレクトリを作る
set DataDir=data
if not exist %DataDir% mkdir %DataDir%

REM 国立天文台のサイトから、2025年、2026年、2027年の二十四節気データを取得する
set BaseURL=https://eco.mtk.nao.ac.jp/koyomi/yoko
python fetch-solar-terms.py %BaseURL%/2025/rekiyou252.html --output %DataDir%\solar_terms_2025.json
python fetch-solar-terms.py %BaseURL%/2026/rekiyou262.html --output %DataDir%\solar_terms_2026.json
python fetch-solar-terms.py %BaseURL%/2027/rekiyou272.html --output %DataDir%\solar_terms_2027.json
