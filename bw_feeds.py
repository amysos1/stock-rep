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
import html as _h

import pandas as pd

from bw_sources import BANK_NAMES

UA = "Mozilla/5.0 (compatible; BreakoutWatch/3.3; personal stock learning project)"

GN = "https://news.google.com/rss/search?hl=en-US&gl=US&ceid=US:en&q="
DEFAULT_FEEDS = [
    ("The Motley Fool", "http://feeds.fool.com/usmf/foolwatch"),
    ("Seeking Alpha", "https://seekingalpha.com/feed.xml"),
    ("Nasdaq.com Stocks", "https://www.nasdaq.com/feed/rssoutbound?category=Stocks"),
    ("Nasdaq.com Earnings", "https://www.nasdaq.com/feed/rssoutbound?category=Earnings"),
    ("MarketWatch", "https://feeds.marketwatch.com/marketwatch/topstories"),
    ("CNBC Top News", "https://www.cnbc.com/id/100003114/device/rss/rss.html"),
    ("CNBC Finance", "https://www.cnbc.com/id/10000664/device/rss/rss.html"),
    ("Yahoo Finance", "https://finance.yahoo.com/news/rssindex"),
    ("Benzinga", "https://www.benzinga.com/feed"),
    ("Benzinga Upgrades", "https://feeds2.benzinga.com/topic/top-upgrades"),
    ("InvestorPlace", "https://investorplace.com/feed/"),
    ("24/7 Wall St.", "https://247wallst.com/feed/"),
    ("Investopedia", "https://www.investopedia.com/feedbuilder/feed/getfeed?feedName=rss_headline"),
    ("Barron's", "https://www.barrons.com/xml/rss/3_7510"),
    ("WSJ Markets", "https://feeds.content.dowjones.io/public/rss/RSSMarketsMain"),
    ("Investing.com", "https://www.investing.com/rss/news.rss"),
    ("Google News: analyst upgrades and downgrades", GN + "stock+analyst+upgrade+OR+downgrade+when:3d"),
    ("Google News: price targets", GN + "stock+%22price+target%22+raised+OR+lowered+OR+cut+when:3d"),
    ("Google News: overweight and underweight", GN + "stock+overweight+OR+underweight+OR+outperform+OR+underperform+analyst+when:3d"),
    ("Google News: stocks to buy", GN + "%22stocks+to+buy%22+OR+%22stock+to+buy%22+when:3d"),
    ("Google News: stocks to sell", GN + "%22stocks+to+sell%22+OR+%22sell+rating%22+OR+%22stock+to+avoid%22+when:3d"),
    ("Google News: breakout stocks", GN + "stock+breakout+OR+%22breaks+out%22+when:3d"),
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


# ------------------------------------------------------------- company-name matching

CORP_TAIL = {"inc", "incorporated", "corp", "corporation", "company", "co", "ltd", "limited", "plc", "holdings", "holding", "group",
             "nv", "sa", "llc", "lp", "ag", "se", "de", "cv"}
NAME_CUT = re.compile(r"\s+(common stock|class [a-z]\b.*|ordinary shares.*|american depositary.*|common shares.*|shares of beneficial.*|depositary.*|new common.*)$", re.I)
COMMON = set("""first american national united general global international new north south east west great good best real blue green red black white gold golden
silver star sun bank capital energy power health medical financial technologies technology systems solutions industries resources partners digital target block
square home house pure core central pacific atlantic western eastern southern northern royal liberty freedom summit apex alpha omega delta prime premier select
universal advanced applied allied atlas eagle falcon phoenix pioneer frontier legacy heritage vista horizon century metro urban civic community citizens peoples
farmers merchants mutual security trust insurance media entertainment network networks communications software semiconductor pharma pharmaceuticals therapeutics
biosciences bio genetics oncology labs laboratories services enterprises brands foods restaurants stores retail apparel motors airlines air oil gas mining metals
steel water land realty properties reit mortgage lending credit finance holdings group company standard superior sterling vertical vector vision visionary vital
victory venture ventures union unity ultra true total titan tower summit spark spirit smart simply signal sierra shift select sector seven rise ridge ready rapid
quantum quest radiant range rain pivot planet plus point polar premier prospect providence quality reliance resolve return river rock root rose route sage safe
saga salt sand scope sea seed sense shore sky solar source spring stable stack stone storm strategic stream strong sure swift synergy tango team tempo terra
texas thunder tide timber time top touch trade trans transit trinity triple trust twin unique urban valley value vanguard vantage verde view village vine virtual
vivid voyager wave wealth west wind wing wise wolf wonder world yield zero zone""".split())
FIN_CUE = re.compile(r"\b(stocks?|shares?|upgrade[sd]?|downgrade[sd]?|ratings?|analysts?|price targets?|earnings|buy|sell|hold|overweight|underweight|outperform|"
                     r"underperform|dividends?|investors?|rall(?:y|ies)|surge[sd]?|plunge[sd]?|soar(?:s|ed)?|valuation|revenue|guidance|ipo|raises?|raised|lowers?|lowered|cuts?|boosts?|downgraded|upgraded)\b", re.I)
_TOK = re.compile(r"[A-Za-z0-9&'\u2019.\-]+")


def _tokens(text):
    out = []
    for t in _TOK.findall(text.replace("\u2019", "'")):
        t = re.sub(r"('s|s')$", "", t.strip(".,;:'\"()-"))
        t = t.replace(".", "")
        if t:
            out.append(t)
    return out


def clean_company(name):
    n = NAME_CUT.sub("", re.sub(r"\(the\)", "", str(name or ""), flags=re.I).strip())
    toks = _tokens(n)
    while len(toks) > 1 and (toks[-1].lower() in CORP_TAIL or toks[-1] == "&"):
        toks.pop()
    return toks


def build_name_index(universe):
    """Company names -> ticker, for headlines that name a company but give no ticker.

    full:   the whole cleaned company name ("Microsoft", "Procter & Gamble"). One-word names that are ordinary words are skipped.
    alias:  the first word of a longer name ("Ford" for Ford Motor) when it is a rare word nobody else shares. Used only when the next
            word in the headline is not capitalised, so "Blue Origin" is not mistaken for "Blue Bird".
    """
    full, first_count, firsts = {}, {}, {}
    for tk, v in universe.items():
        toks = clean_company(v[0] if isinstance(v, (tuple, list)) else v)
        if not toks or len(toks) > 4:
            continue
        raw = v[0] if isinstance(v, (tuple, list)) else v
        dot = re.search(r"\b([A-Za-z]{4,})\.com\b", str(raw))
        if dot and dot.group(1).lower() not in COMMON:
            full.setdefault(dot.group(1).lower(), tk)          # "Amazon.com, Inc." is written "Amazon" in headlines
        key = " ".join(toks).lower()
        if len(toks) == 1 and (len(key) < 4 or key in COMMON):
            continue
        if key in full:
            full[key] = min(full[key], tk, key=lambda x: (len(x), x))   # share classes (GOOG / GOOGL): keep the shorter symbol
        else:
            full[key] = tk
        if len(toks) > 1:
            f = toks[0].lower()
            first_count[f] = first_count.get(f, 0) + 1
            firsts[f] = tk
    alias = dict((f, firsts[f]) for f, k in first_count.items() if k == 1 and len(f) >= 4 and f not in COMMON and f not in full)
    return dict(full=full, alias=alias)


def find_by_name(text, index):
    """Tickers for company names in `text`. Needs a finance word nearby and a capitalised name; at most 3."""
    if not index or not FIN_CUE.search(text):
        return []
    toks = _tokens(text)
    found, i = [], 0
    while i < len(toks) and len(found) < 3:
        hit = None
        if toks[i][:1].isupper():
            for n in (4, 3, 2, 1):
                key = " ".join(toks[i:i + n]).lower()
                if len(toks[i:i + n]) == n and key in index["full"]:
                    hit = (index["full"][key], n)
                    break
            if hit is None:
                a = index["alias"].get(toks[i].lower())
                nxt = toks[i + 1] if i + 1 < len(toks) else ""
                if a and not nxt[:1].isupper():
                    hit = (a, 1)
        if hit:
            if hit[0] not in found:
                found.append(hit[0])
            i += hit[1]
        else:
            i += 1
    return found


def find_tickers(text, universe, names=None):
    """Tickers named in a piece of text. Everything must be a real listed symbol (in `universe`).

    Safe pattern first: exchange-prefixed (NASDAQ: AAPL). Then $AAPL, then (AAPL). Then, if a name index is given,
    company names such as "Microsoft stock".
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
    if names:
        for t in find_by_name(text, names):
            add(t)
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


def make_article(source, title, desc, url, when_iso, tickers, via=""):
    """One headline -> the article record the page shows (label, rating stance, banks named). Headline and short summary only."""
    text = clean_text(title) + ". " + clean_text(desc)
    label, tone, matched = classify(text)
    stance, st_words = stance_of(text)
    if stance and label in ("Mentioned", "Coverage"):
        label = {"buy": "Buy-leaning", "hold": "Hold-leaning", "sell": "Caution-leaning"}[stance]
        tone = {"buy": "up", "hold": "mixed", "sell": "down"}[stance]
    matched = sorted(set(matched + st_words))
    banks = []
    low = " " + text.lower()
    for key, name in BANK_NAMES:
        if (" " + key) in low and name not in banks:
            banks.append(name)
    iso, when = "", ""
    try:
        ts = pd.to_datetime(when_iso, utc=True)
        iso, when = ts.strftime("%Y-%m-%d"), ts.strftime("%b %d")
    except Exception:
        pass
    url = url if str(url).lower().startswith(("http://", "https://")) else ""
    if url.startswith("http://"):
        url = "https://" + url[7:]
    return dict(source=source, title=clean_text(title, 160), url=url, summary=clean_text(desc, 220), date=when, iso=iso, via=via,
                tickers=list(tickers)[:5], label=label, tone=tone, matched=matched, stance=stance, banks=banks[:3])


def parse_feed(xml_bytes, source, universe, limit=60, names=None, per_item_source=False):
    """One site's feed -> list of articles that name at least one listed stock.

    per_item_source: the feed is a news search (Google News) that carries each story's own publisher in a <source> tag.
    """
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
        src = source
        if per_item_source:
            pub = txt("source")
            if pub:
                src = clean_text(pub, 40)
                suffix = " - " + pub
                if title.endswith(suffix):
                    title = title[:-len(suffix)].rstrip()
            desc = ""          # Google's summary is only a repeat of the headline and a link list
        total += 1
        everything = " ".join([title, desc] + [(e.text or "") for e in it.iter() if e.text and e.tag.split("}")[-1] in ("category", "subject")])
        tickers = find_tickers(clean_text(title) + " " + clean_text(desc) + " " + everything, universe, names)
        if not tickers:
            continue
        out.append(make_article(src, title, desc, link, date, tickers))
    return out, total


def fetch(url, timeout=25):
    import requests
    r = requests.get(url, headers={"User-Agent": UA, "Accept": "application/rss+xml, application/xml, text/xml, */*"}, timeout=timeout)
    r.raise_for_status()
    return r.content


def collect(feeds, universe, fetcher=None):
    """Read every feed on its own. Returns (articles, status). One failure never stops the rest."""
    fetcher = fetcher or fetch
    names = build_name_index(universe)
    articles, status, seen = [], [], set()
    for name, url in feeds:
        per = "news.google.com" in url
        try:
            arts, total = parse_feed(fetcher(url), name, universe, limit=100 if per else 60, names=names, per_item_source=per)
            fresh = []
            for a in arts:
                key = re.sub(r"\W+", "", a["title"].lower())[:80]
                if key in seen:
                    continue
                seen.add(key)
                fresh.append(a)
            articles += fresh
            status.append(dict(name=name, url=url, ok=True, read=total, used=len(fresh), error="", kind="search" if per else "feed"))
        except Exception as ex:
            status.append(dict(name=name, url=url, ok=False, read=0, used=0, error="%s: %s" % (type(ex).__name__, str(ex)[:90]), kind="search" if per else "feed"))
    return articles, status


def by_stock(articles):
    """Group articles by ticker -> {ticker: [article, ...]} with the newest feed order kept."""
    out = {}
    for a in articles:
        for t in a["tickers"]:
            out.setdefault(t, []).append(a)
    return out
