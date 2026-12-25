"""Seed a fresh DB and export the static preview used by GitHub Pages."""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.chdir(ROOT)

from app.db import db, seed
from app.render import export_release

seed()
conn = db()
try:
    result = export_release(conn, os.environ.get("BASE_URL", ""))
finally:
    conn.close()

# Pages serves this repo under /website-template/, so root-absolute nav links
# from the dynamic app must become relative in the static preview.
replacements = {
    'href="/"': 'href="index.html"',
    'href="/list"': 'href="list.html"',
    'href="/admin"': 'href="https://github.com/curzydj8/website-template#本地完整测试后台编辑器api"',
}
dist = os.path.join(ROOT, "dist")
for name in os.listdir(dist):
    if name.endswith(".html"):
        path = os.path.join(dist, name)
        with open(path, encoding="utf-8") as fh:
            text = fh.read()
        for old, new in replacements.items():
            text = text.replace(old, new)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text)

# Include the original template library in the Pages preview.
import shutil
src = os.path.join(ROOT, "templates")
if os.path.isdir(src):
    shutil.copytree(src, os.path.join(dist, "templates"), dirs_exist_ok=True)
    print("templates copied:", len(os.listdir(src)))

print("exported:", ", ".join(result["files"]))
