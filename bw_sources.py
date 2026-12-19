"""Breakout Watch data sources. Real data only: when something cannot be loaded,
the caller is told so and nothing is invented.

  get_universe()      which stocks to scan (the S&P 500, found automatically)
  download_prices()   about 2 years of real daily prices for many stocks at once
  analyst_rows()      real analyst rating changes for one stock (Yahoo Finance)
  fool_articles()     recent headlines from The Motley Fool's public headline feed
"""
import io
import re
import time
import html as htmllib
import xml.etree.ElementTree as ET

import pandas as pd

UA = "BreakoutWatch/2.0 (personal stock learning project)"
WIKI_SP500 = "https://en.wikipedia.org/wiki/List_of_S%26P_500_companies"
FOOL_FEED = "http://feeds.fool.com/usmf/foolwatch"


# ------------------------------------------------------------------ universe


def parse_sp500_table(df):
    """Wikipedia's table -> {ticker: (company name, sector)}. Yahoo writes BRK.B as BRK-B."""
    out = {}
    for _, r in df.iterrows():
        sym = str(r.get("Symbol", "")).strip().upper().replace(".", "-")
        if re.fullmatch(r"[A-Z][A-Z0-9\-]{0,9}", sym):
            out[sym] = (str(r.get("Security", sym)), str(r.get("GICS Sector", "")))
    return out


def sp500():
    import requests
    r = requests.get(WIKI_SP500, headers={"User-Agent": UA}, timeout=30)
    r.raise_for_status()
    for t in pd.read_html(io.StringIO(r.text)):
        if "Symbol" in t.columns and "Security" in t.columns:
            found = parse_sp500_table(t)
            if len(found) >= 400:
                return found
    raise ValueError("The S&P 500 table was not found on the page")


def yahoo_screen():
    """Fallback: Yahoo's own lists of most active stocks and biggest gainers."""
    import yfinance as yf
    out = {}
    for name in ("most_actives", "day_gainers", "growth_technology_stocks"):
        try:
            res = yf.screen(name, count=100)
            for q in res.get("quotes", []):
                sym = str(q.get("symbol", "")).upper()
                if re.fullmatch(r"[A-Z][A-Z0-9\-]{0,9}", sym):
                    out[sym] = (str(q.get("shortName") or sym), "")
        except Exception:
            continue
    return out


def get_universe():
    """Returns (stocks, source_note). stocks is {ticker: (name, sector)}."""
    problems = []
    try:
        return sp500(), "S&P 500 list from Wikipedia"
    except Exception as ex:
        problems.append("S&P 500 list: %s" % ex)
    try:
        found = yahoo_screen()
        if len(found) >= 20:
            return found, "Yahoo Finance most-active and top-gaining lists (the S&P 500 list was unavailable)"
        problems.append("Yahoo lists returned only %d stocks" % len(found))
    except Exception as ex:
        problems.append("Yahoo lists: %s" % ex)
    raise ValueError("Could not find stocks to scan automatically (%s)." % "; ".join(problems))


# -------------------------------------------------------------------- prices


def download_prices(tickers, period="2y", chunk=100, retries=2, min_days=130, pause=5):
    """Real daily prices for many tickers. Returns ({ticker: (close, volume)}, [failed tickers])."""
    import yfinance as yf
    out, failed = {}, []
    for i in range(0, len(tickers), chunk):
        part = tickers[i:i + chunk]
        data = None
        for attempt in range(retries + 1):
            try:
                data = yf.download(part, period=period, interval="1d", auto_adjust=True,
                                   group_by="ticker", threads=True, progress=False)
                if data is not None and len(data) > 0:
                    break
            except Exception:
                data = None
            time.sleep(pause * (attempt + 1))
        if data is None or len(data) == 0:
            failed += part
            continue
        multi = isinstance(data.columns, pd.MultiIndex)
        for t in part:
            try:
                if multi:
                    if t not in data.columns.get_level_values(0):
                        failed.append(t)
                        continue
                    df = data[t]
                else:
                    df = data
                df = df.dropna(subset=["Close"])
                if len(df) < min_days:
                    failed.append(t)
                    continue
                idx = pd.DatetimeIndex(df.index).tz_localize(None)
                vol = df["Volume"].fillna(0).to_numpy(dtype=float) if "Volume" in df else [0.0] * len(df)
                out[t] = (pd.Series(df["Close"].to_numpy(dtype=float), index=idx), pd.Series(vol, index=idx))
            except Exception:
                failed.append(t)
    return out, failed


# ------------------------------------------------------------------- analysts

BUY_RE = re.compile(r"\b(strong buy|buy|outperform|overweight|accumulate|positive|top pick|add)\b", re.I)
SELL_RE = re.compile(r"\b(strong sell|sell|underperform|underweight|reduce|negative)\b", re.I)
HOLD_RE = re.compile(r"\b(hold|neutral|market perform|equal.weight|in.line|peer perform|sector perform)\b", re.I)
ACTIONS = {"up": "Upgrade", "down": "Downgrade", "init": "Initiated", "main": "Maintained", "reit": "Reiterated"}


