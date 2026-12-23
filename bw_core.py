"""Breakout Watch scoring engine.

Everything here works on real price history you hand it (pandas Series, oldest
first). Nothing in this file downloads data or invents numbers.

Two things are calculated:

1. analyze():  six common chart indicators -> an up / down outlook with a plain
   English explanation of each one (used for the detail cards).
2. readiness_frame():  a 0-100 "breakout readiness" score built from visible,
   fixed point rules (used to rank stocks and as the calculator).

history_frame() and calibration() replay both on past days so the page can show
what actually happened after each kind of signal.
"""
import numpy as np
import pandas as pd

VERSION = "3.2.0"
LIQ_PRICE = 5.0           # "liquid" = price at least this...
LIQ_DOLLAR_VOL = 2_000_000  # ...and average daily dollars traded at least this
TARGET_DAYS = 20          # how long a target is given to be reached
WINDOW = 260      # trading days of history the detailed reading looks at
HORIZON = 10      # trading days ahead used for the history check
MIN_DAYS = 60

READINESS_PARTS = [
    ("Closeness to the 20-day high", 30),
    ("Quiet price squeeze", 20),
    ("Trend", 20),
    ("Volume building", 10),
    ("Momentum: RSI", 10),
    ("Momentum: MACD", 10),
]


# ----------------------------------------------------------------- basics


def ema(s, n):
    return s.ewm(span=n, adjust=False).mean()


def rsi_series(c, n=14):
    d = c.diff()
    up = d.clip(lower=0)
    dn = (-d).clip(lower=0)
    au = up.ewm(alpha=1.0 / n, adjust=False, min_periods=n).mean()
    ad = dn.ewm(alpha=1.0 / n, adjust=False, min_periods=n).mean()
    with np.errstate(divide="ignore", invalid="ignore"):
        rs = au / ad
        out = 100 - 100 / (1 + rs)
    return out


def _clean(close, volume):
    c = pd.Series(close).astype(float).reset_index(drop=True)
    v = None
    if volume is not None:
        v = pd.Series(volume).astype(float).reset_index(drop=True)
        if len(v) != len(c):
            v = None
    return c, v


# ---------------------------------------------------- six-indicator outlook


