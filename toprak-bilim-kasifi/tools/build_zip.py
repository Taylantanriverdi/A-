# -*- coding: utf-8 -*-
"""Teslim paketi üretir: dist/ToprakBilimKasifi_V<sürüm>.zip
Pakete temiz, soruları yüklü bir data/toprak.db konur (kullanıcı verisi paketlenmez)."""
import os
import sqlite3
import sys
import tempfile
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import db  # noqa: E402
from version import VERSION  # noqa: E402

INCLUDE_FILES = ["app.py", "engine.py", "db.py", "questions_seed.py", "gen_logic.py", "gen_visual.py", "gen_memory.py", "gen_problem.py", "gen_music.py", "version.py", "requirements.txt", "README.md",
                 "CHANGELOG.md", "BASLAT_WINDOWS.bat", "baslat_mac_linux.sh", ".gitignore"]
INCLUDE_DIRS = ["static", "tests", "docs", "tools"]


def fresh_db(path):
    conn = db.connect(path)
    db.init_db(conn)
    conn.close()
    c = sqlite3.connect(path)
    c.execute("VACUUM")
    c.close()


def main():
    dbfile = os.path.join(ROOT, "data", "toprak.db")
    os.makedirs(os.path.dirname(dbfile), exist_ok=True)
    tmp = os.path.join(tempfile.mkdtemp(), "toprak.db")
    fresh_db(tmp)
    out = os.path.join(ROOT, "dist")
    os.makedirs(out, exist_ok=True)
    name = "ToprakBilimKasifi_V%s.zip" % VERSION
    top = "ToprakBilimKasifi_V%s/" % VERSION
    with zipfile.ZipFile(os.path.join(out, name), "w", zipfile.ZIP_DEFLATED) as z:
        for f in INCLUDE_FILES:
            z.write(os.path.join(ROOT, f), top + f)
        for d in INCLUDE_DIRS:
            for base, dirs, files in os.walk(os.path.join(ROOT, d)):
                dirs[:] = [x for x in dirs if x != "__pycache__"]
                for fn in files:
                    if fn.endswith(".pyc"):
                        continue
                    full = os.path.join(base, fn)
                    z.write(full, top + os.path.relpath(full, ROOT).replace(os.sep, "/"))
        z.write(tmp, top + "data/toprak.db")
    print("Paket hazır:", os.path.join(out, name))


if __name__ == "__main__":
    main()
