"""Reads public headline feeds from several finance sites and finds the stocks they
write about, with a plain label for each mention (Upgrade, Downgrade, Buy-leaning,
Caution-leaning, ...).

Only what a site publishes in its own public feed is used: headline, short summary,
link, date. Article pages are never fetched, paid or members-only picks (for example
Motley Fool Stock Advisor) cannot appear, and every item links back to its source.

Add or remove sites by editing feeds.txt (one per line:  Name | https://feed-url).
A site that fails to load is reported on the Picks tab; nothing is invented.
"""
import os
import re
import html as htmllib
import xml.etree.ElementTree as ET

import pandas as pd

from bw_sources import BANK_NAMES

UA = "Mozilla/5.0 (compatible; BreakoutWatch/3.0; personal stock learning project)"

DEFAULT_FEEDS = [
    ("The Motley Fool", "http://feeds.fool.com/usmf/foolwatch"),
    ("Nasdaq.com Stocks", "https://www.nasdaq.com/feed/rssoutbound?category=Stocks"),
    ("Nasdaq.com Earnings", "https://www.nasdaq.com/feed/rssoutbound?category=Earnings"),
    ("MarketWatch", "https://feeds.marketwatch.com/marketwatch/topstories"),
    ("CNBC Top News", "https://www.cnbc.com/id/100003114/device/rss/rss.html"),
    ("CNBC Finance", "https://www.cnbc.com/id/10000664/device/rss/rss.html"),
    ("Seeking Alpha", "https://seekingalpha.com/feed.xml"),
    ("Investing.com", "https://www.investing.com/rss/news.rss"),
    ("Benzinga Upgrades", "https://feeds2.benzinga.com/topic/top-upgrades"),
]

EXCH_RE = re.compile(r"\b(?:NASDAQ|NYSE|NYSEMKT|NYSEARCA|NYSE American|AMEX|BATS|CBOE)\s*:\s*([A-Z]{1,5}(?:[.\-][A-Z]{1,2})?)\b")
CASH_RE = re.compile(r"(?<![A-Za-z0-9])\$([A-Z]{1,5})\b")
PAREN_RE = re.compile(r"\(([A-Z]{3,5})\)")
NOT_TICKERS = {"CEO", "CFO", "IPO", "ETF", "EPS", "GDP", "FDA", "SEC", "USA", "ESG", "IRS", "FED", "CPI", "PPI", "API", "NYSE",
               "FOMC", "THE", "FAQ", "USD", "EUR", "OTC", "ETFS", "ADR", "ADRS", "SPAC", "LLC", "INC"}

UP_RE = re.compile(r"\b(upgrade[sd]?|raised? (?:to|its rating)|price target (?:raised|boosted|increased|hiked)|raises? (?:its )?price target|"
                   r"boosts? (?:its )?price target|lifts? (?:its )?price target)\b", re.I)
DOWN_RE = re.compile(r"\b(downgrade[sd]?|cuts? (?:its )?price target|lowers? (?:its )?price target|price target (?:cut|lowered|slashed))\b", re.I)
INIT_RE = re.compile(r"\b(initiate[sd]?|initiating|starts? coverage|assumes? coverage|reiterate[sd]?)\b", re.I)
POS_RE = re.compile(r"\b(buy|buying|bargain|undervalued|no.brainer|best stocks?|top stocks?|bullish|outperform\w*|overweight|"
                    r"millionaire.maker|soar\w*|surge[sd]?|strong buy|beat[s]? estimates|record (?:revenue|earnings|high))\b", re.I)
NEG_RE = re.compile(r"\b(sell|selling|avoid|overvalued|bubble|bearish|underperform\w*|underweight|dump|warning|crash\w*|plunge\w*|"
                    r"red flag|worst stocks?|miss(?:es|ed)? estimates|tumble[sd]?|slump\w*)\b", re.I)


def clean_text(s, limit=None):
    s = htmllib.unescape(re.sub(r"<[^>]+>", " ", s or ""))
    s = re.sub(r"\s+", " ", s).strip()
    if limit and len(s) > limit:
        s = s[:limit].rsplit(" ", 1)[0].rstrip(",;: ") + "..."
    return s


