"""Breakout Watch data sources. Real data only: when something cannot be loaded,
the caller is told so and nothing is invented.

  get_universe()      every common stock listed on a US exchange (Nasdaq Trader
                      symbol files), plus which of them are in the S&P 500
  download_prices()   about 2 years of real daily prices for many stocks at once
  analyst_rows()      real analyst rating changes for one stock (Yahoo Finance)
  price_targets()     Wall Street's average price target for one stock (Yahoo Finance)

Recommendation websites are read in bw_feeds.py.
"""
import io
import re
import time
import html as htmllib
import xml.etree.ElementTree as ET

import pandas as pd

UA = "Mozilla/5.0 (compatible; BreakoutWatch/3.0; personal stock learning project)"
WIKI_SP500 = "https://en.wikipedia.org/wiki/List_of_S%26P_500_companies"
NASDAQ_LISTED = "https://www.nasdaqtrader.com/dynamic/SymDir/nasdaqlisted.txt"
OTHER_LISTED = "https://www.nasdaqtrader.com/dynamic/SymDir/otherlisted.txt"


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


# Names that mean "not an ordinary stock" (warrants, rights, units, preferreds, notes,
# blank-check shells). Everything else that is not a test issue or ETF is kept.
SKIP_NAME_RE = re.compile(r"warrant|\brights?\b|\bunits?\b|preferred|preference|\bnotes?\b|debenture|\bbonds?\b|\bfund\b|"
                          r"acquisition (corp|co\b|inc)|blank check|\betn\b|exchange traded|depositary shares.*(interest|representing)", re.I)
EXCHANGES = {"A": "NYSE American", "N": "NYSE", "P": "NYSE Arca", "Z": "Cboe BZX", "V": "IEX", "Q": "Nasdaq"}
SYM_RE = re.compile(r"[A-Z]{1,5}(?:[.\-][A-Z]{1,2})?")


def clean_name(name):
    n = re.sub(r"\s+-\s+(Common Stock|Class [A-Z] Common Stock|Ordinary Shares|Class [A-Z] Ordinary Shares|"
               r"American Depositary Shares?|Common Shares?|Class [A-Z] Common Shares?).*$", "", name.strip(), flags=re.I)
    return n.strip() or name.strip()


ETF_SET = set()   # tickers the symbol files mark as ETFs (filled by parse_symbol_file)
LEVERAGED_RE = re.compile(r"\b(2X|3X|-1X|-2X|-3X|ULTRA\w*|BULL|BEAR|SHORT(?![- ]?TERM)|INVERSE|LEVERAGED|DAILY|OPTION INCOME|COVERED CALL|BUFFER\w*|VOLATILITY|VIX)\b", re.I)


def parse_symbol_file(text, other=False):
    """One Nasdaq Trader symbol file -> {Yahoo ticker: (company name, exchange)}.

    Files are pipe-delimited with a header line and a final 'File Creation Time' line.
    Test issues, troubled issuers and non-common-stock names are dropped. ETFs are kept and recorded in ETF_SET (version 3.5).
    """
    lines = [l for l in text.splitlines() if l.strip()]
    if not lines:
        return {}
    head = [h.strip() for h in lines[0].split("|")]
    col = dict((h, i) for i, h in enumerate(head))
    sym_col = col.get("ACT Symbol" if other else "Symbol")
    name_col = col.get("Security Name")
    if sym_col is None or name_col is None:
        raise ValueError("The symbol file did not have the expected columns")
    out = {}
    for l in lines[1:]:
        if l.startswith("File Creation Time"):
            continue
        f = l.split("|")
        if len(f) < len(head):
            continue

        def get(name):
            i = col.get(name)
            return f[i].strip() if i is not None and i < len(f) else ""
        if get("Test Issue") == "Y":
            continue
        is_etf = get("ETF") == "Y"
        if not other and get("Financial Status") not in ("N", ""):
            continue
        sym = f[sym_col].strip().upper()
        name = f[name_col].strip()
        if "$" in sym or "=" in sym or not SYM_RE.fullmatch(sym):
            continue
        if is_etf:
            if "ETN" in name.split() or "Exchange Traded Note" in name:
                continue
            ETF_SET.add(sym.replace(".", "-"))
        elif SKIP_NAME_RE.search(name):
            continue
        exch = EXCHANGES.get(get("Exchange"), "Other") if other else "Nasdaq"
        out[sym.replace(".", "-")] = (clean_name(name), exch)
    return out


