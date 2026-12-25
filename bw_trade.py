"""Candlestick formations and the swing-trade / day-trade lists (added in version 3.4).

Candlesticks need each day's open, high, low and close. When only closes are known, no candlestick is reported.
The swing and day-trade lists describe what a stock's chart and volume look like today. They are watch lists
built from daily data, not buy signals, and the day-trade list cannot see intraday price moves.
"""
import numpy as np

# key: (name, bias, bars, what it looks like, how it is read)
CANDLES = {
    "hammer": ("Hammer", "u", 1, "Small body at the top, long lower shadow, after a fall.", "Sellers pushed price down but buyers took it back. A possible bottom."),
    "invham": ("Inverted hammer", "u", 1, "Small body at the bottom, long upper shadow, after a fall.", "Buyers tried to rally. A possible bottom, wants a green day after it."),
    "hang": ("Hanging man", "d", 1, "Hammer shape, but after a rise.", "Sellers showed up near the top. A possible turn down."),
    "shoot": ("Shooting star", "d", 1, "Small body at the bottom, long upper shadow, after a rise.", "Buyers pushed up and were rejected. A possible top."),
    "doji": ("Doji", "e", 1, "Open and close almost equal.", "Indecision. After a long move it can mean the move is tiring."),
    "bmaru": ("Bullish marubozu", "u", 1, "Big green body with almost no shadows.", "Buyers controlled the whole day."),
    "rmaru": ("Bearish marubozu", "d", 1, "Big red body with almost no shadows.", "Sellers controlled the whole day."),
    "bengulf": ("Bullish engulfing", "u", 2, "A green day whose body covers the previous red body.", "Buyers overpowered sellers. A possible bottom."),
    "rengulf": ("Bearish engulfing", "d", 2, "A red day whose body covers the previous green body.", "Sellers overpowered buyers. A possible top."),
    "pierce": ("Piercing line", "u", 2, "Red day, then a green day that closes above the middle of it.", "Buyers took back more than half the loss."),
    "dcc": ("Dark cloud cover", "d", 2, "Green day, then a red day that closes below the middle of it.", "Sellers erased more than half the gain."),
    "bharami": ("Bullish harami", "u", 2, "A small green body inside the previous big red body.", "Selling is slowing down."),
    "rharami": ("Bearish harami", "d", 2, "A small red body inside the previous big green body.", "Buying is slowing down."),
    "tweezb": ("Tweezer bottom", "u", 2, "Two days with nearly the same low after a fall.", "The low held twice."),
    "tweezt": ("Tweezer top", "d", 2, "Two days with nearly the same high after a rise.", "The high held twice."),
    "mstar": ("Morning star", "u", 3, "Big red day, a small day, then a big green day.", "A classic bottom shape."),
    "estar": ("Evening star", "d", 3, "Big green day, a small day, then a big red day.", "A classic top shape."),
    "soldiers": ("Three white soldiers", "u", 3, "Three green days in a row, each closing higher.", "Steady buying."),
    "spin": ("Spinning top", "e", 1, "Small body with long shadows on both sides.", "Neither side won the day. After a long move it can mean the move is tiring."),
    "dragon": ("Dragonfly doji", "u", 1, "Open, high and close at nearly the same price, with a long lower shadow, after a fall.", "Sellers pushed down and lost. A possible bottom."),
    "gravest": ("Gravestone doji", "d", 1, "Open, low and close at nearly the same price, with a long upper shadow, after a rise.", "Buyers pushed up and lost. A possible top."),
    "inside": ("Inside bar", "e", 2, "A day whose high and low sit inside the previous day's range.", "A pause. Traders watch for a break above the high or below the low."),
    "nr4": ("Narrow range (NR4)", "e", 4, "The day's range is the smallest of the last four days.", "Quiet before a move. Traders watch for a break above the high or below the low."),
    "gapup": ("Gap up", "u", 2, "Today opened above yesterday's high.", "Strong demand overnight. A gap that is not filled in the next days is a sign of strength."),
    "gapdn": ("Gap down", "d", 2, "Today opened below yesterday's low.", "Strong selling overnight. A gap that is not filled in the next days is a sign of weakness."),
    "crows": ("Three black crows", "d", 3, "Three red days in a row, each closing lower.", "Steady selling."),
}