def read_feed_list(path):
    """feeds.txt -> [(name, url)]. Falls back to the built-in list if the file is missing or empty."""
    out = []
    if path and os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            for line in f:
                s = line.split("#", 1)[0].strip()
                if "|" in s:
                    name, url = [x.strip() for x in s.split("|", 1)]
                    if name and url.lower().startswith(("http://", "https://")):
                        out.append((name, url))
    return out or list(DEFAULT_FEEDS)


def find_tickers(text, universe):
    """Tickers named in a piece of text. Everything must be a real listed symbol (in `universe`).

    Safe pattern first: exchange-prefixed (NASDAQ: AAPL). Then $AAPL, then (AAPL).
    """
    found = []

    def add(t):
        t = t.upper().replace(".", "-")
        if t in universe and t not in NOT_TICKERS and t not in found:
            found.append(t)
    for m in EXCH_RE.finditer(text):
        add(m.group(1))
    for m in CASH_RE.finditer(text):
        add(m.group(1))
    for m in PAREN_RE.finditer(text):
        add(m.group(1))
    return found


BUY_TERMS = re.compile(r"\b(strong buy|buy|outperform|overweight|accumulate|top pick|market outperform|sector outperform|conviction buy)\b", re.I)
SELL_TERMS = re.compile(r"\b(strong sell|sell|underperform|underweight|market underperform|sector underperform)\b", re.I)
HOLD_TERMS = re.compile(r"\b(hold|neutral|equal[- ]weight|market perform|sector perform|peer perform|in[- ]line|mixed)\b", re.I)
# "... to Overweight", "rated Neutral", "with a Sell rating": the rating a firm gives is the clearest signal
GIVEN_RE = re.compile(r"\b(?:to|at|rated?|rating of|with an?|maintains?|reiterates?)\s+(strong buy|buy|outperform|overweight|accumulate|top pick|market outperform|sector outperform|"
                      r"hold|neutral|equal[- ]weight|market perform|sector perform|peer perform|in[- ]line|sell|strong sell|underperform|underweight|market underperform|sector underperform)\b", re.I)


def bucket_of(term):
    t = term.lower()
    if SELL_TERMS.search(t):
        return "sell"
    if BUY_TERMS.search(t):
        return "buy"
    if HOLD_TERMS.search(t):
        return "hold"
    return None


def stance_of(text):
    """('buy' | 'hold' | 'sell' | None, the words it was based on).

    Uses the rating a firm gives ("to Overweight", "rated Neutral") when the text says one, otherwise counts
    rating words. Overweight/outperform count as buy; equal-weight/neutral/market perform as hold;
    underweight/underperform as sell.
    """
    m = GIVEN_RE.search(text)
    if m:
        return bucket_of(m.group(1)), [m.group(1).lower()]
    b, h, s = ([x.group(0).lower() for x in r.finditer(text)] for r in (BUY_TERMS, HOLD_TERMS, SELL_TERMS))
    n = {"buy": len(b), "hold": len(h), "sell": len(s)}
    top = max(n, key=n.get)
    if n[top] == 0 or sorted(n.values())[-2] == n[top]:
        return None, []
    return top, {"buy": b, "hold": h, "sell": s}[top]


def classify(text):
    """(label, tone, matched words). Tone is up, down or mixed."""
    ups = [m.group(0).lower() for m in UP_RE.finditer(text)]
    downs = [m.group(0).lower() for m in DOWN_RE.finditer(text)]
    inits = [m.group(0).lower() for m in INIT_RE.finditer(text)]
    pos = [m.group(0).lower() for m in POS_RE.finditer(text)]
    neg = [m.group(0).lower() for m in NEG_RE.finditer(text)]
    matched = sorted(set(ups + downs + inits + pos + neg))
    if ups and not downs:
        return "Upgrade", "up", matched
    if downs and not ups:
        return "Downgrade", "down", matched
    if len(pos) > len(neg):
        return "Buy-leaning", "up", matched
    if len(neg) > len(pos):
        return "Caution-leaning", "down", matched
    if inits:
        return "Coverage", "mixed", matched
    return "Mentioned", "mixed", matched