def nasdaq_trader():
    import requests
    stocks = {}
    for url, other in ((NASDAQ_LISTED, False), (OTHER_LISTED, True)):
        r = requests.get(url, headers={"User-Agent": UA}, timeout=60)
        r.raise_for_status()
        stocks.update(parse_symbol_file(r.text, other))
    if len(stocks) < 2000:
        raise ValueError("The listing files held only %d stocks" % len(stocks))
    return stocks


def get_universe():
    """Returns (stocks, sp_sectors, source_note).

    stocks is {ticker: (name, exchange)} for all US exchange-listed common stocks.
    sp_sectors is {ticker: sector} for the S&P 500 ({} if that list could not be loaded).
    """
    notes, stocks, sp = [], None, {}
    try:
        stocks = nasdaq_trader()
        notes.append("Every common stock listed on Nasdaq, NYSE and NYSE American (Nasdaq Trader symbol files)")
    except Exception as ex:
        notes.append("Nasdaq Trader lists unavailable (%s)" % str(ex)[:80])
    try:
        sp = dict((k, v[1]) for k, v in sp500().items())
        if stocks is None:
            stocks = dict((k, (v[0], "S&P 500")) for k, v in sp500().items())
            notes.append("fell back to the S&P 500 list from Wikipedia")
    except Exception as ex:
        notes.append("S&P 500 list unavailable (%s)" % str(ex)[:80])
    if not stocks:
        try:
            found = yahoo_screen()
            if len(found) >= 20:
                stocks = dict((k, (v[0], "")) for k, v in found.items())
                notes.append("fell back to Yahoo Finance's most-active and top-gaining lists")
        except Exception as ex:
            notes.append("Yahoo lists unavailable (%s)" % str(ex)[:80])
    if not stocks:
        raise ValueError("Could not find stocks to scan automatically (%s)." % "; ".join(notes))
    return stocks, sp, "; ".join(notes)


# -------------------------------------------------------------------- prices


def download_prices(tickers, period="2y", chunk=100, retries=2, min_days=130, pause=5, verbose=False):
    """Real daily prices for many tickers. Returns ({ticker: (close, volume)}, [failed tickers])."""
    import yfinance as yf
    out, failed = {}, []
    for i in range(0, len(tickers), chunk):
        part = tickers[i:i + chunk]
        if verbose:
            print("  downloading prices %d-%d of %d (%d loaded so far)" % (i + 1, min(i + chunk, len(tickers)), len(tickers), len(out)), flush=True)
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
                cl = pd.Series(df["Close"].to_numpy(dtype=float), index=idx)
                try:   # last 12 days of open, high, low (for candlestick shapes); adjusted like the close
                    if all(k in df for k in ("Open", "High", "Low")):
                        cl.attrs["ohl"] = dict(o=df["Open"].to_numpy(dtype=float)[-12:], h=df["High"].to_numpy(dtype=float)[-12:], l=df["Low"].to_numpy(dtype=float)[-12:])
                        cl.attrs["ohl_full"] = dict(o=df["Open"].to_numpy(dtype="float32"), h=df["High"].to_numpy(dtype="float32"), l=df["Low"].to_numpy(dtype="float32"))
                except Exception:
                    pass
                out[t] = (cl, pd.Series(vol, index=idx))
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