def candles(o, h, l, c):
    """Formations that end on the latest bar. o,h,l,c are arrays (at least 8 bars, oldest first). Returns a list of keys."""
    o, h, l, c = [np.asarray(x, float) for x in (o, h, l, c)]
    n = len(c)
    if n < 8 or not all(np.isfinite(x[-8:]).all() for x in (o, h, l, c)):
        return []
    body = np.abs(c - o)
    rng = np.maximum(h - l, 1e-9)
    avg_body = float(np.mean(body[-15:-1])) or 1e-9
    up = lambda i: c[i] > o[i]
    dn = lambda i: c[i] < o[i]
    fell = c[-2] < c[-7] * 0.97 if n >= 8 else False      # prior five bars fell at least 3%
    rose = c[-2] > c[-7] * 1.03 if n >= 8 else False
    out = []
    i = n - 1
    lo_sh, up_sh = min(o[i], c[i]) - l[i], h[i] - max(o[i], c[i])
    small = body[i] <= 0.35 * rng[i]
    if body[i] <= 0.1 * rng[i] and rng[i] > 0:
        out.append("doji")
    if small and lo_sh >= 2 * body[i] and up_sh <= 0.5 * max(body[i], 1e-9) + 0.1 * rng[i] and body[i] > 0.04 * rng[i]:
        if fell:
            out.append("hammer")
        elif rose:
            out.append("hang")
    if small and up_sh >= 2 * body[i] and lo_sh <= 0.5 * max(body[i], 1e-9) + 0.1 * rng[i] and body[i] > 0.04 * rng[i]:
        if fell:
            out.append("invham")
        elif rose:
            out.append("shoot")
    if body[i] >= 1.5 * avg_body and body[i] >= 0.9 * rng[i]:
        out.append("bmaru" if up(i) else "rmaru")
    p = n - 2
    big_p = body[p] >= 0.8 * avg_body
    if dn(p) and up(i) and big_p and o[i] <= c[p] and c[i] >= o[p] and fell:
        out.append("bengulf")
    if up(p) and dn(i) and big_p and o[i] >= c[p] and c[i] <= o[p] and rose:
        out.append("rengulf")
    if dn(p) and up(i) and big_p and fell and o[i] < c[p] and (o[p] + c[p]) / 2 < c[i] < o[p]:
        out.append("pierce")
    if up(p) and dn(i) and big_p and rose and o[i] > c[p] and o[p] < c[i] < (o[p] + c[p]) / 2:
        out.append("dcc")
    if dn(p) and up(i) and big_p and fell and body[i] < 0.6 * body[p] and o[i] > c[p] and c[i] < o[p]:
        out.append("bharami")
    if up(p) and dn(i) and big_p and rose and body[i] < 0.6 * body[p] and o[i] < c[p] and c[i] > o[p]:
        out.append("rharami")
    tol = 0.1 * float(np.mean(rng[-10:]))
    if fell and abs(l[i] - l[p]) <= tol and dn(p) and up(i):
        out.append("tweezb")
    if rose and abs(h[i] - h[p]) <= tol and up(p) and dn(i):
        out.append("tweezt")
    a, b = n - 3, n - 2
    if body[a] >= avg_body and dn(a) and body[b] <= 0.5 * body[a] and max(o[b], c[b]) < c[a] + 0.5 * body[a] and up(i) and body[i] >= avg_body and c[i] > (o[a] + c[a]) / 2 and c[a] < c[-8] * 0.99:
        out.append("mstar")
    if body[a] >= avg_body and up(a) and body[b] <= 0.5 * body[a] and min(o[b], c[b]) > c[a] - 0.5 * body[a] and dn(i) and body[i] >= avg_body and c[i] < (o[a] + c[a]) / 2 and c[a] > c[-8] * 1.01:
        out.append("estar")
    if all(up(k) and body[k] >= 0.8 * avg_body for k in (n - 3, n - 2, n - 1)) and c[-3] < c[-2] < c[-1] and o[-2] > o[-3] and o[-1] > o[-2]:
        out.append("soldiers")
    if all(dn(k) and body[k] >= 0.8 * avg_body for k in (n - 3, n - 2, n - 1)) and c[-3] > c[-2] > c[-1] and o[-2] < o[-3] and o[-1] < o[-2]:
        out.append("crows")
    r0 = rng[i]
    if body[i] <= 0.1 * r0 and lo_sh >= 0.65 * r0 and up_sh <= 0.1 * r0 and fell:
        out.append("dragon")
    if body[i] <= 0.1 * r0 and up_sh >= 0.65 * r0 and lo_sh <= 0.1 * r0 and rose:
        out.append("gravest")
    if 0.1 * r0 < body[i] <= 0.3 * r0 and lo_sh >= 0.25 * r0 and up_sh >= 0.25 * r0:
        out.append("spin")
    if h[i] < h[p] and l[i] > l[p]:
        out.append("inside")
    if rng[i] < min(rng[n - 4:n - 1]):
        out.append("nr4")
    if o[i] > h[p] * 1.005:
        out.append("gapup")
    if o[i] < l[p] * 0.995:
        out.append("gapdn")
    if "doji" in out and any(k in out for k in ("hammer", "invham", "hang", "shoot", "dragon", "gravest")):
        out.remove("doji")
    return out