def analyze(close, volume=None):
    """Six indicators -> outlook, breakout flag and plain-English cards."""
    close, v = _clean(close, volume)
    if len(close) < MIN_DAYS:
        raise ValueError("Only %d days of prices. At least %d are needed." % (len(close), MIN_DAYS))
    n = len(close)
    i = n - 1
    c = float(close.iloc[i])
    s20 = close.rolling(20).mean()
    s50 = close.rolling(50).mean()
    macd = ema(close, 12) - ema(close, 26)
    hist = float((macd - ema(macd, 9)).iloc[i])
    r = float(rsi_series(close).iloc[i])
    prior = close.iloc[i - 20:i]
    hi, lo = float(prior.max()), float(prior.min())
    hi20 = close.shift(1).rolling(20).max()

    has_vol = False
    vr = None
    if v is not None and (v.iloc[i - 22:i + 1] > 0).all():
        has_vol = True
        vr = float(v.iloc[i - 2:i + 1].mean() / v.iloc[i - 22:i - 2].mean())
    move3 = c / float(close.iloc[i - 3]) - 1

    bw_all = 4 * close.rolling(20).std(ddof=0) / s20
    bws = bw_all.iloc[max(19, i - 99):i + 1].to_numpy()
    rank = float((bws <= bws[-1]).sum()) / len(bws)
    squeeze = rank <= 0.2

    sigs = []

    def add(name, value, tone, pts, what, now):
        sigs.append(dict(name=name, value=value, tone=tone, pts=pts, what=what, now=now))

    a20, a50 = float(s20.iloc[i]), float(s50.iloc[i])
    if a20 > a50 and c > a50:
        t, tp = "up", 1
        now = "The 20-day average is above the 50-day average and price is above the 50-day line. That is an uptrend."
    elif a20 < a50 and c < a50:
        t, tp = "down", -1
        now = "The 20-day average is below the 50-day average and price is below the 50-day line. That is a downtrend."
    else:
        t, tp = "neutral", 0
        now = "The averages and price disagree with each other, so there is no clear trend."
    add("Trend: 20-day vs 50-day average", "20-day %.2f / 50-day %.2f" % (a20, a50), t, tp,
        "A moving average is the average closing price over the last N days. It smooths out daily noise so the direction is easier to see. When the short average (20 days) is above the long one (50 days) and price sits above both, buyers have been in control.",
        now)

    if r >= 70:
        rt, rp = "neutral", 0
        rn = "RSI is above 70. Buyers have pushed price up fast, which can mean the move is stretched and may pause. This adds no points, only a caution."
    elif r >= 50:
        rt, rp = "up", 1
        rn = "RSI is between 50 and 70. Recent gains outweigh recent losses without being stretched. That is healthy upward momentum."
    elif r > 30:
        rt, rp = "down", -1
        rn = "RSI is between 30 and 50. Recent losses outweigh recent gains, so momentum leans down."
    else:
        rt, rp = "neutral", 0
        rn = "RSI is below 30. Sellers have pushed price down fast, which can mean it is oversold and may bounce. This adds no points, only a caution."
    add("Momentum: RSI (14 days)", "RSI %.0f" % r, rt, rp,
        "The Relative Strength Index scores recent price moves from 0 to 100. It compares the size of up days to down days over the last 14 days. Above 70 is often called overbought and below 30 oversold.",
        rn)

    mp = 1 if hist > 0 else -1 if hist < 0 else 0
    add("Momentum shift: MACD", "Histogram %+.2f" % hist, {1: "up", -1: "down", 0: "neutral"}[mp], mp,
        "MACD subtracts a slow average of price (26 days) from a fast one (12 days), then compares that line to its own 9-day average. The gap between them is the histogram. Positive means momentum is building upward, negative means it is building downward.",
        {1: "The MACD line is above its signal line, so upward momentum is growing.",
         -1: "The MACD line is below its signal line, so downward momentum is growing.",
         0: "The MACD line and its signal line are level."}[mp])

    if c > hi:
        state, bt, bp = "above", "up", 1
        bn = "Today closed at %.2f, above the highest close of the previous 20 days (%.2f). Price has moved out of its recent range, which is what a breakout is." % (c, hi)
    elif c < lo:
        state, bt, bp = "below", "down", -1
        bn = "Today closed at %.2f, below the lowest close of the previous 20 days (%.2f). Price has dropped out of its recent range, which is a breakdown." % (c, lo)
    else:
        state, bt, bp = "inside", "neutral", 0
        bn = "Price is inside its 20-day range of %.2f to %.2f, about %.1f%% below the top of that range." % (lo, hi, (hi - c) / hi * 100)
    add("Breakout: 20-day high and low", "High %.2f / low %.2f" % (hi, lo), bt, bp,
        "Traders draw a line at the highest recent price (resistance) and the lowest (support). A close above the high suggests buyers overpowered sellers who had been holding price back. A close below the low suggests the opposite.",
        bn)

    vt, vp = "neutral", 0
    if not has_vol:
        vn = "No volume was available, so this check was skipped."
    elif vr >= 1.5:
        vp = 1 if move3 > 0 else -1 if move3 < 0 else 0
        vt = {1: "up", -1: "down", 0: "neutral"}[vp]
        vn = "Volume over the last 3 days is %.1f times its normal level and price moved %s %.1f%%. Heavy volume means many traders agree with the move." % (vr, "up" if move3 > 0 else "down", abs(move3 * 100))
    else:
        vn = "Volume over the last 3 days is %.1f times its normal level. That is not unusual, so it neither confirms nor questions the recent move." % vr
    add("Volume confirmation", ("%.1fx normal" % vr) if has_vol else "n/a", vt, vp,
        "Volume is how many shares traded. A price move on much more volume than usual is more believable than the same move on thin volume, because more traders took part. The check compares the last 3 days to the 20 days before them.",
        vn)

    add("Squeeze: Bollinger band width", "Tighter than %d%% of recent days" % round((1 - rank) * 100), "neutral", 0,
        "Bollinger Bands wrap a 20-day average with a band two standard deviations either side. When the bands narrow, price has been unusually quiet. Quiet periods tend to be followed by larger moves, but the squeeze does not say which direction. This adds no points; it only flags a stock to watch.",
        ("The bands are in the tightest fifth of the last %d days. Price is coiled, and a larger move may be coming." % len(bws)
         if squeeze else "The bands are not unusually tight, so there is no squeeze right now."))

    score = sum(s["pts"] for s in sigs)
    outlook = ("up", "Leaning up") if score >= 3 else ("down", "Leaning down") if score <= -3 else ("mixed", "Mixed")

    gap = (hi - c) / hi
    flag = None
    if state == "above":
        if vr is not None and vr >= 1.5:
            flag = ("up", "Breakout", "Closed above the 20-day high on heavy volume. Strongest form of the signal.")
        else:
            flag = ("watch", "Possible breakout", "Closed above the 20-day high, but volume is not confirming. Wait to see if it holds.")
    elif state == "below":
        flag = ("down", "Breakdown", "Closed below the 20-day low. Sellers are in control for now.")
    elif gap <= 0.02:
        flag = ("watch", "Near breakout", "Within %.1f%% of its 20-day high of %.2f. A close above that line would be a breakout." % (gap * 100, hi))
    elif squeeze and gap <= 0.06:
        flag = ("watch", "Coiling", "Price has gone quiet and sits %.1f%% below its 20-day high. Watch for a move out of the range." % (gap * 100))

    return dict(close=close, s20=s20, s50=s50, hi20=hi20, sigs=sigs, score=score, outlook=outlook,
                flag=flag, last=c, chg20=c / float(close.iloc[i - 20]) - 1, vr=vr, state=state)


