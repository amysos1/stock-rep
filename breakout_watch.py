#!/usr/bin/env python3
"""Breakout Watch (version 3): a free, real-data stock study site that updates itself.

Each run it
  1. finds every common stock listed on a US exchange (Nasdaq Trader symbol files),
  2. reads the public headline feeds of several finance sites (feeds.txt) and notes
     which stocks they name and whether the headline says upgrade, downgrade, buy...
  3. downloads about 2 years of real daily prices for all of those stocks,
  4. scores each stock with a 0 to 100 breakout readiness calculator, a chart-based
     "how high" target and a five-check up/down outlook,
  5. replays the calculator on past days to show what really happened afterwards,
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
import bw_feeds as bf
import bw_sources as bs
import bw_site

COLS = ["sym", "name", "ex", "sp", "sec", "price", "d1", "d5", "d20", "score", "out", "st", "gap", "hi", "lo", "tgt", "tpct",
        "swing", "rsi", "vr5", "rank", "trend", "hist", "p", "o", "dv", "h52", "l52", "liq", "hz", "d252", "d480"]
MAX_CHARTS = 400
MAX_LOOKUPS = 380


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
        for _ in range(440):
            p *= 1 + rng.normal(0.0003, 0.013)
            close.append(p)
            vol.append(base_v * (1 + rng.normal() * 0.2))
        kind = k % 5
        tail = [[(60, 0.0014, 0.01)], [(40, 0.0006, 0.011), (17, 0.0, 0.0045), (3, 0.019, 0.003)],
                [(60, -0.0013, 0.012)], [(60, 0.0, 0.013)], [(40, 0.001, 0.011), (20, 0.0, 0.004)]][kind]
        for d, drift, v in tail:
            for _ in range(d):
                p *= 1 + drift + rng.normal() * v
                close.append(p)
                vol.append(base_v * (2.3 if (kind == 1 and d == 3) else 1.0) * (1 + rng.normal() * 0.15))
        prices[sym] = (pd.Series(np.round(close, 2), index=idx), pd.Series(vol, index=idx))
        stocks[sym] = ("Practice Company %s" % sym[2:], exch[k % 4])
    syms = list(stocks)
    arts = [dict(source="Practice Site A", title="Why %s (NASDAQ: %s) Could Be a Buy" % (stocks[syms[1]][0], syms[1]), url="", summary="Practice summary text for the design preview only.",
                 date="Dec 15", tickers=[syms[1], syms[6]], label="Buy-leaning", tone="up", matched=["buy"], stance="buy", banks=[]),
            dict(source="Practice Site B", title="Analyst upgrades %s to Buy" % stocks[syms[11]][0], url="", summary="Practice upgrade headline.",
                 date="Dec 15", tickers=[syms[11]], label="Upgrade", tone="up", matched=["upgrades", "overweight"], stance="buy", banks=["Practice Bank"]),
            dict(source="Practice Site A", title="Is %s (NYSE: %s) Overvalued?" % (stocks[syms[2]][0], syms[2]), url="", summary="Another practice summary.",
                 date="Dec 14", tickers=[syms[2]], label="Caution-leaning", tone="down", matched=["overvalued"], stance="sell", banks=[])]
    feeds = [dict(name="Practice Site A", url="", ok=True, read=30, used=2, error=""),
             dict(name="Practice Site B", url="", ok=True, read=12, used=1, error=""),
             dict(name="Practice Site C", url="", ok=False, read=0, used=0, error="HTTPError: practice failure shown on purpose")]
    sp = dict((s, "Technology") for s in syms[::7])
    return stocks, sp, prices, arts, feeds


# --------------------------------------------------------------------- build


def build_row(sym, close, vol, stocks, sp):
    fr = bc.readiness_frame(close, vol)
    if fr["score"].iloc[-1] != fr["score"].iloc[-1]:
        return None, None, None
    rn = bc.readiness_now(fr)
    lv = bc.levels(close, vol)
    c = close
    name, ex = stocks.get(sym, (sym, "Other"))
    row = [sym, name, ex, 1 if sym in sp else 0, sp.get(sym, ""), num(lv["last"]), num(c.iloc[-1] / c.iloc[-2] - 1), num(c.iloc[-1] / c.iloc[-6] - 1),
           num(c.iloc[-1] / c.iloc[-21] - 1), num(rn["score"], 1), rn["outlook_score"], "a" if rn["state"] == "above" else "i", num(rn["gap"]),
           num(lv["hi"]), num(lv["lo"]), num(lv["target"]), num(lv["target_pct"]), num(lv["swing"]), num(rn["rsi"], 1), num(rn["vr5"], 2),
           num(rn["rank"], 3), int(rn["trend"]), num(rn["hist"], 4), [num(p["pts"], 1) for p in rn["parts"]], rn["o"], num(lv["dv"], 0),
           num(lv["from_high52"]), num(lv["from_low52"]), 1 if bc.is_liquid(lv["last"], lv["dv"]) else 0]
    sig = bc.signal_frame(fr)
    row += [bc.signals_now(sig),
            num(c.iloc[-1] / c.iloc[-253] - 1) if len(c) > 253 else None,
            num(c.iloc[-1] / c.iloc[-481] - 1) if len(c) > 481 else None]
    return row, fr, (lv, sig)


def load_log(path):
    try:
        with open(path, encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, list) else []
    except Exception:
        return []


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
        arts, feeds_status = bf.collect(bf.read_feed_list(args.feeds), stocks)
        print("Stocks to scan: %d (%s)" % (len(stocks), universe_note))
        print("Headlines naming a listed stock: %d from %d sites loaded" % (len(arts), sum(1 for s in feeds_status if s["ok"])))
        prices, failed = bs.download_prices(list(stocks), chunk=args.chunk, pause=args.pause, verbose=True)
        if len(prices) < 200 and not args.allow_small:
            sys.exit("Only %d stocks loaded (Yahoo may be limiting requests), so the site was not changed. Run it again later." % len(prices))
    if not prices:
        sys.exit("No real prices could be loaded, so the site was not changed.")

    rows, hist, hzhist = [], [], []
    for sym, (close, vol) in prices.items():
        try:
            row, fr, extra = build_row(sym, close, vol, stocks, sp)
        except Exception:
            row = None
        if row is None:
            failed.append(sym)
            continue
        rows.append(row)
        if row[COLS.index("liq")] and not args.no_backtest:
            hist.append(bc.history_frame(fr))
            hzhist.append(bc.horizon_history(fr, extra[1]))
    if not rows:
        sys.exit("No stock had enough real history to calculate, so the site was not changed.")
    cal = bc.calibration(hist) if hist else None
    if hzhist:
        cal = dict(cal or {}, hz=bc.horizon_calibration(hzhist))
    del hist, hzhist
    asof = pd.Series([p[0].index[-1] for p in prices.values()]).mode().iloc[0]
    ci = dict((k, i) for i, k in enumerate(COLS))
    live = [r for r in rows if r[ci["liq"]]]
    inside = sorted([r for r in live if r[ci["st"]] == "i"], key=lambda r: -r[ci["score"]])
    broke = sorted([r for r in live if r[ci["st"]] == "a"], key=lambda r: -(r[ci["vr5"]] or 0))
    scanned = set(r[0] for r in rows)
    mentioned = [s for s, a in sorted(bf.by_stock(arts).items(), key=lambda kv: -len(kv[1])) if s in scanned]

    # who gets a stored chart and a Wall Street lookup
    featured = []
    for lst in ([r[0] for r in inside[:15]], [r[0] for r in broke[:6]], mentioned[:12]):
        for s in lst:
            if s not in featured:
                featured.append(s)
    chart_syms = list(featured)
    for lst in ([r[0] for r in inside[:200]], [r[0] for r in broke[:100]], mentioned, read_extras(args.watchlist)):
        for s in lst:
            if s in scanned and s not in chart_syms:
                chart_syms.append(s)
    chart_syms = chart_syms[:MAX_CHARTS]
    charts = {}
    for s in chart_syms:
        close, vol = prices[s]
        c = close.iloc[-bc.WINDOW:]
        v = vol.iloc[-bc.WINDOW:]
        dec = 4 if float(c.iloc[-1]) < 1 else 2
        charts[s] = dict(c=[round(float(x), dec) for x in c], v=[int(x) for x in v.fillna(0)])

    # candidates for the extra Yahoo lookups (company size and bank rating changes): the strongest names on each Today list
    N_TOP = 30
    sc = ci["score"]

    def hztot(r, i):
        return bc.horizon_total(r[ci["hz"]][i])
    cand = list(featured)
    for i in range(4):
        pairs = [(r, hztot(r, i)) for r in live if hztot(r, i) is not None]
        buys = sorted([p for p in pairs if p[1] >= bc.BUY_AT], key=lambda p: (-p[1], -p[0][sc]))
        sells = sorted([p for p in pairs if p[1] <= bc.SELL_AT], key=lambda p: (p[1], p[0][sc]))
        for p in buys[:N_TOP] + sells[:N_TOP]:
            if p[0][0] not in cand:
                cand.append(p[0][0])
    for lst in ([r[0] for r in inside[:N_TOP]], [r[0] for r in broke[:N_TOP]], mentioned[:40]):
        for sym in lst:
            if sym not in cand:
                cand.append(sym)
    cand = cand[:MAX_LOOKUPS]

    analyst, caps, moves = {}, {}, []
    fails = 0
    for sym in cand:
        is_feat = sym in featured[:30]
        if args.demo:
            px = float(prices[sym][0].iloc[-1])
            rng = np.random.default_rng(abs(hash(sym)) % 10000)
            caps[sym] = float(px * rng.uniform(5e6, 4e9))
            rws = [dict(date="Dec 15", iso="2026-12-15", firm="Practice Bank Securities", bank="Practice Bank", action="Upgrade", to="Overweight", frm="Equal-Weight", bucket="Buy"),
                   dict(date="Dec 10", iso="2026-12-10", firm="Practice Research Co", bank=None, action="Downgrade", to="Hold", frm="Buy", bucket="Hold")][: 1 + (hash(sym) % 2)]
            analyst[sym] = dict(rows=rws, note="", target=dict(mean=px * 1.12, low=px * 0.9, high=px * 1.4) if is_feat else None)
            continue
        if fails >= 12:
            break
        try:
            import yfinance as yf
            tk = yf.Ticker(sym)
            rws, note = bs.analyst_rows(tk, days=60, limit=12)
            analyst[sym] = dict(rows=rws, note=note, target=bs.price_targets(tk) if is_feat else None)
            mc = bs.market_cap(tk)
            if mc:
                caps[sym] = mc
            fails = 0
            time.sleep(0.3)
        except Exception as ex:
            fails += 1
            analyst[sym] = dict(rows=[], note="Analyst data could not be loaded (%s)." % type(ex).__name__, target=None)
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
    if not args.demo and not any(e.get("date") == day for e in log):
        for r in inside[:10]:
            log.append(dict(date=day, sym=r[0], score=r[ci["score"]], price=r[ci["price"]], tgt=r[ci["tgt"]]))
    cutoff = str((pd.Timestamp(asof) - pd.Timedelta(days=90)).date())
    log = [e for e in log if e.get("date", "") >= cutoff][-600:]
    shown = []
    for e in log:
        if e["sym"] in prices:
            close = prices[e["sym"]][0]
            after = close[close.index > pd.Timestamp(e["date"])]
            e2 = dict(e, now=num(close.iloc[-1]), best=num(after.max()) if len(after) else None, days=int(len(after)))
        else:
            e2 = dict(e, now=None, best=None, days=0)
        shown.append(e2)
    shown = sorted(shown, key=lambda e: (e["date"], e["score"]), reverse=True)[:80]

    updated = now_label() + (" (practice data)" if args.demo else "")
    meta = dict(version=bc.VERSION, updated=updated, demo=bool(args.demo), universe_note=universe_note, scanned=len(rows), universe_n=len(stocks),
                skipped=len(set(failed)), messages=bw_site.MESSAGES, asof=day)
    rows.sort(key=lambda r: -r[ci["score"]])
    bw_site.write_assets(args.site, meta, COLS, rows, arts, feeds_status, cal, analyst, shown, charts, caps, moves)
    if not args.demo:
        with open(log_path, "w", encoding="utf-8") as f:
            json.dump(log, f, separators=(",", ":"), default=float)
    summary = dict(version=bc.VERSION, updated=updated, demo=bool(args.demo), price_date=day, scanned=len(rows), skipped=len(set(failed)),
                   liquid=len(live), bank_moves_30d=len(moves), sizes_known=len(caps), closest_to_breakout=[dict(symbol=r[0], readiness=r[ci["score"]], chart_target=r[ci["tgt"]]) for r in inside[:12]],
                   broke_out=[dict(symbol=r[0], volume_vs_normal=r[ci["vr5"]]) for r in broke[:12]],
                   named_by_sites=mentioned[:20], sites=[dict(name=s["name"], ok=s["ok"]) for s in feeds_status], calibration=cal)
    with open(os.path.join(args.site, "data.json"), "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2, default=float)
    print("Version %s: scanned %d stocks (%d liquid), skipped %d, in %.0f seconds. Closest to a breakout: %s" % (
        bc.VERSION, len(rows), len(live), len(set(failed)), time.time() - t0, ", ".join("%s (%.0f)" % (r[0], r[ci["score"]]) for r in inside[:5])))
    return os.path.abspath(os.path.join(args.site, "index.html"))


def main():
    ap = argparse.ArgumentParser(description="Free stock study site with real data, found automatically.")
    ap.add_argument("--site", default="docs", help="folder to write the website into")
    ap.add_argument("--watchlist", default="watchlist.txt", help="optional extra tickers to always include")
    ap.add_argument("--feeds", default="feeds.txt", help="websites to read recommendations from")
    ap.add_argument("--demo", action="store_true", help="practice data for previewing the design only")
    ap.add_argument("--no-backtest", action="store_true")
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