# Investment banks and large broker-dealers, matched on the firm name Yahoo reports.
BANK_NAMES = [
    ("goldman", "Goldman Sachs"), ("morgan stanley", "Morgan Stanley"), ("jpmorgan", "JPMorgan"), ("jp morgan", "JPMorgan"),
    ("bank of america", "Bank of America"), ("b of a", "Bank of America"), ("bofa", "Bank of America"), ("merrill", "Bank of America"),
    ("citi", "Citi"), ("wells fargo", "Wells Fargo"), ("barclays", "Barclays"), ("ubs", "UBS"), ("deutsche", "Deutsche Bank"),
    ("jefferies", "Jefferies"), ("credit suisse", "Credit Suisse"), ("rbc", "RBC Capital"), ("bmo", "BMO Capital"), ("td cowen", "TD Cowen"),
    ("td securities", "TD Securities"), ("cowen", "TD Cowen"), ("mizuho", "Mizuho"), ("nomura", "Nomura"), ("hsbc", "HSBC"), ("bnp", "BNP Paribas"),
    ("macquarie", "Macquarie"), ("evercore", "Evercore ISI"), ("piper sandler", "Piper Sandler"), ("raymond james", "Raymond James"),
    ("stifel", "Stifel"), ("keybanc", "KeyBanc"), ("truist", "Truist"), ("oppenheimer", "Oppenheimer"), ("wedbush", "Wedbush"),
    ("baird", "Baird"), ("needham", "Needham"), ("cantor", "Cantor Fitzgerald"), ("canaccord", "Canaccord"), ("bernstein", "Bernstein"),
    ("wolfe", "Wolfe Research"), ("guggenheim", "Guggenheim"), ("btig", "BTIG"), ("william blair", "William Blair"), ("lazard", "Lazard"),
    ("scotia", "Scotiabank"), ("cibc", "CIBC"), ("santander", "Santander"), ("mufg", "MUFG"), ("rothschild", "Rothschild"), ("loop capital", "Loop Capital"),
]


def bank_name(text):
    """The investment bank or broker named in `text`, or None."""
    t = " " + str(text or "").lower() + " "
    for key, name in BANK_NAMES:
        if (" " + key) in t:
            return name
    return None


SECTOR_NAMES = {"technology": "Information Technology", "healthcare": "Health Care", "financial services": "Financials",
                "consumer cyclical": "Consumer Discretionary", "consumer defensive": "Consumer Staples", "basic materials": "Materials"}


def norm_sector(s):
    """Yahoo's sector names -> the S&P 500 (GICS) names used on the page, so both lists group together."""
    s = str(s or "").strip()
    return SECTOR_NAMES.get(s.lower(), s)


def company_facts(tk):
    """(market value in dollars or None, sector or '') for one stock from Yahoo.

    Tries the quick fast_info first for the market value, then the fuller info page, which also has the sector.
    """
    cap, sector = None, ""
    try:
        info = tk.info or {}
    except Exception:
        info = {}
    try:
        v = info.get("marketCap")
        if v and float(v) > 0:
            cap = float(v)
    except Exception:
        pass
    sector = norm_sector(info.get("sector"))
    if cap is None:
        cap = market_cap(tk)
    return cap, sector


def market_cap(tk):
    """Market value of the company in dollars from Yahoo, or None."""
    try:
        fi = tk.fast_info
        for key in ("marketCap", "market_cap"):
            try:
                v = fi[key]
                if v and float(v) > 0:
                    return float(v)
            except Exception:
                pass
    except Exception:
        pass
    try:
        v = (tk.info or {}).get("marketCap")
        return float(v) if v and float(v) > 0 else None
    except Exception:
        return None