# ------------------------------------------------------------------ trade lists

SWING_SHOW = 45
DAY_SHOW = 45
BULL_SWING = ("dbot", "tbot", "ihns", "rbot", "fwedge", "cup", "asc", "bflag", "bpen", "stairu", "sym", "rect")


def trade_ideas(c, v, fr, pat, cds, liquid, dv):
    """Swing and day-trade reading of one stock from daily data.

    c, v: close and volume series. fr: the readiness frame. pat: best chart pattern dict or None. cds: candlestick keys.
    Returns dict(swing=None|dict(score, why, stop, tgt, rr), day=None|dict(score, lean, why, mv, rv, adm)).
    Each `why` entry is [code, text] so the page can show which pattern or indicator triggered it.
    """
    out = dict(swing=None, day=None)
    if not liquid or len(c) < 60:
        return out
    cl = c.to_numpy(float)
    price = float(cl[-1])
    ret = np.diff(cl[-15:]) / cl[-15:-1]
    adm = float(np.mean(np.abs(ret)))                       # average daily move, last 14 days
    mv = float(cl[-1] / cl[-2] - 1)
    vv = v.to_numpy(float)
    avgv = float(np.mean(vv[-21:-1])) if len(vv) > 21 else 0.0
    rv = float(vv[-1] / avgv) if avgv > 0 else 1.0           # today's volume against the 20-day average
    x = fr.iloc[-1]
    s20, s50, rsi_, gap = float(x["s20"]), float(x["s50"]), float(x["rsi"]), float(x["gap"])
    hist = fr["hist"].to_numpy(float)
    bull_c = [k for k in cds if CANDLES[k][1] == "u" and k != "gapup"]
    bear_c = [k for k in cds if CANDLES[k][1] == "d"]

    # ---- swing trade: a few days to a few weeks
    why, pts, trigger = [], 0.0, False
    uptrend = s20 > s50 and price > s50
    if pat and pat["bias"] == "u" and pat["key"] in BULL_SWING and pat["trig"]:
        near = pat["state"] == "c" or (pat["trig"] / price - 1) <= 0.04
        if near and price >= pat["stop"]:
            pts += 30 * (0.6 + 0.4 * pat["conf"])
            trigger = True
            why.append(["pat", "%s %s, level to clear $%.2f" % (pat["name"], "just confirmed" if pat["state"] == "c" else "forming", pat["trig"])])
    if uptrend:
        pts += 15
        why.append(["trend", "20-day average above the 50-day, price above both"])
        if abs(price / s20 - 1) <= 0.03 and 40 <= rsi_ <= 62:
            pts += 20
            trigger = True
            why.append(["pull", "pullback to the rising 20-day average, RSI %d" % round(rsi_)])
    if gap < 0 and rv >= 1.5 and price / s20 - 1 < 0.10:
        pts += 25
        trigger = True
        why.append(["brk", "closed above its 20-day high on %.1fx normal volume" % rv])
    if len(hist) >= 4 and hist[-1] > 0 >= min(hist[-4:-1]):
        pts += 10
        trigger = True
        why.append(["macd", "MACD turned up in the last 3 days"])
    if bull_c:
        pts += 10
        trigger = True
        why.append(["cdl", "candlestick: " + ", ".join(CANDLES[k][0] for k in bull_c)])
    if 40 <= rsi_ <= 70:
        pts += 5
    if trigger and pts >= SWING_SHOW and rsi_ <= 75 and price > s50 * 0.97 and not bear_c:
        risk = min(0.12, max(0.03, 2.5 * adm))
        stop = price * (1 - risk)
        if pat and pat["bias"] == "u" and pat["stop"] and pat["stop"] < price:
            stop = max(stop, pat["stop"])
        tgt = pat["tgt"] if pat and pat["bias"] == "u" and pat["tgt"] > price else price * (1 + 2 * risk)
        rr = (tgt - price) / max(price - stop, 0.01 * price)
        out["swing"] = dict(score=min(100.0, pts), why=why, stop=float(stop), tgt=float(tgt), rr=float(min(rr, 9.0)))

    # ---- day trade: a watch list for the next session (daily data cannot see intraday moves)
    if dv >= 10_000_000 and adm >= 0.025:
        dw, dp = [], 0.0
        a = min(1.0, (rv - 1.0) / 2.0)
        if rv >= 1.5:
            dp += 30 * a
            dw.append(["vol", "volume %.1fx its 20-day average" % rv])
        if abs(mv) >= 0.03:
            dp += min(20.0, 20 * abs(mv) / 0.06)
            dw.append(["move", "moved %+.1f%% today" % (mv * 100)])
        dp += min(20.0, 20 * (adm - 0.025) / 0.035 + 10)
        dw.append(["adm", "usually moves %.1f%% a day (room to trade)" % (adm * 100)])
        if abs(gap) <= 0.02:
            dp += 15
            dw.append(["lvl", "%s its 20-day high (a decision level)" % ("just cleared" if gap < 0 else "within 2% of")])
        dcd = [k for k in cds if k not in ("nr4", "inside")]
        if dcd:
            dp += 10
            dw.append(["cdl", "candlestick: " + ", ".join(CANDLES[k][0] for k in dcd)])
        if dv >= 50_000_000:
            dp += 5
            dw.append(["liq", "very liquid ($%dM traded a day)" % round(dv / 1e6)])
        lean = "up" if mv > 0 and price > s20 else "down" if mv < 0 and price < s20 else "either"
        if dp >= DAY_SHOW and rv >= 1.2:
            out["day"] = dict(score=min(100.0, dp), lean=lean, why=dw, mv=mv, rv=rv, adm=adm)
    return out


