#!/usr/bin/env python3
"""Breakout Watch (version 3.3): a free, real-data stock study site that updates itself.

Each run it
  1. finds every common stock listed on a US exchange (Nasdaq Trader symbol files),
  2. reads the public headline feeds of several finance sites (feeds.txt) and notes
     which stocks they name and whether the headline says upgrade, downgrade, buy...
  3. downloads about 2 years of real daily prices for all of those stocks,
  4. scores each stock with a 0 to 100 breakout readiness calculator, a "buy low, before the
     breakout" score, a "sell high, after the breakout" score, a chart-pattern finder, a
     chart-based "how high" target and a five-check up/down outlook,
  5. replays the scores on past days to show what really happened afterwards,
  6. writes the website (index.html, style.css, app.js, stocks.js, charts.js) to docs/.

It never invents numbers. If something cannot be loaded, the page says so.
--demo makes practice data to preview the design, and labels the page as such.

This is for learning. It is not financial advice.
"""
import argparse
import datetime as dt
import json
import math
import os
import re
import sys
import time
import webbrowser

import numpy as np
import pandas as pd

import bw_core as bc
import bw_patterns as bp
import bw_trade as bt
import bw_ai as bai
import bw_feeds as bf
import bw_sources as bs
import bw_site

COLS = ["sym", "name", "ex", "sp", "sec", "price", "d1", "d5", "d20", "score", "out", "st", "gap", "hi", "lo", "tgt", "tpct",
        "swing", "rsi", "vr5", "rank", "trend", "hist", "p", "o", "dv", "h52", "l52", "liq", "hz", "d252", "d480",
        "bs", "ss", "stg", "pos", "rr", "e20", "r60", "tr", "pat", "cd", "sw", "dy", "ix", "etf", "mo", "ai"]
MAX_CHARTS = 500
MAX_LOOKUPS = 480
LOOKUP_MINUTES = 30        # stop the Yahoo lookups after this long so a run never drags on
LOOKUP_THREADS = 3
PATTERN_SAMPLE = 350       # stocks used for the "do chart patterns work" history check


def now_label():
    try:
        from zoneinfo import ZoneInfo
        n = dt.datetime.now(ZoneInfo("America/New_York"))
        return n.strftime("%b %d, %Y at %I:%M %p ET").replace(" 0", " ")
    except Exception:
        return dt.datetime.now().strftime("%b %d, %Y at %H:%M")


def read_extras(path):
    out = []
    if path and os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            for line in f:
                s = line.split("#", 1)[0].strip().upper()
                if s and re.fullmatch(r"[A-Z][A-Z0-9.\-]{0,9}", s):
                    s = s.replace(".", "-")
                    if s not in out:
                        out.append(s)
    return out


def num(x, d=4):
    """A float rounded for the page, or None when it is missing or not a number."""
    try:
        x = float(x)
    except (TypeError, ValueError):
        return None
    return None if math.isnan(x) or math.isinf(x) else round(x, d)


# ----------------------------------------------------------------- demo data


DEMO_SECTORS = ["Information Technology", "Health Care", "Financials", "Consumer Discretionary", "Industrials", "Energy", "Utilities", "Materials", "Real Estate", "Consumer Staples", "Communication Services"]
DEMO_SHAPES = {   # last ~70 days drawn through control points (practice data only), first level = 1.0
    5: [(0, 1.0), (0.08, 0.82), (0.45, 0.96), (0.8, 0.82), (1.0, 0.90)],
    6: [(0, 1.0), (0.1, 1.12), (0.25, 1.0), (0.4, 1.12), (0.55, 1.04), (0.7, 1.12), (0.82, 1.07), (0.92, 1.11), (1, 1.09)],
    7: [(0, 1.0), (0.6, 1.0), (0.82, 1.28), (1.0, 1.22)],
    8: [(0, 1.0), (0.5, 1.25), (0.8, 1.45), (0.9, 1.85), (0.95, 1.76), (0.98, 1.845), (1.0, 1.80)],
    9: [(0, 1.0), (0.12, 1.15), (0.25, 1.05), (0.45, 1.25), (0.62, 1.05), (0.78, 1.14), (0.95, 1.04), (1.0, 1.0)],
}