# ------------------------------------------------- breakout readiness (0-100)


def readiness_frame(close, volume=None):
    """Per-day breakout readiness. Every column is derived from real prices.

    Points (total 100):
      30  closeness to the highest close of the previous 20 days
      20  squeeze: how quiet price has been compared with the last 100 days
      20  trend: 20-day average above 50-day average, price above both
      10  volume: last 5 days vs the 20 days before them
      10  RSI between 50 and 70 (healthy momentum, not stretched)
      10  MACD histogram above zero
    """
    c, v = _clean(close, volume)
    s20 = c.rolling(20).mean()
    s50 = c.rolling(50).mean()
    hi = c.shift(1).rolling(20).max()
    lo = c.shift(1).rolling(20).min()
    gap = (hi - c) / hi
    bw = 4 * c.rolling(20).std(ddof=0) / s20
    rank = bw.rolling(100, min_periods=100).apply(lambda x: (x <= x[-1]).mean(), raw=True)
    macd = ema(c, 12) - ema(c, 26)
    hist = macd - ema(macd, 9)
    r = rsi_series(c)
    if v is not None:
        ok = (v > 0).astype(float).rolling(25).min() == 1.0
        vr5 = (v.rolling(5).mean() / v.shift(5).rolling(20).mean()).where(ok)
        vr3 = (v.rolling(3).mean() / v.shift(3).rolling(20).mean()).where(ok)
    else:
        vr5 = pd.Series(np.nan, index=c.index)
        vr3 = pd.Series(np.nan, index=c.index)

    p_prox = 30 * np.clip(1 - gap / 0.08, 0, 1)
    p_sq = 20 * (1 - rank)
    trend_full = (s20 > s50) & (c > s50)
    trend_half = ((s20 > s50) | (c > s50)) & ~trend_full
    p_trend = pd.Series(np.where(trend_full, 20.0, np.where(trend_half, 10.0, 0.0)), index=c.index)
    p_vol = (10 * np.clip((vr5 - 0.9) / 0.5, 0, 1)).fillna(0.0)
    p_rsi = pd.Series(np.where((r >= 50) & (r <= 70), 10.0,
                               np.where(((r >= 40) & (r < 50)) | ((r > 70) & (r <= 80)), 5.0, 0.0)), index=c.index)
    p_macd = pd.Series(np.where(hist > 0, 10.0, 0.0), index=c.index)
    score = p_prox + p_sq + p_trend + p_vol + p_rsi + p_macd

    move3 = c / c.shift(3) - 1
    o_trend = pd.Series(np.where((s20 > s50) & (c > s50), 1, np.where((s20 < s50) & (c < s50), -1, 0)), index=c.index)
    o_rsi = pd.Series(np.where(r >= 70, 0, np.where(r >= 50, 1, np.where(r > 30, -1, 0))), index=c.index)
    o_macd = pd.Series(np.sign(hist).fillna(0).astype(int), index=c.index)
    o_brk = pd.Series(np.where(c > hi, 1, np.where(c < lo, -1, 0)), index=c.index)
    o_vol = pd.Series(np.where(vr3 >= 1.5, np.sign(move3).fillna(0), 0), index=c.index).astype(int)
    outlook = o_trend + o_rsi + o_macd + o_brk + o_vol

    return pd.DataFrame(dict(close=c, hi=hi, lo=lo, gap=gap, rank=rank, s20=s20, s50=s50, vr5=vr5, rsi=r, hist=hist,
                             p_prox=p_prox, p_sq=p_sq, p_trend=p_trend, p_vol=p_vol, p_rsi=p_rsi, p_macd=p_macd,
                             score=score, outlook=outlook,
                             o_trend=o_trend, o_rsi=o_rsi, o_macd=o_macd, o_brk=o_brk, o_vol=o_vol))