def stock_news(tk, limit=8):
    """Recent headlines about one stock from Yahoo Finance, with the publisher named on each.

    Yahoo gathers headlines from many publishers (Reuters, Barron's, Zacks, Benzinga, The Motley Fool, Investor's Business Daily and others).
    Returns [dict(source, title, url, summary, iso)]. Handles both layouts yfinance has used. Never raises.
    """
    try:
        items = tk.news or []
    except Exception:
        return []
    out = []
    for it in items[:limit * 2]:
        try:
            c = it.get("content") if isinstance(it.get("content"), dict) else it
            title = str(c.get("title") or "").strip()
            prov = c.get("provider") if isinstance(c.get("provider"), dict) else {}
            src = str(prov.get("displayName") or c.get("publisher") or "").strip()
            url = ""
            for key in ("canonicalUrl", "clickThroughUrl"):
                u = c.get(key)
                if isinstance(u, dict) and u.get("url"):
                    url = str(u["url"])
                    break
            url = url or str(c.get("link") or "")
            when = c.get("pubDate") or c.get("displayTime") or c.get("providerPublishTime")
            ts = pd.to_datetime(when, unit="s", utc=True, errors="coerce") if isinstance(when, (int, float)) else pd.to_datetime(when, utc=True, errors="coerce")
            if not title or not src:
                continue
            out.append(dict(source=src, title=title, url=url, summary=str(c.get("summary") or c.get("description") or "").strip(),
                            iso=ts.strftime("%Y-%m-%d") if ts is not pd.NaT and ts == ts else ""))
        except Exception:
            continue
        if len(out) >= limit:
            break
    return out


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
        rows.append(dict(date=r[date_col].strftime("%b %d"), iso=r[date_col].strftime("%Y-%m-%d"), firm=str(r.get("Firm", "Unknown firm")), action=action,
                         bank=bank_name(r.get("Firm", "")),
                         to=str(r.get("ToGrade", "") or ""), frm=str(r.get("FromGrade", "") or ""),
                         bucket=rating_bucket(r.get("ToGrade", ""))))
    return rows, ("" if rows else "No analyst rating changes in the last %d days." % days)




def price_targets(tk):
    """Wall Street analysts' price targets from Yahoo. Returns dict or None."""
    try:
        t = tk.analyst_price_targets
    except Exception:
        return None
    if not t or not isinstance(t, dict):
        return None
    out = {}
    for k in ("current", "low", "mean", "median", "high"):
        v = t.get(k)
        try:
            v = float(v)
            if v == v and v > 0:
                out[k] = v
        except (TypeError, ValueError):
            pass
    return out if "mean" in out or "median" in out else None


# ------------------------------------------------------------- sizes, sectors and index lists (version 3.4)

NASDAQ_SCREENER = "https://api.nasdaq.com/api/screener/stocks?tableonly=true&limit=25000&offset=0&download=true"
NASDAQ_SECTORS = {"technology": "Information Technology", "health care": "Health Care", "finance": "Financials", "consumer discretionary": "Consumer Discretionary",
                  "consumer staples": "Consumer Staples", "industrials": "Industrials", "energy": "Energy", "utilities": "Utilities",
                  "real estate": "Real Estate", "basic materials": "Materials", "telecommunications": "Communication Services",
                  "miscellaneous": ""}


def _money(x):
    try:
        s = str(x).replace("$", "").replace(",", "").strip()
        v = float(s)
        return v if v > 0 else None
    except (TypeError, ValueError):
        return None


def parse_nasdaq_facts(payload):
    """Nasdaq's screener download -> {Yahoo-style ticker: (market value in dollars or None, sector name)}."""
    rows = ((payload or {}).get("data") or {}).get("rows") or (payload or {}).get("data", {}).get("table", {}).get("rows") or []
    out = {}
    for r in rows:
        sym = str(r.get("symbol", "")).strip().upper().replace("/", "-").replace("^", "-")
        if not sym:
            continue
        sec = NASDAQ_SECTORS.get(str(r.get("sector", "")).strip().lower(), str(r.get("sector", "")).strip())
        out[sym] = (_money(r.get("marketCap")), sec)
    return out


