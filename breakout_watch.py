#!/usr/bin/env python3
"""Breakout Watch: a free, real-data stock study site that updates itself.

Each run it
  1. finds stocks to scan on its own (the S&P 500, plus any stock The Motley
     Fool's latest headlines mention, plus optional extras in watchlist.txt),
  2. downloads about 2 years of real daily prices for all of them,
  3. scores each stock with a 0 to 100 "breakout readiness" calculator and a
     six-indicator up/down outlook,
  4. reads The Motley Fool's public headline feed and shows which stocks it is
     writing about, and why, next to our own calculation,
  5. replays the calculator on every past day to show what really happened,
  6. writes a green and white web page to docs/index.html.

It never invents numbers. If something cannot be loaded, the page says so.
--demo makes practice data to preview the design, and labels the page as such.

This is for learning. It is not financial advice.
"""
import argparse
import datetime as dt
import json
import os
import re
import sys
import time
import webbrowser

import numpy as np
import pandas as pd

import bw_core as bc
import bw_sources as bs
import bw_site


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


# ----------------------------------------------------------------- demo data


def demo_world(n=70):
    """Practice data for previewing the design only. Never used by the daily job."""
    stocks, prices = {}, {}
    idx = pd.bdate_range(end=pd.Timestamp.now().normalize(), periods=500)
    for k in range(n):
        sym = "PR%s" % (chr(65 + k // 26) + chr(65 + k % 26))
        rng = np.random.default_rng(1000 + k)
        p, close, vol = 50.0, [], []
        for _ in range(440):
            p *= 1 + rng.normal(0.0003, 0.013)
            close.append(p)
            vol.append(1e6 * (1 + rng.normal() * 0.2))
        kind = k % 5
        tail = [[(60, 0.0014, 0.01)], [(40, 0.0006, 0.011), (17, 0.0, 0.0045), (3, 0.019, 0.003)],
                [(60, -0.0013, 0.012)], [(60, 0.0, 0.013)], [(40, 0.001, 0.011), (20, 0.0, 0.004)]][kind]
        for d, drift, v in tail:
            for _ in range(d):
                p *= 1 + drift + rng.normal() * v
                close.append(p)
                vol.append(1e6 * (2.3 if (kind == 1 and d == 3) else 1.0) * (1 + rng.normal() * 0.15))
        prices[sym] = (pd.Series(np.round(close, 2), index=idx), pd.Series(vol, index=idx))
        stocks[sym] = ("Practice Company %s" % sym[2:], ["Technology", "Health Care", "Industrials", "Financials"][k % 4])
    syms = list(stocks)
    fool = [dict(title="Why %s (NASDAQ: %s) Could Be a Buy" % (stocks[syms[1]][0], syms[1]), url="", summary="Practice summary text for the design preview only.",
                 date="Dec 15", tickers=[syms[1], syms[6]], stance="Buy-leaning", matched=["buy"]),
            dict(title="Is %s (NYSE: %s) Overvalued?" % (stocks[syms[2]][0], syms[2]), url="", summary="Another practice summary.",
                 date="Dec 14", tickers=[syms[2]], stance="Caution-leaning", matched=["overvalued"]),
            dict(title="Practice market roundup", url="", summary="", date="Dec 14", tickers=[], stance="Mixed or news", matched=[])]
    return stocks, prices, fool


# --------------------------------------------------------------------- build


def run(args):
    today = dt.date.today()
    fool, fool_note = None, ""
    if args.demo:
        stocks, prices, fool = demo_world()
        failed, universe_note = [], "Practice data"
        extras = []
    else:
        try:
            fool = bs.fool_articles()
        except Exception as ex:
            fool_note = "%s: %s" % (type(ex).__name__, str(ex)[:100])
        stocks, universe_note = bs.get_universe()
        extras = read_extras(args.watchlist)
        order = list(stocks)
        for t in extras + [t for a in (fool or []) for t in a["tickers"]]:
            if t not in stocks:
                stocks[t] = (t, "")
                order.append(t)
        print("Scanning %d stocks (%s)..." % (len(order), universe_note))
        prices, failed = bs.download_prices(order)
    if not prices:
        sys.exit("No real prices could be loaded, so the site was not changed.")

    rows, store, hist = [], {}, []
    for sym, (close, vol) in prices.items():
        try:
            fr = bc.readiness_frame(close, vol)
            if fr["score"].iloc[-1] != fr["score"].iloc[-1]:      # NaN: not enough history
                failed.append(sym)
                continue
            rn = bc.readiness_now(fr)
            a = bc.analyze(close.iloc[-bc.WINDOW:], vol.iloc[-bc.WINDOW:])
            if not args.no_backtest:
                hist.append(bc.history_frame(fr))
        except Exception as ex:
            failed.append(sym)
            continue
        name, sector = stocks.get(sym, (sym, ""))
        rows.append(dict(sym=sym, name=name, sector=sector, last=float(close.iloc[-1]), score=rn["score"], state=rn["state"],
                         pts=[p["pts"] for p in rn["parts"]], gap=rn["gap"], rank=rn["rank"], trend=rn["trend"], vr5=rn["vr5"],
                         vr3=a["vr"], rsi=rn["rsi"], hist=rn["hist"], outlook=a["outlook"], above=-rn["gap"] if rn["gap"] < 0 else 0.0))
        store[sym] = dict(rn=rn, a=a, last_date=close.index[-1])
    if not rows:
        sys.exit("No stock had enough real history to calculate, so the site was not changed.")
    cal = bc.calibration(hist) if hist else None
    by_sym = dict((r["sym"], r) for r in rows)

    inside = sorted([r for r in rows if r["state"] == "inside"], key=lambda r: -r["score"])
    broke = sorted([r for r in rows if r["state"] == "above"], key=lambda r: -(r["vr3"] or 0))
    mentions = {}
    for art in fool or []:
        for t in art["tickers"]:
            mentions[t] = mentions.get(t, 0) + 1
    picks, why = [], {}

    def pick(sym, reason):
        if sym in store:
            if sym not in why:
                picks.append(sym)
                why[sym] = reason
            else:
                why[sym] += " " + reason

    for i, r in enumerate(inside[:8], 1):
        pick(r["sym"], "It ranks #%d of %d stocks for breakout readiness today, with %.0f out of 100." % (i, len(inside), r["score"]))
    for r in broke[:4]:
        pick(r["sym"], "It closed above its 20-day high, which is a breakout.")
    for sym, n in sorted(mentions.items(), key=lambda kv: -kv[1])[:6]:
        pick(sym, "The Motley Fool's latest headlines mention it in %d article%s." % (n, "" if n == 1 else "s"))

    featured = []
    for sym in picks:
        analysts, note = [], ""
        if args.demo:
            analysts = [dict(date="Dec 01", firm="Practice Firm A", action="Upgrade", to="Buy", frm="Hold", bucket="Buy")]
        else:
            try:
                import yfinance as yf
                analysts, note = bs.analyst_rows(yf.Ticker(sym))
                time.sleep(0.4)
            except Exception as ex:
                note = "Analyst rating changes could not be loaded (%s)." % type(ex).__name__
        s = store[sym]
        featured.append(dict(sym=sym, name=by_sym[sym]["name"], a=s["a"], rn=s["rn"], last_date=s["last_date"],
                             analysts=analysts, analyst_note=note, why=why[sym]))

    ctx = dict(rows=rows, cal=cal, today=today, featured=featured, fool=fool, fool_note=fool_note, failed=sorted(set(failed)),
               demo=args.demo, universe_note=universe_note, now_label=now_label() + (" (practice data)" if args.demo else ""))
    page = bw_site.build_site(ctx)
    os.makedirs(args.site, exist_ok=True)
    index = os.path.join(args.site, "index.html")
    with open(index, "w", encoding="utf-8") as f:
        f.write(page)
    summary = dict(updated=ctx["now_label"], demo=args.demo, scanned=len(rows), skipped=len(ctx["failed"]),
                   closest_to_breakout=[dict(symbol=r["sym"], readiness=round(r["score"], 1)) for r in inside[:12]],
                   broke_out=[dict(symbol=r["sym"], above_old_high=round(r["above"], 4)) for r in broke[:12]],
                   motley_fool_mentions=mentions, calibration=cal)
    with open(os.path.join(args.site, "data.json"), "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2, default=float)
    print("Scanned %d stocks, skipped %d. Closest to a breakout: %s" % (
        len(rows), len(ctx["failed"]), ", ".join("%s (%.0f)" % (r["sym"], r["score"]) for r in inside[:5])))
    return os.path.abspath(index)


def main():
    ap = argparse.ArgumentParser(description="Free stock study site with real data, found automatically.")
    ap.add_argument("--site", default="docs", help="folder to write the website into")
    ap.add_argument("--watchlist", default="watchlist.txt", help="optional extra tickers to always include")
    ap.add_argument("--demo", action="store_true", help="practice data for previewing the design only")
    ap.add_argument("--no-backtest", action="store_true")
    ap.add_argument("--no-open", action="store_true")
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
