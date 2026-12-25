#!/usr/bin/env python3
"""Real screenshot thumbnails via headless Chromium (Playwright).

Usage: python3 scripts/screenshot_thumbs.py [slug ...]  (default: all)
Writes templates/thumbs/<slug>.png (960x600). Optional step; SVG thumbs
from batch_enhance.py remain the fallback.
"""
import json, os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TPL = os.path.join(ROOT, "templates")

def main():
    from playwright.sync_api import sync_playwright
    cat = json.load(open(os.path.join(TPL, "catalog.json"), encoding="utf-8"))
    slugs = sys.argv[1:] or [t["slug"] for t in cat["templates"]]
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        pg = b.new_page(viewport={"width": 1280, "height": 800}, device_scale_factor=0.5)
        for slug in slugs:
            pg.goto("file://" + os.path.join(TPL, slug, "index.html"))
            pg.wait_for_timeout(250)
            pg.screenshot(path=os.path.join(TPL, "thumbs", slug + ".png"),
                          clip={"x": 0, "y": 0, "width": 1280, "height": 800})
            print("shot", slug)
        b.close()
    print(f"screenshots={len(slugs)}")

if __name__ == "__main__":
    main()