# ------------------------------------------------------------------ momentum oscillators
# key -> (name, bias, group, plain-English meaning). Computed from closing prices only.
OSC = {
    "rsi_x": ("RSI climbing out of oversold", "u", "turn", "RSI fell under 30 in the last 5 days and has now moved back above it. Sellers may be running out of steam."),
    "rsi_50": ("RSI crossed above 50", "u", "turn", "RSI moved above 50 in the last 3 days. Recent gains now outweigh recent losses."),
    "macd_up": ("MACD turned up", "u", "turn", "The MACD histogram turned positive in the last 3 days: the fast average moved above the slow one's signal line."),
    "macd_z": ("MACD line crossed above zero", "u", "turn", "The MACD line itself moved above zero in the last 3 days, which means the 12-day average is now above the 26-day average."),
    "st_up": ("Stochastic turned up from low", "u", "turn", "The fast stochastic line crossed above its 3-day average while still under 50. It compares today's close to the 14-day range."),
    "cci_up": ("CCI climbing out of oversold", "u", "turn", "CCI was below -100 and has crossed back above it in the last 3 days."),
    "roc_up": ("Rate of change speeding up", "u", "turn", "The 12-day price change is positive and larger than it was 5 days ago."),
    "rsi_os": ("RSI oversold (under 30)", "u", "zone", "RSI is under 30. Price fell fast and can bounce, or keep falling."),
    "st_os": ("Stochastic oversold (under 20)", "u", "zone", "Price is near the bottom of its 14-day range."),
    "cci_os": ("CCI oversold (under -100)", "u", "zone", "Price is far below its 20-day average, measured in typical-move units."),
    "rsi_ob": ("RSI overbought (over 70)", "d", "zone", "RSI is over 70. Price rose fast and can pause, or keep running."),
    "st_ob": ("Stochastic overbought (over 80)", "d", "zone", "Price is near the top of its 14-day range."),
    "cci_ob": ("CCI overbought (over 100)", "d", "zone", "Price is far above its 20-day average, measured in typical-move units."),
    "macd_dn": ("MACD turned down", "d", "cool", "The MACD histogram turned negative in the last 3 days: upward momentum is fading."),
    "st_dn": ("Stochastic turned down from high", "d", "cool", "The fast stochastic line crossed below its 3-day average while above 50."),
    "roc_dn": ("Rate of change slowing", "d", "cool", "The 12-day price change is negative and lower than it was 5 days ago."),
}


