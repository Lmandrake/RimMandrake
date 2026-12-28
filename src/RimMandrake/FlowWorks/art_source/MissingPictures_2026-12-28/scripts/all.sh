#!/bin/bash
set -e
cd "$(dirname "$0")"
python3 finish.py
python3 fire.py
python3 align.py
python3 blue.py
python3 tint.py