def readiness_now(frame):
    """Today's readiness with plain-English reasons for each point rule."""
    row = frame.iloc[-1]
    gap, hi, rank = float(row["gap"]), float(row["hi"]), float(row["rank"])
    vr5, r, h = row["vr5"], float(row["rsi"]), float(row["hist"])
    state = "above" if gap < 0 else "inside"
    parts = []
    if gap <= 0:
        why = "Price already closed above its 20-day high of %.2f, so all 30 points are earned. This stock has already broken out." % hi
        val = "%.1f%% above the 20-day high" % (-gap * 100)
    else:
        why = ("Price is %.1f%% below its 20-day high of %.2f. At or above the high earns all 30 points. The points shrink as the gap grows and reach zero at 8%% below." % (gap * 100, hi))
        val = "%.1f%% below the 20-day high" % (gap * 100)
    parts.append(dict(name=READINESS_PARTS[0][0], pts=float(row["p_prox"]), max=30, value=val, why=why))
    parts.append(dict(name=READINESS_PARTS[1][0], pts=float(row["p_sq"]), max=20,
                      value="Tighter than %d%% of the last 100 days" % round((1 - rank) * 100),
                      why="When price swings narrow, a bigger move often follows. The quieter it has been compared with the last 100 days, the more of the 20 points it earns."))
    pt = float(row["p_trend"])
    parts.append(dict(name=READINESS_PARTS[2][0], pts=pt, max=20,
                      value={20.0: "Uptrend", 10.0: "Mixed trend", 0.0: "No uptrend"}[pt],
                      why={20.0: "The 20-day average is above the 50-day average and price is above both. Full 20 points.",
                           10.0: "Only one of the two uptrend tests passes (20-day above 50-day, or price above the 50-day). Half the points.",
                           0.0: "Neither uptrend test passes, so no points."}[pt]))
    if np.isnan(vr5):
        parts.append(dict(name=READINESS_PARTS[3][0], pts=0.0, max=10, value="No volume data",
                          why="Volume was not available for this stock, so this part scores zero."))
    else:
        parts.append(dict(name=READINESS_PARTS[3][0], pts=float(row["p_vol"]), max=10, value="%.1fx normal volume" % vr5,
                          why="The last 5 days traded %.1f times the normal amount. Normal or lower earns nothing, and 1.4 times or more earns all 10 points." % vr5))
    pr = float(row["p_rsi"])
    parts.append(dict(name=READINESS_PARTS[4][0], pts=pr, max=10, value="RSI %.0f" % r,
                      why={10.0: "RSI is between 50 and 70, which is steady upward momentum without being stretched. Full 10 points.",
                           5.0: "RSI is close to that sweet spot (40 to 50, or 70 to 80). Half the points.",
                           0.0: "RSI is outside the zone where breakouts tend to start, so no points."}[pr]))
    pm = float(row["p_macd"])
    parts.append(dict(name=READINESS_PARTS[5][0], pts=pm, max=10, value="Histogram %+.2f" % h,
                      why="MACD above its signal line means upward momentum is growing. 10 points if so, otherwise none."))
    return dict(score=float(row["score"]), state=state, parts=parts, gap=gap, rank=rank, hi=hi,
                vr5=None if np.isnan(vr5) else float(vr5), rsi=r, hist=h, trend=pt, outlook_score=int(row["outlook"]),
                o=[int(row[k]) for k in ("o_trend", "o_rsi", "o_macd", "o_brk", "o_vol")])


