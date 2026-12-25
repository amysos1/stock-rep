"""Breakout Watch site writer (version 3).

The site is a small set of static files, so it loads fast and works on GitHub Pages:
  index.html   the page shell (header, tabs, version number)
  style.css    green and white look          (copied from bw_style.css)
  app.js       tabs, screener, charts        (copied from bw_app.js)
  stocks.js    today's numbers for every scanned stock
  charts.js    price history for the stocks that have charts

Nothing here makes up numbers; it only writes out what it is given.
"""
import html
import json
import os
import shutil

import bw_core as bc

HERE = os.path.dirname(os.path.abspath(__file__))

MESSAGES = [
    "Every chart you read makes the next one easier.",
    "Small steps, steady growth.",
    "Patience is a strategy too.",
    "Checking the facts first is a great habit.",
    "You are building a skill that lasts.",
    "Curiosity beats guessing, every time.",
    "Learning something new today? That counts as progress.",
    "Slow and steady is a perfectly good pace.",
]


def mascot(mood="happy", cls=""):
    cheeks = '<circle cx="26" cy="58" r="4.5" fill="#ffd9d2" opacity=".85"/><circle cx="54" cy="58" r="4.5" fill="#ffd9d2" opacity=".85"/>'
    if mood == "sleepy":
        eyes = ('<path d="M26 52 Q31 56 36 52" stroke="#1c3226" stroke-width="2.6" fill="none" stroke-linecap="round"/>'
                '<path d="M44 52 Q49 56 54 52" stroke="#1c3226" stroke-width="2.6" fill="none" stroke-linecap="round"/>')
        mouth = '<path d="M36 64 Q40 61 44 64" stroke="#1c3226" stroke-width="2.4" fill="none" stroke-linecap="round"/>'
        extra = '<text x="58" y="38" font-family="Fredoka,sans-serif" font-size="13" font-weight="600" fill="#5cc78c">z</text>'
    else:
        eyes = ('<ellipse class="eye" cx="31" cy="52" rx="2.8" ry="3.6" fill="#1c3226"/>'
                '<ellipse class="eye" cx="49" cy="52" rx="2.8" ry="3.6" fill="#1c3226"/>')
        if mood == "calm":
            mouth = '<path d="M35 63 H45" stroke="#1c3226" stroke-width="2.4" fill="none" stroke-linecap="round"/>'
            extra = ""
        else:
            mouth = '<path d="M33 61 Q40 69 47 61" stroke="#1c3226" stroke-width="2.6" fill="none" stroke-linecap="round"/>'
            extra = ('<path class="twinkle" d="M66 22 L68 28 L74 30 L68 32 L66 38 L64 32 L58 30 L64 28Z" fill="#f2c94c"/>' if mood == "excited" else "")
    return ('<svg class="mascot %s" viewBox="0 0 80 80" aria-hidden="true"><g class="leaves">'
            '<path d="M40 25 C40 14 33 9 24 10 C24 19 31 25 40 25Z" fill="#5cc78c"/>'
            '<path d="M40 25 C40 14 47 9 56 10 C56 19 49 25 40 25Z" fill="#2f9e63"/></g>'
            '<path d="M40 25 V32" stroke="#2f9e63" stroke-width="3" stroke-linecap="round"/>'
            '<circle cx="40" cy="55" r="24" fill="#e2f5e9" stroke="#5cc78c" stroke-width="2.5"/>%s%s%s%s</svg>') % (cls, eyes, cheeks, mouth, extra)


def js_json(obj):
    """JSON that is safe inside a <script> file."""
    return json.dumps(obj, separators=(",", ":"), default=float, allow_nan=False).replace("</", "<\\/")