def nasdaq_facts():
    """Market value and sector for nearly every listed stock from Nasdaq's free screener download.

    Tries one request for everything, then one request per exchange. Raises with the reason if all fail.
    """
    import requests
    hdr = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36",
           "Accept": "application/json, text/plain, */*", "Accept-Language": "en-US,en;q=0.9",
           "Origin": "https://www.nasdaq.com", "Referer": "https://www.nasdaq.com/"}
    urls = [NASDAQ_SCREENER] + [NASDAQ_SCREENER + "&exchange=" + x for x in ("nasdaq", "nyse", "amex")]
    out, why = {}, []
    for u in urls[:1]:
        for attempt in range(1):
            try:
                r = requests.get(u, headers=hdr, timeout=20)
                r.raise_for_status()
                out = parse_nasdaq_facts(r.json())
                if len(out) > 1000:
                    return out
                why.append("only %d rows" % len(out))
            except Exception as ex:
                why.append("%s %s" % (type(ex).__name__, str(ex)[:60]))
            time.sleep(2)
    for u in urls[1:]:
        try:
            r = requests.get(u, headers=hdr, timeout=20)
            r.raise_for_status()
            out.update(parse_nasdaq_facts(r.json()))
        except Exception as ex:
            why.append("%s %s" % (type(ex).__name__, str(ex)[:60]))
    if len(out) > 1000:
        return out
    raise RuntimeError("; ".join(why[-3:]) or "no data")


def yahoo_screener_facts(max_pages=45):
    """Fallback: market value (and sector when given) for US-listed stocks from Yahoo's screener, largest first, 250 per page."""
    import yfinance as yf
    q = yf.EquityQuery("and", [yf.EquityQuery("eq", ["region", "us"]), yf.EquityQuery("gt", ["intradaymarketcap", 0])])
    out = {}
    for page in range(max_pages):
        r = None
        for attempt in range(4):
            try:
                r = yf.screen(q, offset=page * 250, size=250, sortField="intradaymarketcap", sortAsc=False)
                break
            except Exception:
                if attempt == 3 and page == 0:
                    raise
                time.sleep(3 * (attempt + 1))
        quotes = (r or {}).get("quotes") or []
        if not quotes:
            break
        for x in quotes:
            sym = str(x.get("symbol", "")).upper().replace(".", "-")
            cap = _money(x.get("marketCap"))
            if sym and cap:
                out[sym] = (cap, norm_sector(x.get("sector")) if x.get("sector") else "")
        time.sleep(0.5)
    if len(out) < 500:
        raise RuntimeError("only %d rows" % len(out))
    return out


def size_facts():
    """Company sizes: Nasdaq first, Yahoo's screener second. Returns (facts, notes). Notes say what failed and why."""
    notes = []
    try:
        f = nasdaq_facts()
        return f, notes
    except Exception as ex:
        notes.append("Nasdaq size list unavailable (%s)" % str(ex)[:140])
    try:
        f = yahoo_screener_facts()
        notes.append("Company sizes came from Yahoo's screener instead (%d stocks)" % len(f))
        return f, notes
    except Exception as ex:
        notes.append("Yahoo screener sizes unavailable (%s %s)" % (type(ex).__name__, str(ex)[:100]))
    return {}, notes


WIKI_DOW = "https://en.wikipedia.org/wiki/Dow_Jones_Industrial_Average"
WIKI_NDX = "https://en.wikipedia.org/wiki/Nasdaq-100"


NDX100 = ("AAPL MSFT NVDA AMZN META GOOGL GOOG AVGO TSLA COST NFLX TMUS ASML CSCO PEP LIN ADBE AMD AZN QCOM TXN ISRG INTU AMGN BKNG HON AMAT PDD CMCSA GILD ADP VRTX PANW ADI SBUX MU MELI LRCX KLAC INTC CRWD SNPS CDNS MDLZ REGN PYPL CEG CTAS ORLY MAR MRVL FTNT ABNB DASH WDAY CSX ADSK ROP NXPI AEP CHTR PCAR MNST FAST PAYX KDP TTD EXC ROST ODFL XEL IDXX CCEP FANG VRSK EA LULU CTSH KHC DDOG BKR TEAM GEHC ON CSGP TTWO DXCM CDW BIIB GFS MDB ZS ARM APP PLTR AXON SHOP MSTR TRI WBD CPRT").split()
DOW30 = "AAPL AMGN AMZN AXP BA CAT CRM CSCO CVX DIS GS HD HON IBM JNJ JPM KO MCD MMM MRK MSFT NKE NVDA PG SHW TRV UNH V VZ WMT".split()