def oscillators(c):
    """Keys of the momentum oscillator signals active on the latest day. c: closing prices (Series)."""
    import pandas as pd
    c = pd.Series(np.asarray(c, float))
    if len(c) < 60:
        return []
    out = []
    d = c.diff()
    up = d.clip(lower=0).ewm(alpha=1 / 14, adjust=False).mean()
    dn = (-d.clip(upper=0)).ewm(alpha=1 / 14, adjust=False).mean()
    rsi = 100 - 100 / (1 + up / dn.replace(0, np.nan))
    ema = lambda s, n: s.ewm(span=n, adjust=False).mean()
    macd = ema(c, 12) - ema(c, 26)
    hist = macd - ema(macd, 9)
    lo, hi = c.rolling(14).min(), c.rolling(14).max()
    k = 100 * (c - lo) / (hi - lo).replace(0, np.nan)
    dd = k.rolling(3).mean()
    tp = c
    cci = (tp - tp.rolling(20).mean()) / (0.015 * tp.rolling(20).apply(lambda x: np.abs(x - x.mean()).mean(), raw=True))
    roc = c / c.shift(12) - 1
    r, k0, d0, cc, rc = rsi.iloc[-1], k.iloc[-1], dd.iloc[-1], cci.iloc[-1], roc.iloc[-1]
    if r != r:
        return []
    if rsi.iloc[-6:-1].min() < 30 <= r:
        out.append("rsi_x")
    if r > 50 and rsi.iloc[-4:-1].min() <= 50:
        out.append("rsi_50")
    h3 = hist.iloc[-4:]
    if h3.iloc[-1] > 0 and h3.iloc[:-1].min() <= 0:
        out.append("macd_up")
    if h3.iloc[-1] < 0 and h3.iloc[:-1].max() >= 0:
        out.append("macd_dn")
    if macd.iloc[-1] > 0 and macd.iloc[-4:-1].min() <= 0:
        out.append("macd_z")
    if k0 == k0 and d0 == d0:
        if k0 < 50 and k.iloc[-1] > dd.iloc[-1] and (k.iloc[-3:-1] <= dd.iloc[-3:-1]).any():
            out.append("st_up")
        if k0 > 50 and k.iloc[-1] < dd.iloc[-1] and (k.iloc[-3:-1] >= dd.iloc[-3:-1]).any():
            out.append("st_dn")
        if k0 < 20:
            out.append("st_os")
        if k0 > 80:
            out.append("st_ob")
    if cc == cc:
        if cci.iloc[-4:-1].min() < -100 <= cc:
            out.append("cci_up")
        if cc < -100:
            out.append("cci_os")
        if cc > 100:
            out.append("cci_ob")
    if r < 30:
        out.append("rsi_os")
    if r > 70:
        out.append("rsi_ob")
    if rc == rc and roc.iloc[-6] == roc.iloc[-6]:
        if rc > 0 and rc > roc.iloc[-6]:
            out.append("roc_up")
        if rc < 0 and rc < roc.iloc[-6]:
            out.append("roc_dn")
    return out