def write_assets(site, meta, cols, rows, arts, feeds, cal, analyst, log, charts, caps=None, moves=None, extra=None):
    os.makedirs(site, exist_ok=True)
    v = bc.VERSION
    bw = dict(meta=meta, cols=cols, rows=rows, arts=arts, feeds=feeds, cal=cal, analyst=analyst, log=log, caps=caps or {}, moves=moves or [])
    bw.update(extra or {})
    with open(os.path.join(site, "stocks.js"), "w", encoding="utf-8") as f:
        f.write("window.BW=" + js_json(bw) + ";\n")
    with open(os.path.join(site, "charts.js"), "w", encoding="utf-8") as f:
        f.write("window.BW_CHARTS=" + js_json(charts) + ";\n")
    shutil.copyfile(os.path.join(HERE, "bw_style.css"), os.path.join(site, "style.css"))
    shutil.copyfile(os.path.join(HERE, "bw_app.js"), os.path.join(site, "app.js"))
    with open(os.path.join(site, "index.html"), "w", encoding="utf-8") as f:
        f.write(index_html(meta))
    open(os.path.join(site, ".nojekyll"), "w").close()


def index_html(meta):
    v = html.escape(bc.VERSION)
    upd = html.escape(meta.get("updated", ""))
    note = html.escape(meta.get("universe_note", ""))
    return ("""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Breakout Watch</title>
<meta name="description" content="A free stock study site: real prices, breakout scores, charts and explanations.">
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Fredoka:wght@500;600&family=Nunito:wght@400;700;800&display=swap">
<link rel="stylesheet" href="style.css?v=__V__">
</head><body>
<header class="top"><div class="top-in">
  <div class="brand">__MASCOT__<div class="txt"><h1>Breakout Watch <span class="ver" title="Site version">v__V__</span></h1><span class="cheer" id="cheer">__MSG__</span></div>
  <div class="asof">Prices updated<br>__UPD__</div></div>
  <nav class="tabs" id="tabs" aria-label="Sections"></nav>
</div></header>
<main id="view"><p class="muted">Loading today's numbers...</p></main>
<div id="mascot-tpl" hidden>__MASCOT2__</div>
<footer><p><b>Breakout Watch v__V__</b> &middot; updated __UPD__ &middot; Stocks: __NOTE__. Prices and volume: Yahoo Finance through the free yfinance tool. Recommendation headlines come from each site's public feed and link back to the original.</p>
<p>For learning only. This is not financial advice, and no one can know where a stock will go. Never risk money you cannot afford to lose.</p></footer>
<noscript><p style="padding:16px">This page needs JavaScript to show the tables and charts.</p></noscript>
<script src="stocks.js?v=__V__"></script><script src="charts.js?v=__V__"></script><script src="app.js?v=__V__"></script>
</body></html>
""").replace("__V__", v).replace("__UPD__", upd).replace("__NOTE__", note).replace("__MSG__", html.escape(MESSAGES[0])).replace("__MASCOT__", mascot("happy")).replace("__MASCOT2__", mascot("excited", "sm"))


def waiting_html():
    return ("<!doctype html><html lang=\"en\"><head><meta charset=\"utf-8\"><meta name=\"viewport\" content=\"width=device-width,initial-scale=1\">"
            "<title>Breakout Watch</title><link rel=\"stylesheet\" href=\"https://fonts.googleapis.com/css2?family=Fredoka:wght@500;600&family=Nunito:wght@400;700&display=swap\">"
            "<style>body{margin:0;font:16px/1.6 Nunito,system-ui,sans-serif;color:#1c3226;display:flex;min-height:100vh;align-items:center;justify-content:center;text-align:center;padding:24px}"
            "h1{font-family:Fredoka,sans-serif;color:#1a7545;margin:0}.box{max-width:460px;display:flex;flex-direction:column;align-items:center;gap:12px}.mascot{width:90px;height:90px}</style></head>"
            "<body><div class=\"box\">" + mascot("happy") + "<h1>Breakout Watch v" + bc.VERSION + "</h1><p>Your first update is on its way. Open the Actions tab in your GitHub project and run \"Update site\" to fill this page with real prices.</p>"
            "<p style=\"color:#587263\">No numbers are shown until they are real.</p></div></body></html>")