# ------------------------------------------------ buy-side / sell-side signals by time horizon

HORIZONS = ["week", "month", "year", "long"]
HZ_CHECKS = {k: 5 for k in HORIZONS}
BUY_AT, SELL_AT = 3, -3     # total of five checks at or above / at or below these


def signal_frame(frame):
    """Per-day checks for four time horizons, each +1, 0 or -1 (NaN = not enough history).

    week   price vs 20-day average, MACD, RSI zone, 5-day move, break of the 20-day range
    month  20/50-day trend, 20-day move, breakout readiness, volume on up/down days, MACD+RSI agree
    year   price vs 200-day average, 50 vs 200, 12-month move, distance from 52-week high, 200-day slope
    long   2-year move, share of the last year above the 200-day, price vs 400-day average,
           drop from the high, 200-day slope over 6 months
    """
    c = frame["close"]
    s20, s50, hi, lo = frame["s20"], frame["s50"], frame["hi"], frame["lo"]
    hist, r, vr5, score = frame["hist"], frame["rsi"], frame["vr5"], frame["score"]
    s200 = c.rolling(200, min_periods=200).mean()
    s400 = c.rolling(400, min_periods=400).mean()
    share = (c > s200).astype(float).where(s200.notna()).rolling(252, min_periods=200).mean()
    ret5, ret21 = c.pct_change(5), c.pct_change(21)
    ret252, ret480 = c.pct_change(252), c.pct_change(480)
    hi252 = c.rolling(252, min_periods=200).max()
    hiall = c.rolling(500, min_periods=300).max()
    slope60, slope120 = s200 - s200.shift(60), s200 - s200.shift(120)

    def chk(valid, pos, neg):
        out = pd.Series(0.0, index=c.index)
        out[pos.fillna(False).astype(bool)] = 1.0
        out[neg.fillna(False).astype(bool)] = -1.0
        out[~valid.fillna(False).astype(bool)] = np.nan
        return out
    heavy = vr5 >= 1.3
    cols = {
        "w1": chk(s20.notna(), c > s20, c < s20),
        "w2": chk(hist.notna(), hist > 0, hist < 0),
        "w3": chk(r.notna(), (r >= 50) & (r <= 70), (r < 40) | (r > 80)),
        "w4": chk(ret5.notna(), ret5 > 0.02, ret5 < -0.02),
        "w5": chk(hi.notna(), c > hi, c < lo),
        "m1": chk(s50.notna(), (s20 > s50) & (c > s50), (s20 < s50) & (c < s50)),
        "m2": chk(ret21.notna(), ret21 > 0.05, ret21 < -0.05),
        "m3": chk(score.notna(), score >= 65, score <= 25),
        "m4": chk(vr5.notna() & ret5.notna(), heavy & (ret5 > 0), heavy & (ret5 < 0)),
        "m5": chk(hist.notna() & r.notna(), (hist > 0) & (r > 50), (hist < 0) & (r < 50)),
        "y1": chk(s200.notna(), c > s200, c < s200),
        "y2": chk(s200.notna() & s50.notna(), s50 > s200, s50 < s200),
        "y3": chk(ret252.notna(), ret252 > 0.10, ret252 < -0.10),
        "y4": chk(hi252.notna(), c >= hi252 * 0.9, c < hi252 * 0.7),
        "y5": chk(slope60.notna(), slope60 > 0, slope60 < 0),
        "l1": chk(ret480.notna(), ret480 > 0.20, ret480 < -0.20),
        "l2": chk(share.notna(), share >= 0.7, share <= 0.3),
        "l3": chk(s400.notna(), c > s400, c < s400),
        "l4": chk(hiall.notna(), c >= hiall * 0.85, c < hiall * 0.6),
        "l5": chk(slope120.notna(), slope120 > 0, slope120 < 0),
    }
    return pd.DataFrame(cols)