def signal_history(items, step=5, back=300, hor=21):
    """Run the oscillator and candlestick checks on past days and see how often price reached a target afterwards.

    items: list of (closes ndarray, ohl dict of full-length o/h/l arrays or None). The target is the 'measured move':
    one recent-range height (20-day high minus 20-day low) above the 20-day high or today's price, whichever is higher
    (below, for bearish signals). Returns dict(osc, cdl, all_u, all_d) of {n, reach, near, moved, tg}.
    """
    rec = {"osc": {}, "cdl": {}}
    allu, alld = [], []
    for c, ohl in items:
        c = np.asarray(c, float)
        n = len(c)
        for t in range(max(60, n - back), n - hor - 1, step):
            w = c[t - 20:t]
            hi, lo = w.max(), w.min()
            if hi <= lo:
                continue
            fut = c[t + 1:t + hor + 1]
            c0 = c[t]
            up_t, dn_t = max(hi, c0) + (hi - lo), min(lo, c0) - (hi - lo)
            fu = (fut.max() - c0) / (up_t - c0) if up_t > c0 * 1.005 else None
            fd = (c0 - fut.min()) / (c0 - dn_t) if dn_t < c0 * 0.995 and dn_t > 0 else None
            end = c[t + hor] / c0 - 1
            if fu is not None:
                allu.append((fu, end, up_t / c0 - 1))
            if fd is not None:
                alld.append((fd, end, dn_t / c0 - 1))
            keys = [("osc", k) for k in oscillators(c[:t + 1][-120:])]
            if ohl is not None:
                L = len(ohl["o"])
                s = t + 1 - (n - L)
                if s >= 22:
                    keys += [("cdl", k) for k in candles(ohl["o"][s - 22:s], ohl["h"][s - 22:s], ohl["l"][s - 22:s], c[t - 21:t + 1])]
            for grp, k in keys:
                bias = (OSC[k][1] if grp == "osc" else CANDLES[k][1]) if (k in OSC or k in CANDLES) else "e"
                if bias == "e":
                    bias = "u"
                m = fu if bias == "u" else fd
                if m is None:
                    continue
                rec[grp].setdefault(k, []).append((bias, m, end, (up_t / c0 - 1) if bias == "u" else (dn_t / c0 - 1)))

    def summ(v, bias):
        a = np.array([x[-3:] for x in v], float)
        return dict(n=int(len(a)), bias=bias, reach=float((a[:, 0] >= 1).mean()), near=float(((a[:, 0] >= 0.8) & (a[:, 0] < 1)).mean()),
                    moved=float((a[:, 1] > 0).mean() if bias == "u" else (a[:, 1] < 0).mean()), tg=float(np.median(np.abs(a[:, 2]))))
    out = {"osc": {}, "cdl": {}}
    for grp in ("osc", "cdl"):
        for k, v in rec[grp].items():
            out[grp][k] = summ(v, v[0][0])
    if allu:
        out["all_u"] = summ([("u",) + x for x in allu], "u")
    if alld:
        out["all_d"] = summ([("d",) + x for x in alld], "d")
    return out
