# -*- coding: utf-8 -*-
"""Sunucusuz TEK DOSYA sürümü üretir: dist/ToprakBilimKasifi_tek_dosya.html
Soru havuzu, CSS, arayüz ve yerel arka uç tek bir HTML içine gömülür; telefonda dokununca açılır."""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from questions_seed import QUESTIONS  # noqa: E402
from version import VERSION  # noqa: E402


def read(p):
    with open(os.path.join(ROOT, p), encoding="utf-8") as f:
        return f.read()


def safe_script(s):
    return s.replace("</script", "<\\/script")


def build():
    html = read("static/index.html")
    css = read("static/style.css")
    qjson = json.dumps(QUESTIONS, ensure_ascii=False, separators=(",", ":"))
    head_cut = html.index('<link rel="manifest"')
    head_end = html.index("</head>")
    html = html[:head_cut] + "<style>\n" + css + "\n</style>\n" + html[head_end:]
    scripts = ("<script>window.__QUESTIONS__=%s;window.__VERSION__=%s;</script>\n<script>\n%s\n</script>\n<script>\n%s\n</script>\n"
               % (safe_script(qjson), json.dumps(VERSION), safe_script(read("static/localbackend.js")), safe_script(read("static/app.js"))))
    html = html.replace('<script src="app.js"></script>', scripts)
    assert "window.__LOCAL_API__" in html and "__QUESTIONS__" in html
    out = os.path.join(ROOT, "dist")
    os.makedirs(out, exist_ok=True)
    path = os.path.join(out, "ToprakBilimKasifi_tek_dosya.html")
    with open(path, "w", encoding="utf-8") as f:
        f.write(html)
    print("Tek dosya hazır:", path, "(%d KB)" % (len(html.encode("utf-8")) // 1024))
    return path


if __name__ == "__main__":
    build()