def signals_now(sig):
    """Last day's checks as four lists of five (None where there was not enough history)."""
    row = sig.iloc[-1]
    return [[(None if row[k + str(i)] != row[k + str(i)] else int(row[k + str(i)])) for i in range(1, 6)] for k in "wmyl"]


def horizon_total(checks):
    """Sum of the checks that could be calculated, or None if fewer than four could."""
    got = [x for x in checks if x is not None]
    return sum(got) if len(got) >= 4 else None


def horizon_history(frame, sig):
    """Week and month totals for every past day, with the move that followed (5 and 21 trading days)."""
    c = frame["close"]
    w = sig[["w1", "w2", "w3", "w4", "w5"]]
    m = sig[["m1", "m2", "m3", "m4", "m5"]]
    out = pd.DataFrame(dict(w=w.sum(axis=1, min_count=4).where(w.notna().sum(axis=1) >= 4),
                            m=m.sum(axis=1, min_count=4).where(m.notna().sum(axis=1) >= 4),
                            f5=c.shift(-5) / c - 1, f21=c.shift(-21) / c - 1))
    return out.astype("float32")


def horizon_calibration(frames):
    """What followed buy-side days, sell-side days and all days (week = next 5 days, month = next 21)."""
    if not frames:
        return None
    df = pd.concat(frames, ignore_index=True)
    res = {}
    for key, tot, fwd, days in (("week", "w", "f5", 5), ("month", "m", "f21", 21)):
        d = df.dropna(subset=[tot, fwd])

        def stats(g):
            return dict(n=int(len(g)), mean=float(g[fwd].mean()) if len(g) else None,
                        up=float((g[fwd] > 0).mean()) if len(g) else None)
        res[key] = dict(days=days, buy=stats(d[d[tot] >= BUY_AT]), sell=stats(d[d[tot] <= SELL_AT]),
                        mid=stats(d[(d[tot] > SELL_AT) & (d[tot] < BUY_AT)]), all=stats(d))
    return res


# ----------------------------------------------------- how high could it go


def levels(close, volume=None):
    """Chart-based levels for the 'how high' part of the page. All from real prices.

    Measured move: traders measure the height of the recent 20-day range and
    project it upward from the top of the range. target = H + (H - L), where H
    and L are the highest and lowest closes of the previous 20 days.
    """
    c, v = _clean(close, volume)
    last = float(c.iloc[-1])
    prior = c.iloc[-21:-1]
    hi, lo = float(prior.max()), float(prior.min())
    target = hi + (hi - lo)
    lr = np.log(c).diff().iloc[-60:]
    swing = float(lr.std(ddof=0) * np.sqrt(10)) if len(lr.dropna()) >= 30 else None
    dv = None
    if v is not None and len(v) >= 20:
        dv = float((c.iloc[-20:] * v.iloc[-20:]).mean())
    yr = c.iloc[-252:]
    return dict(last=last, hi=hi, lo=lo, height=hi - lo, target=target, target_pct=target / last - 1,
                swing=swing, dv=dv, from_high52=last / float(yr.max()) - 1, from_low52=last / float(yr.min()) - 1)


