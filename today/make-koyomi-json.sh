#!/bin/sh
python3 fetch-koyomi-pages.py
for i in $(seq 2005 2027); do
	python3 make-koyomi-json.py --year "$i" --zassetsu
done