def _symbols_from_html(text, cols=("symbol", "ticker")):
    """(best set of tickers, number of tables seen) from the tables in one HTML page."""
    best, n = set(), 0
    for t in pd.read_html(io.StringIO(text)):
        n += 1
        names = [" ".join(map(str, c)) if isinstance(c, tuple) else str(c) for c in t.columns]
        for idx, nm in enumerate(names):
            if any(k in nm.lower() for k in cols) or True:
                syms = set()
                for x in t.iloc[:, idx].dropna():
                    s = re.sub(r"\[[^\]]*\]", "", str(x)).strip().upper().split(":")[-1].strip().replace(".", "-")
                    if re.fullmatch(r"[A-Z]{1,5}(-[A-Z])?", s):
                        syms.add(s)
                if len(syms) > len(best):
                    best = syms
    return best, n


def _wiki_symbols(url, cols=("symbol", "ticker"), want=(1, 10 ** 6)):
    """Ticker symbols from the best-matching table on a Wikipedia page. Tries the normal page, then Wikipedia's REST copy.

    Returns (symbols, diagnostic text).
    """
    import requests
    diag = []
    title = url.rsplit("/", 1)[-1]
    for u in (url, "https://en.wikipedia.org/api/rest_v1/page/html/" + title):
        try:
            r = requests.get(u, headers={"User-Agent": UA, "Accept": "text/html"}, timeout=30)
            r.raise_for_status()
            best, n = _symbols_from_html(r.text, cols)
            diag.append("%s: %d bytes, %d tables, %d symbols" % ("page" if u == url else "REST", len(r.text), n, len(best)))
            if want[0] <= len(best) <= want[1]:
                return best, "; ".join(diag)
        except Exception as ex:
            diag.append("%s: %s" % ("page" if u == url else "REST", type(ex).__name__))
    return set(), "; ".join(diag)


def index_members(sp):
    """{ticker: ['SPX','DJI','NDX']} from the S&P 500 list already loaded plus Wikipedia's Dow 30 and Nasdaq-100 tables.

    Russell 1000 / 2000 membership has no free, reliable list, so it is not tagged.
    Returns (members, notes).
    """
    members, notes = {}, []
    for t in sp:
        members.setdefault(t, []).append("SPX")
    for code, url, lo, hi in (("DJI", WIKI_DOW, 25, 35), ("NDX", WIKI_NDX, 90, 110)):
        try:
            syms, diag = _wiki_symbols(url, want=(lo, hi))
            if lo <= len(syms) <= hi:
                for t in syms:
                    members.setdefault(t, []).append(code)
            elif code == "DJI":
                for t in DOW30:
                    members.setdefault(t, []).append(code)
                notes.append("DJI: Wikipedia unreadable (%s), used the built-in Dow 30 list" % diag)
            else:
                for t in NDX100:
                    members.setdefault(t, []).append(code)
                notes.append("NDX: Wikipedia unreadable, used the built-in Nasdaq-100 list (may be off by a few recent changes)")
        except Exception as ex:
            notes.append("%s list unavailable (%s)" % (code, type(ex).__name__))
    return members, notes


INDEXES = [("_SPX", "^GSPC", "S&P 500"), ("_DJI", "^DJI", "Dow Jones Industrial Average"), ("_RUT", "^RUT", "Russell 2000"),
           ("_IXIC", "^IXIC", "Nasdaq Composite"), ("_NDX", "^NDX", "Nasdaq-100")]


def index_prices():
    """Daily history for the main indexes from Yahoo. Returns {site id: (close, volume)} (empty when Yahoo refuses)."""
    got, _ = download_prices([y for _, y, _ in INDEXES], chunk=10, min_days=130, pause=3)
    return dict((i, got[y]) for i, y, _ in INDEXES if y in got)