def is_liquid(price, dv):
    return price is not None and dv is not None and price >= LIQ_PRICE and dv >= LIQ_DOLLAR_VOL


# --------------------------------------------------- history check (backtest)


def history_frame(frame, horizon=HORIZON):
    """For every past day: readiness, whether price later broke out, and the later move."""
    c = frame["close"]
    fmax = c[::-1].rolling(horizon, min_periods=horizon).max()[::-1].shift(-1)   # best close in the next `horizon` days
    fmax_t = c[::-1].rolling(TARGET_DAYS, min_periods=TARGET_DAYS).max()[::-1].shift(-1)
    fwd = c.shift(-horizon) / c - 1
    target = frame["hi"] + (frame["hi"] - frame["lo"])
    thit = (fmax_t >= target).where(fmax_t.notna() & target.notna())
    out = pd.DataFrame(dict(score=frame["score"], outlook=frame["outlook"], pre=frame["gap"] >= 0,
                            event=fmax > frame["hi"], fwd=fwd, thit=thit, tpct=target / c - 1))
    return out.dropna(subset=["score", "fwd"]).assign(fmax_ok=lambda d: d.index.isin(fmax.dropna().index))


BUCKETS = [("0 to 39", 0, 40), ("40 to 59", 40, 60), ("60 to 74", 60, 75), ("75 to 100", 75, 101)]


def calibration(frames):
    """Combine every stock's past days and summarize what followed each score range."""
    frames = [f for f in frames if f is not None and len(f)]
    if not frames:
        return None
    allh = pd.concat(frames, ignore_index=True)
    pre = allh[allh["pre"] & allh["fmax_ok"]]
    if len(pre) < 200:
        return None
    def tstats(g):
        t = g["thit"].dropna()
        return dict(thit=(float(t.astype(float).mean()) if len(t) >= 30 else None), tpct=float(g["tpct"].median()))

    base = dict(n=int(len(pre)), event=float(pre["event"].mean()), **tstats(pre), mean=float(pre["fwd"].mean()),
                median=float(pre["fwd"].median()), up=float((pre["fwd"] > 0).mean()))
    buckets = []
    for name, lo, hi in BUCKETS:
        g = pre[(pre["score"] >= lo) & (pre["score"] < hi)]
        if len(g) == 0:
            buckets.append(dict(name=name, lo=lo, hi=hi, n=0))
            continue
        buckets.append(dict(name=name, lo=lo, hi=hi, n=int(len(g)), event=float(g["event"].mean()),
                            mean=float(g["fwd"].mean()), median=float(g["fwd"].median()), up=float((g["fwd"] > 0).mean()), **tstats(g)))
    outs = []
    for name, f in [("Leaning up (score +3 or more)", allh["outlook"] >= 3), ("Mixed", (allh["outlook"] > -3) & (allh["outlook"] < 3)),
                    ("Leaning down (score -3 or less)", allh["outlook"] <= -3)]:
        g = allh[f]
        if len(g) == 0:
            outs.append(dict(name=name, n=0))
            continue
        outs.append(dict(name=name, n=int(len(g)), mean=float(g["fwd"].mean()), median=float(g["fwd"].median()),
                         up=float((g["fwd"] > 0).mean())))
    allbase = dict(n=int(len(allh)), mean=float(allh["fwd"].mean()), median=float(allh["fwd"].median()), up=float((allh["fwd"] > 0).mean()))
    return dict(base=base, buckets=buckets, outlooks=outs, allbase=allbase, horizon=HORIZON, target_days=TARGET_DAYS)


def bucket_for(score, cal):
    """The history row that matches a readiness score, or None."""
    if not cal:
        return None
    for b in cal["buckets"]:
        if b["lo"] <= score < b["hi"] and b["n"] >= 50:
            return b
    return None
