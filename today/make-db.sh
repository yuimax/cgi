#!/bin/sh
python3 fetch-koyomi-pages.py
python3 build-koyomi-json.py
python3 build-holiday-json.py