def parse_feed(xml_bytes, source, universe, limit=60):
    """One site's feed -> list of articles that name at least one listed stock."""
    if len(xml_bytes) > 3_000_000 or b"<!ENTITY" in xml_bytes:
        raise ValueError("the feed looked unsafe or too large, so it was skipped")
    xml_bytes = re.sub(rb"<!DOCTYPE[^>\[]*>", b"", xml_bytes)
    root = ET.fromstring(xml_bytes)
    items = root.findall(".//item")
    atom = False
    if not items:
        items = root.findall(".//{http://www.w3.org/2005/Atom}entry")
        atom = True
    out, total = [], 0
    for it in items[:limit]:
        def txt(tag):
            el = it.find(tag)
            return (el.text or "").strip() if el is not None and el.text else ""
        if atom:
            ns = "{http://www.w3.org/2005/Atom}"
            title = txt(ns + "title")
            link_el = it.find(ns + "link")
            link = link_el.get("href", "") if link_el is not None else ""
            desc = txt(ns + "summary") or txt(ns + "content")
            date = txt(ns + "updated") or txt(ns + "published")
        else:
            title, link, desc, date = txt("title"), txt("link"), txt("description"), txt("pubDate")
        if not title:
            continue
        total += 1
        everything = " ".join([title, desc] + [(e.text or "") for e in it.iter() if e.text and e.tag.split("}")[-1] in ("category", "subject")])
        tickers = find_tickers(clean_text(title) + " " + clean_text(desc) + " " + everything, universe)
        if not tickers:
            continue
        text = clean_text(title) + ". " + clean_text(desc)
        label, tone, matched = classify(text)
        stance, st_words = stance_of(text)
        if stance and label in ("Mentioned", "Coverage"):
            label = {"buy": "Buy-leaning", "hold": "Hold-leaning", "sell": "Caution-leaning"}[stance]
            tone = {"buy": "up", "hold": "mixed", "sell": "down"}[stance]
        matched = sorted(set(matched + st_words))
        banks = []
        for key, name in BANK_NAMES:
            if (" " + key) in (" " + text.lower()) and name not in banks:
                banks.append(name)
        when = ""
        try:
            when = pd.to_datetime(date, utc=True).strftime("%b %d")
        except Exception:
            pass
        url = link if link.lower().startswith(("http://", "https://")) else ""
        if url.startswith("http://"):
            url = "https://" + url[7:]
        out.append(dict(source=source, title=clean_text(title, 160), url=url, summary=clean_text(desc, 220),
                        date=when, tickers=tickers[:5], label=label, tone=tone, matched=matched, stance=stance, banks=banks[:3]))
    return out, total


def fetch(url, timeout=25):
    import requests
    r = requests.get(url, headers={"User-Agent": UA, "Accept": "application/rss+xml, application/xml, text/xml, */*"}, timeout=timeout)
    r.raise_for_status()
    return r.content


def collect(feeds, universe, fetcher=None):
    """Read every feed on its own. Returns (articles, status). One failure never stops the rest."""
    fetcher = fetcher or fetch
    articles, status = [], []
    for name, url in feeds:
        try:
            arts, total = parse_feed(fetcher(url), name, universe)
            articles += arts
            status.append(dict(name=name, url=url, ok=True, read=total, used=len(arts), error=""))
        except Exception as ex:
            status.append(dict(name=name, url=url, ok=False, read=0, used=0, error="%s: %s" % (type(ex).__name__, str(ex)[:90])))
    return articles, status


def by_stock(articles):
    """Group articles by ticker -> {ticker: [article, ...]} with the newest feed order kept."""
    out = {}
    for a in articles:
        for t in a["tickers"]:
            out.setdefault(t, []).append(a)
    return out
