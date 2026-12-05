#!/usr/bin/env bash
# Toprak Bilim Kaşifi - macOS / Linux başlatıcı
cd "$(dirname "$0")" || exit 1
if [ ! -x .venv/bin/python ]; then
  python3 -m venv .venv || { echo "Python 3 bulunamadı"; exit 1; }
fi
.venv/bin/python -c "import flask" 2>/dev/null || .venv/bin/python -m pip install -r requirements.txt
exec .venv/bin/python app.py
