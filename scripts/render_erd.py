"""Render docs/erd.mmd (Mermaid, Crow's Foot notation) to docs/ERD.png.

Usage:  python scripts/render_erd.py      (needs internet for the Mermaid library)
"""
import json
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
source = (ROOT / "docs" / "erd.mmd").read_text()

html = f"""<!doctype html><html><head><meta charset="utf-8">
<script src="https://cdn.jsdelivr.net/npm/mermaid@10.9.1/dist/mermaid.min.js"></script>
<style>body{{margin:0;background:#fff;font-family:Arial,sans-serif}} #out{{display:inline-block;padding:24px}}</style>
</head><body><div id="out"></div>
<script>
mermaid.initialize({{startOnLoad:false, theme:'neutral', er:{{useMaxWidth:false, layoutDirection:'TB'}}}});
mermaid.render('erd', {json.dumps(source)}).then(r => {{
  document.getElementById('out').innerHTML = r.svg; document.body.dataset.done = '1';
}});
</script></body></html>"""

with sync_playwright() as p:
    browser = p.chromium.launch(channel="chrome", headless=True)
    page = browser.new_page(device_scale_factor=2, viewport={"width": 1800, "height": 1200})
    page.set_content(html)
    page.wait_for_selector("body[data-done='1']", timeout=30000)
    page.locator("#out").screenshot(path=str(ROOT / "docs" / "ERD.png"))
    browser.close()
print("saved docs/ERD.png")
