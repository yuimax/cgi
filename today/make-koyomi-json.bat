
@echo off
python fetch-koyomi-pages.py
for /L %%i in (2005, 1, 2027) do (
	python make-koyomi-json.py --year %%i --zassetsu
)