def demo_world(n=320):
    """Practice data for previewing the design only. Never used by the daily job."""
    stocks, prices = {}, {}
    idx = pd.bdate_range(end=pd.Timestamp.now().normalize(), periods=500)
    exch = ["Nasdaq", "NYSE", "Nasdaq", "NYSE American"]
    for k in range(n):
        sym = "PR%s" % (chr(65 + k // 26) + chr(65 + k % 26))
        rng = np.random.default_rng(1000 + k)
        p, close, vol = 8.0 + (k % 9) * 14, [], []
        base_v = 6e5 * (1 + k % 5)
        for _ in range(430):
            p *= 1 + rng.normal(0.0003, 0.013)
            close.append(p)
            vol.append(base_v * (1 + rng.normal() * 0.2))
        kind = k % 10
        if kind in DEMO_SHAPES:
            pts = DEMO_SHAPES[kind]
            xs, ys = [q[0] for q in pts], [q[1] for q in pts]
            for t in np.linspace(0, 1, 70):
                close.append(p * float(np.interp(t, xs, ys)) * (1 + rng.normal(0, 0.004)))
                vol.append(base_v * (1 + rng.normal() * 0.15))
        else:
            tail = [[(60, 0.0014, 0.01)], [(40, 0.0006, 0.011), (17, 0.0, 0.0045), (3, 0.019, 0.003)],
                    [(60, -0.0013, 0.012)], [(60, 0.0, 0.013)], [(40, 0.001, 0.011), (20, 0.0, 0.004)]][kind]
            for d, drift, v in tail:
                for _ in range(d):
                    p *= 1 + drift + rng.normal() * v
                    close.append(p)
                    vol.append(base_v * (2.3 if (kind == 1 and d == 3) else 1.0) * (1 + rng.normal() * 0.15))
        if k % 13 == 0:   # a few jumpy, heavy-volume practice stocks so the day-trade list has something to show
            for j in range(len(close) - 15, len(close)):
                shock = 1 + rng.normal(0, 0.032)
                close[j:] = [x * shock for x in close[j:]]
            vol[-1] *= 2.6
            vol[-2] *= 1.8
        m = min(len(close), len(idx))
        cs = pd.Series(np.round(close[-m:], 2), index=idx[-m:])
        co = np.asarray(cs.to_numpy(), float)
        o_ = np.r_[co[0], co[:-1]] * (1 + rng.normal(0, 0.004, len(co)))
        cs.attrs["ohl"] = dict(o=o_[-12:], h=(np.maximum(o_, co) * (1 + np.abs(rng.normal(0, 0.006, len(co)))))[-12:], l=(np.minimum(o_, co) * (1 - np.abs(rng.normal(0, 0.006, len(co)))))[-12:])
        cs.attrs["ohl_full"] = dict(o=o_, h=np.maximum(o_, co) * 1.004, l=np.minimum(o_, co) * 0.996)
        prices[sym] = (cs, pd.Series(vol[-m:], index=idx[-m:]))
        stocks[sym] = ("Practice Company %s" % sym[2:], exch[k % 4])
    syms = list(stocks)
    sites = ["Practice Site A", "Practice Site B", "Practice Wire", "Practice Daily", "Practice Journal", "Practice Letters"]
    arts = [dict(source="Practice Site A", title="Why %s (NASDAQ: %s) Could Be a Buy" % (stocks[syms[1]][0], syms[1]), url="", summary="Practice summary text for the design preview only.",
                 date="Dec 15", iso="2026-12-15", via="", tickers=[syms[1], syms[6]], label="Buy-leaning", tone="up", matched=["buy"], stance="buy", banks=[]),
            dict(source="Practice Site B", title="Analyst upgrades %s to Buy" % stocks[syms[11]][0], url="", summary="Practice upgrade headline.",
                 date="Dec 15", iso="2026-12-15", via="", tickers=[syms[11]], label="Upgrade", tone="up", matched=["upgrades", "overweight"], stance="buy", banks=["Practice Bank"]),
            dict(source="Practice Site A", title="Is %s (NYSE: %s) Overvalued?" % (stocks[syms[2]][0], syms[2]), url="", summary="Another practice summary.",
                 date="Dec 14", iso="2026-12-14", via="", tickers=[syms[2]], label="Caution-leaning", tone="down", matched=["overvalued"], stance="sell", banks=[])]
    for i, sy in enumerate(syms[5:60:5]):
        st = ["buy", "hold", "sell", "buy"][i % 4]
        arts.append(dict(source=sites[i % 6], title="Practice headline about %s" % stocks[sy][0], url="", summary="", date="Dec 1%d" % (i % 9), iso="2026-12-1%d" % (i % 9), via="Yahoo Finance" if i % 2 else "",
                         tickers=[sy], label={"buy": "Buy-leaning", "hold": "Hold-leaning", "sell": "Caution-leaning"}[st], tone={"buy": "up", "hold": "mixed", "sell": "down"}[st],
                         matched=[st], stance=st, banks=[]))
    feeds = [dict(name="Practice Site A", url="", ok=True, read=30, used=2, error="", kind="feed"),
             dict(name="Practice Site B", url="", ok=True, read=12, used=1, error="", kind="feed"),
             dict(name="Practice search feed", url="", ok=True, read=100, used=11, error="", kind="search"),
             dict(name="Practice Site C", url="", ok=False, read=0, used=0, error="HTTPError: practice failure shown on purpose", kind="feed")]
    sp = dict((s_, DEMO_SECTORS[i % 11]) for i, s_ in enumerate(syms[::7]))
    return stocks, sp, prices, arts, feeds


# --------------------------------------------------------------------- build


def _hl(close):
    """Last 120 daily highs, lows and opens when they line up with the closes, else (None, None)."""
    f = getattr(close, "attrs", {}).get("ohl_full")
    if f is not None and len(f["h"]) == len(close):
        return f["h"][-120:], f["l"][-120:], f["o"][-120:]
    return None, None, None


def build_row(sym, close, vol, stocks, sp):
    fr = bc.readiness_frame(close, vol)
    if fr["score"].iloc[-1] != fr["score"].iloc[-1]:
        return None, None, None
    rn = bc.readiness_now(fr)
    lv = bc.levels(close, vol)
    c = close
    name, ex = stocks.get(sym, (sym, "Other"))
    sig = bc.signal_frame(fr)
    sf = bc.setup_frame(fr)
    pats = bp.find_patterns(c.to_numpy())
    pat = pats[0] if pats else None
    sn = bc.setup_now(fr, sf, pat)
    cds = []
    ohl = getattr(close, "attrs", {}).get("ohl")
    if ohl:
        try:
            cds = bt.candles(ohl["o"], ohl["h"], ohl["l"], c.to_numpy()[-len(ohl["o"]):])
        except Exception:
            cds = []
    ti = bt.trade_ideas(c, vol, fr, pat, cds, bc.is_liquid(lv["last"], lv["dv"]), lv["dv"] or 0)
    sw, dy = ti["swing"], ti["day"]
    row = [sym, name, ex, 1 if sym in sp else 0, sp.get(sym, ""), num(lv["last"]), num(c.iloc[-1] / c.iloc[-2] - 1), num(c.iloc[-1] / c.iloc[-6] - 1),
           num(c.iloc[-1] / c.iloc[-21] - 1), num(rn["score"], 1), rn["outlook_score"], "a" if rn["state"] == "above" else "i", num(rn["gap"]),
           num(lv["hi"]), num(lv["lo"]), num(lv["target"]), num(lv["target_pct"]), num(lv["swing"]), num(rn["rsi"], 1), num(rn["vr5"], 2),
           num(rn["rank"], 3), int(rn["trend"]), num(rn["hist"], 4), [num(p["pts"], 1) for p in rn["parts"]], rn["o"], num(lv["dv"], 0),
           num(lv["from_high52"]), num(lv["from_low52"]), 1 if bc.is_liquid(lv["last"], lv["dv"]) else 0,
           bc.signals_now(sig),
           num(c.iloc[-1] / c.iloc[-253] - 1) if len(c) > 253 else None,
           num(c.iloc[-1] / c.iloc[-481] - 1) if len(c) > 481 else None,
           num(sn["bs"], 1), num(sn["ss"], 1), sn["stg"], num(sn["pos"], 3), num(sn["rr"], 2), num(sn["e20"], 3), num(sn["r60"], 3), sn["tired"],
           bp.compact(pat, 2 if float(c.iloc[-1]) >= 10 else 4), cds,
           None if not sw else [num(sw["score"], 1), num(sw["stop"], 2), num(sw["tgt"], 2), num(sw["rr"], 1), sw["why"]],
           None if not dy else [num(dy["score"], 1), dy["lean"], num(dy["mv"], 4), num(dy["rv"], 2), num(dy["adm"], 4), dy["why"]], [], 0, bt.oscillators(c.to_numpy()[-120:], vol.to_numpy()[-120:], *_hl(close)), None]
    return row, fr, (lv, sig, sf)


def load_log(path):
    try:
        with open(path, encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, list) else []
    except Exception:
        return []


def lookup_one(sym, is_feat):
    """Everything extra Yahoo knows about one stock: analyst changes, size, sector, headlines. Raises nothing."""
    import yfinance as yf
    tk = yf.Ticker(sym)
    rws, note = bs.analyst_rows(tk, days=60, limit=12)
    out = dict(analyst=dict(rows=rws, note=note, target=bs.price_targets(tk) if is_feat else None))
    out["cap"], out["sector"] = bs.company_facts(tk)
    out["news"] = bs.stock_news(tk, 6)
    out["ok"] = bool(out["cap"] or out["sector"] or out["news"] or rws)
    return out


def merge_news(arts, sym, items, seen):
    """Add Yahoo's headlines for one stock to the article list. A headline already present just gains this ticker."""
    used = 0
    for it in items:
        key = re.sub(r"\W+", "", it["title"].lower())[:80]
        if key in seen:
            a = seen[key]
            if sym not in a["tickers"] and len(a["tickers"]) < 5:
                a["tickers"].append(sym)
            continue
        a = bf.make_article(it["source"], it["title"], it["summary"], it["url"], it["iso"], [sym], via="Yahoo Finance")
        arts.append(a)
        seen[key] = a
        used += 1
    return used


def run(args):
    t0 = time.time()
    arts, feeds_status, sp = [], [], {}
    if args.demo:
        stocks, sp, prices, arts, feeds_status = demo_world()
        failed, universe_note = [], "Practice data"
    else:
        stocks, sp, universe_note = bs.get_universe()
        for t in read_extras(args.watchlist):
            stocks.setdefault(t, (t, "Other"))
        if getattr(args, "no_etfs", False):
            for t in list(bs.ETF_SET):
                stocks.pop(t, None)
            print("ETFs skipped (--no-etfs)")
        pennies = read_extras(getattr(args, "pennies", "pennies.txt"))
        for t in pennies:
            stocks.setdefault(t, (t, "OTC"))
        if pennies:
            print("pennies.txt: %d extra tickers added to the scan" % len(pennies))
        arts, feeds_status = bf.collect(bf.read_feed_list(args.feeds), stocks)
        print("Stocks to scan: %d (%s)" % (len(stocks), universe_note))
        print("Headlines naming a listed stock: %d from %d of %d sources loaded" % (len(arts), sum(1 for x in feeds_status if x["ok"]), len(feeds_status)))
        for x in feeds_status:
            print("  %-48s %s  read %d, named a stock %d %s" % (x["name"][:48], "ok    " if x["ok"] else "FAILED", x["read"], x["used"], x["error"]))
        prices, failed = bs.download_prices(list(stocks), chunk=args.chunk, pause=args.pause, verbose=True)
        if len(prices) < 200 and not args.allow_small:
            sys.exit("Only %d stocks loaded (Yahoo may be limiting requests), so the site was not changed. Run it again later." % len(prices))
    if not prices:
        sys.exit("No real prices could be loaded, so the site was not changed.")

    ci = dict((k, i) for i, k in enumerate(COLS))
    rows, hist, hzhist, shist, aiparts = [], [], [], [], []
    for sym, (close, vol) in prices.items():
        try:
            row, fr, extra = build_row(sym, close, vol, stocks, sp)
        except Exception as ex:
            if args.demo:
                raise
            row = None
        if row is None:
            failed.append(sym)
            continue
        rows.append(row)
        if row[ci["liq"]] and not args.no_backtest:
            hist.append(bc.history_frame(fr))
            hzhist.append(bc.horizon_history(fr, extra[1]))
            shist.append(bc.setup_history(fr, extra[2]))
            if not args.no_ai:
                try:
                    aiparts.append(bai.samples(sym, fr, extra[2]["bs"]))
                except Exception:
                    if args.demo:
                        raise
    if not rows:
        sys.exit("No stock had enough real history to calculate, so the site was not changed.")
    # index lists, index levels and Nasdaq-wide sizes/sectors
    nfacts, ix_mem, ixrows, ixnotes = {}, {}, [], []
    if args.demo:
        for k, sy in enumerate(list(prices)[:150]):
            ix_mem[sy] = (["SPX"] if k % 3 == 0 else []) + (["DJI"] if k % 25 == 0 else []) + (["NDX"] if k % 7 == 0 else [])
        rng_i = np.random.default_rng(11)
        ixp = {}
        for i, (iid, _, nm) in enumerate(bs.INDEXES[:4]):
            idx_i = list(prices.values())[0][0].index
            lvl = 4000.0 * (i + 1) * np.exp(np.cumsum(rng_i.normal(0.0004, 0.009, len(idx_i))))
            ixp[iid] = (pd.Series(lvl, index=idx_i), pd.Series(np.ones(len(idx_i)), index=idx_i))
    else:
        nfacts, nnotes = bs.size_facts()
        ixnotes += nnotes
        print("Company sizes: %d stocks%s" % (len(nfacts), "" if nfacts else " (none: " + "; ".join(nnotes) + ")"))
        try:
            ix_mem, n2 = bs.index_members(sp)
            ixnotes += n2
        except Exception as ex:
            ixnotes.append("Index lists unavailable (%s)" % type(ex).__name__)
        try:
            ixp = bs.index_prices()
        except Exception as ex:
            ixp = {}
            ixnotes.append("Index levels unavailable (%s)" % type(ex).__name__)
    etf_set = set(bs.ETF_SET)
    if args.demo:
        etf_set = set(r[0] for k, r in enumerate(rows) if k % 11 == 0)
    for r in rows:
        r[ci["ix"]] = ix_mem.get(r[0], [])
        if r[0] in etf_set:
            r[ci["etf"]] = 2 if (args.demo and r[0].endswith("A")) or bs.LEVERAGED_RE.search(r[1] or "") else 1
            if args.demo:
                r[ci["name"]] = ("Practice Leveraged ETF " if r[ci["etf"]] == 2 else "Practice Index ETF ") + r[0][2:]
    inames = dict((i, n) for i, _, n in bs.INDEXES)
    for iid, (icl, ivol) in ixp.items():
        try:
            if float(ivol.sum()) <= 0:
                ivol = pd.Series(np.ones(len(icl)), index=icl.index)
            irow, _, _ = build_row(iid, icl, ivol, {iid: (inames[iid], "Index")}, {})
            if irow:
                irow[ci["liq"]] = 0
                ixrows.append(irow)
        except Exception as ex:
            if args.demo:
                raise
            ixnotes.append("%s could not be analysed (%s)" % (inames[iid], type(ex).__name__))
    cal = bc.calibration(hist) if hist else None
    if hzhist:
        cal = dict(cal or {}, hz=bc.horizon_calibration(hzhist))
    if shist:
        cal = dict(cal or {}, setup=bc.setup_calibration(shist))
    del hist, hzhist, shist
    ai_scores, ai_eval = {}, None
    if aiparts:
        ai_scores, ai_eval = bai.run(aiparts, log=print)
        print("AI methods: %d stocks scored%s" % (len(ai_scores), ", tested on the newest %d trading days" % ai_eval["meta"]["test_days"] if ai_eval else ""))
        for r_ in rows:
            r_[ci["ai"]] = ai_scores.get(r_[0])
        if ai_eval:
            cal = dict(cal or {}, ai=ai_eval)
    del aiparts
    if not args.no_backtest:
        liq_syms = sorted(r[0] for r in rows if r[ci["liq"]])
        pick = np.random.default_rng(int(pd.Timestamp.now().strftime("%Y%m%d"))).permutation(len(liq_syms))[:PATTERN_SAMPLE]
        try:
            ph = bp.history_sample([prices[liq_syms[i]][0].to_numpy() for i in pick])
            cal = dict(cal or {}, pat=ph, pat_n=len(pick))
            try:
                sh = bt.signal_history([(prices[liq_syms[i]][0].to_numpy(), prices[liq_syms[i]][0].attrs.get("ohl_full"), prices[liq_syms[i]][1].to_numpy()) for i in pick[:150]])
                cal = dict(cal or {}, sig=sh)
            except Exception as ex:
                print("signal history check skipped (%s)" % type(ex).__name__)
        except Exception as ex:
            print("pattern history check skipped (%s)" % type(ex).__name__)
    asof = pd.Series([p[0].index[-1] for p in prices.values()]).mode().iloc[0]
    live = [r for r in rows if r[ci["liq"]]]
    inside = sorted([r for r in live if r[ci["st"]] == "i"], key=lambda r: -r[ci["score"]])
    broke = sorted([r for r in live if r[ci["st"]] == "a"], key=lambda r: -(r[ci["vr5"]] or 0))
    early = sorted([r for r in live if r[ci["stg"]] == "B"], key=lambda r: -r[ci["bs"]])
    tired = sorted([r for r in live if r[ci["stg"]] == "T"], key=lambda r: -r[ci["ss"]])
    swing_l = sorted([r for r in live if r[ci["sw"]]], key=lambda r: -r[ci["sw"]][0])
    day_l = sorted([r for r in live if r[ci["dy"]]], key=lambda r: -r[ci["dy"]][0])
    ai_b = sorted([r for r in live if r[ci["ai"]] and r[ci["ai"]][0] is not None and r[ci["st"]] == "i" and r[ci["etf"]] != 2], key=lambda r: -r[ci["ai"]][0])
    ai_s = sorted([r for r in live if r[ci["ai"]] and r[ci["ai"]][2] is not None and r[ci["etf"]] != 2], key=lambda r: -r[ci["ai"]][2])
    ai_d = sorted([r for r in live if r[ci["ai"]] and r[ci["ai"]][4] is not None and r[ci["dv"]] >= 10e6 and r[ci["etf"]] != 2], key=lambda r: -r[ci["ai"]][4])
    scanned = set(r[0] for r in rows)
    mentioned = [x for x, a in sorted(bf.by_stock(arts).items(), key=lambda kv: -len(kv[1])) if x in scanned]

    # who gets a stored chart and a Wall Street lookup
    featured = []
    for lst in ([r[0] for r in early[:15]], [r[0] for r in tired[:10]], [r[0] for r in inside[:12]], [r[0] for r in broke[:6]], mentioned[:12]):
        for x in lst:
            if x not in featured:
                featured.append(x)
    chart_syms = list(featured)
    for lst in ([r[0] for r in early[:150]], [r[0] for r in tired[:100]], [r[0] for r in inside[:150]], [r[0] for r in broke[:80]], mentioned, read_extras(args.watchlist)):
        for x in lst:
            if x in scanned and x not in chart_syms:
                chart_syms.append(x)
    chart_syms = chart_syms[:MAX_CHARTS]
    chart_syms = [r[0] for r in ixrows] + chart_syms
    prices.update(ixp)
    charts = {}
    for x in chart_syms:
        close, vol = prices[x]
        c = close.iloc[-bc.WINDOW:]
        v = vol.iloc[-bc.WINDOW:]
        dec = 4 if float(c.iloc[-1]) < 1 else 2
        charts[x] = dict(c=[round(float(q), dec) for q in c], v=[int(q) for q in v.fillna(0)])

    # candidates for the extra Yahoo lookups (company size, sector, headlines, bank rating changes)
    N_TOP = 20
    sc = ci["score"]

    def hztot(r, i):
        return bc.horizon_total(r[ci["hz"]][i])
    cand = list(featured)
    for lst in ([r[0] for r in early[:80]], [r[0] for r in tired[:60]]):
        for x in lst:
            if x not in cand:
                cand.append(x)
    for i in range(4):
        pairs = [(r, hztot(r, i)) for r in live if hztot(r, i) is not None]
        buys = sorted([p for p in pairs if p[1] >= bc.BUY_AT], key=lambda p: (-p[1], -p[0][sc]))
        sells = sorted([p for p in pairs if p[1] <= bc.SELL_AT], key=lambda p: (p[1], p[0][sc]))
        for p in buys[:N_TOP] + sells[:N_TOP]:
            if p[0][0] not in cand:
                cand.append(p[0][0])
    for lst in ([r[0] for r in inside[:N_TOP]], [r[0] for r in broke[:N_TOP]], mentioned[:40]):
        for x in lst:
            if x not in cand:
                cand.append(x)
    cand = cand[:MAX_LOOKUPS]

    analyst, moves, news_n = {}, [], 0
    caps = dict((k, v[0]) for k, v in nfacts.items() if v[0] and k in scanned)
    secs = dict((k, v[1]) for k, v in nfacts.items() if v[1] and k in scanned)
    seen = dict((re.sub(r"\W+", "", a["title"].lower())[:80], a) for a in arts)
    news_status = dict(name="Yahoo Finance headlines, looked up stock by stock", url="", ok=True, read=0, used=0, error="", kind="stock")
    if args.demo:
        rng0 = np.random.default_rng(7)
        for sym in cand:
            px = float(prices[sym][0].iloc[-1])
            caps[sym] = float(px * rng0.uniform(5e6, 4e9))
            secs[sym] = DEMO_SECTORS[int(rng0.integers(len(DEMO_SECTORS)))]
            rws = [dict(date="Dec 15", iso="2026-12-15", firm="Practice Bank Securities", bank="Practice Bank", action="Upgrade", to="Overweight", frm="Equal-Weight", bucket="Buy"),
                   dict(date="Dec 10", iso="2026-12-10", firm="Practice Research Co", bank=None, action="Downgrade", to="Hold", frm="Buy", bucket="Hold")][: 1 + int(rng0.integers(2))]
            analyst[sym] = dict(rows=rws, note="", target=dict(mean=px * 1.12, low=px * 0.9, high=px * 1.4) if sym in featured[:30] else None)
        for r0 in rows:
            caps.setdefault(r0[0], float(r0[ci["price"]] * rng0.uniform(5e6, 4e9)))
    else:
        import threading
        from concurrent.futures import ThreadPoolExecutor, as_completed
        lock, state = threading.Lock(), dict(fails=0, stop=False, done=0)
        deadline = time.time() + LOOKUP_MINUTES * 60
        print("Looking up size, sector, analyst changes and headlines for %d stocks..." % len(cand), flush=True)

        def job(sym):
            if state["stop"] or time.time() > deadline:
                return sym, None
            try:
                r = lookup_one(sym, sym in featured[:30])
            except Exception as ex:
                r = dict(ok=False, error=type(ex).__name__)
            time.sleep(0.2)
            return sym, r
        with ThreadPoolExecutor(max_workers=LOOKUP_THREADS) as ex:
            for fut in as_completed([ex.submit(job, x) for x in cand]):
                sym, r = fut.result()
                if r is None:
                    continue
                with lock:
                    state["done"] += 1
                    if not r.get("ok"):
                        state["fails"] += 1
                        if state["fails"] >= 25 and state["fails"] > 0.6 * state["done"]:
                            state["stop"] = True
                        analyst[sym] = dict(rows=[], note="Analyst data could not be loaded.", target=None)
                        continue
                    analyst[sym] = r["analyst"]
                    if r["cap"]:
                        caps[sym] = r["cap"]
                    if r["sector"]:
                        secs[sym] = r["sector"]
                    news_status["read"] += len(r["news"])
                    news_n += merge_news(arts, sym, r["news"], seen)
        news_status["used"] = news_n
        if state["stop"]:
            news_status.update(ok=False, error="stopped early: Yahoo refused too many requests (%d of %d failed)" % (state["fails"], state["done"]))
        print("  lookups: %d done, %d failed; sizes %d, sectors %d, new headlines %d" % (state["done"], state["fails"], len(caps), len(secs), news_n))
    feeds_status.append(news_status)
    for r in rows:
        if not r[ci["sec"]] and r[0] in secs:
            r[ci["sec"]] = secs[r[0]]
    arts.sort(key=lambda a: a.get("iso", ""), reverse=True)
    cut = str((pd.Timestamp(asof) - pd.Timedelta(days=30)).date())
    for sym, a in analyst.items():
        for r in a["rows"]:
            if r.get("iso", "") >= cut and r["action"] in ("Upgrade", "Downgrade", "Initiated"):
                moves.append(dict(sym=sym, date=r["date"], iso=r["iso"], firm=r["firm"], bank=r.get("bank"), action=r["action"], to=r["to"], frm=r["frm"], bucket=r["bucket"]))
    moves.sort(key=lambda m: m["iso"], reverse=True)
    moves = moves[:400]

    # forward log: today's top picks saved, older picks followed with real prices
    log_path = os.path.join(args.site, "signals.json")
    log = [] if args.demo else load_log(log_path)
    day = str(pd.Timestamp(asof).date())
    today_picks = [("ready", r) for r in inside[:10]] + [("buy", r) for r in early[:10]] + [("sell", r) for r in tired[:10]] + [("swing", r) for r in swing_l[:8]] + [("day", r) for r in day_l[:8]] + [("aib", r) for r in ai_b[:8]] + [("ais", r) for r in ai_s[:8]] + [("aid", r) for r in ai_d[:8]]
    if not args.demo:
        for kind, r in today_picks:
            if any(e.get("date") == day and e.get("kind", "ready") == kind and e["sym"] == r[0] for e in log):
                continue
            sc_i = ci["score"] if kind == "ready" else ci["bs"] if kind == "buy" else ci["ss"] if kind == "sell" else None
            tg = r[ci["tgt"]]
            if kind == "swing":
                tg = r[ci["sw"]][2]
            if kind in ("aib", "ais", "aid"):
                sc_val = round(100 * r[ci["ai"]][{"aib": 0, "ais": 2, "aid": 4}[kind]], 1)
                tg = r[ci["ai"]][8] if kind != "aid" else None
            else:
                sc_val = r[sc_i] if sc_i is not None else r[ci["sw"]][0] if kind == "swing" else r[ci["dy"]][0]
            if kind == "buy" and r[ci["pat"]]:
                tg = r[ci["pat"]][4]
            log.append(dict(date=day, kind=kind, sym=r[0], score=sc_val, price=r[ci["price"]], tgt=None if kind in ("sell", "day", "aid") else tg))
    cutoff = str((pd.Timestamp(asof) - pd.Timedelta(days=90)).date())
    log = [e for e in log if e.get("date", "") >= cutoff][-1200:]
    shown = []
    for e in log:
        if e["sym"] in prices:
            close = prices[e["sym"]][0]
            after = close[close.index > pd.Timestamp(e["date"])]
            e2 = dict(e, now=num(close.iloc[-1]), best=num(after.max()) if len(after) else None, low=num(after.min()) if len(after) else None, days=int(len(after)))
        else:
            e2 = dict(e, now=None, best=None, low=None, days=0)
        e2.setdefault("kind", "ready")
        shown.append(e2)
    shown = sorted(shown, key=lambda e: (e["date"], e["score"]), reverse=True)[:150]

    updated = now_label() + (" (practice data)" if args.demo else "")
    pat_n = sum(1 for r in rows if r[ci["pat"]] and not r[ci["pat"]][0].startswith("stair"))
    meta = dict(version=bc.VERSION, updated=updated, demo=bool(args.demo), universe_note=universe_note, scanned=len(rows), universe_n=len(stocks),
                skipped=len(set(failed)), messages=bw_site.MESSAGES, asof=day, patterns_found=pat_n)
    rows.sort(key=lambda r: -r[ci["score"]])
    bw_site.write_assets(args.site, meta, COLS, rows, arts, feeds_status, cal, analyst, shown, charts, caps, moves, extra=dict(ix=ixrows, ixnotes=ixnotes, cdl=bt.CANDLES, osc=bt.OSC))
    if not args.demo:
        with open(log_path, "w", encoding="utf-8") as f:
            json.dump(log, f, separators=(",", ":"), default=float)
    summary = dict(version=bc.VERSION, updated=updated, demo=bool(args.demo), price_date=day, scanned=len(rows), skipped=len(set(failed)),
                   liquid=len(live), bank_moves_30d=len(moves), sizes_known=len(caps), sectors_known=len(secs), headlines=len(arts),
                   swing_n=len(swing_l), day_n=len(day_l), buy_low=[dict(symbol=r[0], score=r[ci["bs"]], reward_to_risk=r[ci["rr"]], pattern=(r[ci["pat"]] or [None])[0]) for r in early[:12]],
                   sell_high=[dict(symbol=r[0], score=r[ci["ss"]], signs=r[ci["tr"]]) for r in tired[:12]],
                   closest_to_breakout=[dict(symbol=r[0], readiness=r[ci["score"]], chart_target=r[ci["tgt"]]) for r in inside[:12]],
                   broke_out=[dict(symbol=r[0], volume_vs_normal=r[ci["vr5"]]) for r in broke[:12]],
                   named_by_sites=mentioned[:20], sites=[dict(name=x["name"], ok=x["ok"], read=x["read"], used=x["used"]) for x in feeds_status], calibration=cal)
    with open(os.path.join(args.site, "data.json"), "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2, default=float)
    print("Version %s: scanned %d stocks (%d liquid), skipped %d, in %.0f seconds. Buy-low zone: %d, sell-high zone: %d, shapes found: %d." % (
        bc.VERSION, len(rows), len(live), len(set(failed)), time.time() - t0, len(early), len(tired), pat_n))
    print("Closest to a breakout: %s" % ", ".join("%s (%.0f)" % (r[0], r[ci["score"]]) for r in inside[:5]))
    return os.path.abspath(os.path.join(args.site, "index.html"))


def main():
    ap = argparse.ArgumentParser(description="Free stock study site with real data, found automatically.")
    ap.add_argument("--site", default="docs", help="folder to write the website into")
    ap.add_argument("--watchlist", default="watchlist.txt", help="optional extra tickers to always include")
    ap.add_argument("--no-etfs", action="store_true", help="do not scan ETFs (makes the update much faster)")
    ap.add_argument("--pennies", default="pennies.txt", help="optional list of penny-stock / OTC tickers to scan")
    ap.add_argument("--feeds", default="feeds.txt", help="websites to read recommendations from")
    ap.add_argument("--demo", action="store_true", help="practice data for previewing the design only")
    ap.add_argument("--no-backtest", action="store_true")
    ap.add_argument("--no-ai", action="store_true", help="skip the AI methods")
    ap.add_argument("--no-open", action="store_true")
    ap.add_argument("--chunk", type=int, default=100, help="stocks per download batch")
    ap.add_argument("--pause", type=float, default=3.0, help="seconds to wait between retries")
    ap.add_argument("--allow-small", action="store_true", help="allow fewer than 200 stocks (testing)")
    ap.add_argument("--placeholder", action="store_true", help="write the 'first update is coming' page and stop")
    args = ap.parse_args()
    if args.placeholder:
        os.makedirs(args.site, exist_ok=True)
        path = os.path.join(args.site, "index.html")
        open(path, "w", encoding="utf-8").write(bw_site.waiting_html())
        print("Wrote", path)
        return
    path = run(args)
    print("Wrote", path)
    if not args.no_open and not os.environ.get("GITHUB_ACTIONS"):
        webbrowser.open("file://" + path)


if __name__ == "__main__":
    main()