def rating_bucket(grade):
    g = str(grade or "")
    if BUY_RE.search(g):
        return "Buy"
    if SELL_RE.search(g):
        return "Sell"
    if HOLD_RE.search(g):
        return "Hold"
    return None


def analyst_rows(tk, days=90, limit=10):
    """Rating changes from Yahoo through yfinance. Returns (rows, note)."""
    try:
        df = tk.upgrades_downgrades
    except Exception as e:
        return [], "Analyst rating changes could not be loaded (%s)." % type(e).__name__
    if df is None or len(df) == 0:
        return [], "Yahoo returned no analyst rating changes for this stock."
    df = df.reset_index()
    date_col = df.columns[0]
    df[date_col] = pd.to_datetime(df[date_col], errors="coerce", utc=True)
    df = df.dropna(subset=[date_col]).sort_values(date_col, ascending=False)
    cutoff = pd.Timestamp.now(tz="UTC") - pd.Timedelta(days=days)
    df = df[df[date_col] >= cutoff].head(limit)
    rows = []
    for _, r in df.iterrows():
        action = ACTIONS.get(str(r.get("Action", "")).lower(), str(r.get("Action", "")) or "Rating")
        rows.append(dict(date=r[date_col].strftime("%b %d"), firm=str(r.get("Firm", "Unknown firm")), action=action,
                         to=str(r.get("ToGrade", "") or ""), frm=str(r.get("FromGrade", "") or ""),
                         bucket=rating_bucket(r.get("ToGrade", ""))))
    return rows, ("" if rows else "No analyst rating changes in the last %d days." % days)


# ----------------------------------------------------------------- Motley Fool

TICKER_RE = re.compile(r"\b(?:NASDAQ|NYSE|NYSEMKT|NYSEARCA|NYSE American|BATS|CBOE)\s*:\s*([A-Z]{1,5}(?:[.\-][A-Z])?)\b")
POS_RE = re.compile(r"\b(buy|buying|bargain|undervalued|no.brainer|best stocks?|top stocks?|bullish|upgrade[sd]?|outperform\w*|millionaire.maker|soar\w*|strong buy)\b", re.I)
NEG_RE = re.compile(r"\b(sell|selling|avoid|overvalued|bubble|bearish|downgrade[sd]?|dump|warning|crash\w*|plunge\w*|red flag|worst stocks?)\b", re.I)


def clean_text(s, limit=None):
    s = htmllib.unescape(re.sub(r"<[^>]+>", " ", s or ""))
    s = re.sub(r"\s+", " ", s).strip()
    if limit and len(s) > limit:
        s = s[:limit].rsplit(" ", 1)[0].rstrip(",;: ") + "..."
    return s


def parse_fool_feed(xml_bytes, limit=50):
    """The Motley Fool's headline feed -> list of dicts. Never fetches article pages."""
    if len(xml_bytes) > 3_000_000 or b"<!DOCTYPE" in xml_bytes or b"<!ENTITY" in xml_bytes:
        raise ValueError("The feed looked unsafe or too large, so it was skipped")
    root = ET.fromstring(xml_bytes)
    items = root.findall(".//item")
    atom = False
    if not items:
        items = root.findall(".//{http://www.w3.org/2005/Atom}entry")
        atom = True
    out = []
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
        everything = " ".join([title, desc] + [(e.text or "") for e in it.iter() if e.text])
        tickers = []
        for m in TICKER_RE.finditer(everything):
            t = m.group(1).upper().replace(".", "-")
            if t not in tickers:
                tickers.append(t)
        if not title:
            continue
        text = title + " " + clean_text(desc)
        pos = [m.group(0).lower() for m in POS_RE.finditer(text)]
        neg = [m.group(0).lower() for m in NEG_RE.finditer(text)]
        stance = "Buy-leaning" if len(pos) > len(neg) else "Caution-leaning" if len(neg) > len(pos) else "Mixed or news"
        when = ""
        try:
            when = pd.to_datetime(date, utc=True).strftime("%b %d")
        except Exception:
            pass
        out.append(dict(title=clean_text(title), url=link if link.startswith("https://") or link.startswith("http://") else "",
                        summary=clean_text(desc, 220), date=when, tickers=tickers[:6], stance=stance,
                        matched=sorted(set(pos + neg))))
    return out


def fool_articles(limit=50):
    import requests
    r = requests.get(FOOL_FEED, headers={"User-Agent": UA}, timeout=30)
    r.raise_for_status()
    arts = parse_fool_feed(r.content, limit)
    for a in arts:     # links go to the public article page; make them safe to open
        if a["url"].startswith("http://"):
            a["url"] = "https://" + a["url"][len("http://"):]
    return arts
