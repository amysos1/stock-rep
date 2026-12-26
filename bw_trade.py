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
    "in3u": ("Three inside up", "u", 3, "Big red day, a small green day inside it, then a green day closing above the first day's open.", "A harami that was confirmed. A bottom shape."),
    "in3d": ("Three inside down", "d", 3, "Big green day, a small red day inside it, then a red day closing below the first day's open.", "A harami that was confirmed. A top shape."),
    "out3u": ("Three outside up", "u", 3, "A bullish engulfing, then another green day closing higher.", "An engulfing that was confirmed. A bottom shape."),
    "out3d": ("Three outside down", "d", 3, "A bearish engulfing, then another red day closing lower.", "An engulfing that was confirmed. A top shape."),
    "babyu": ("Bullish abandoned baby", "u", 3, "Red day, a doji that gaps below it, then a green day that gaps above the doji.", "A rare, strong bottom shape."),
    "babyd": ("Bearish abandoned baby", "d", 3, "Green day, a doji that gaps above it, then a red day that gaps below the doji.", "A rare, strong top shape."),
    "rise3": ("Rising three methods", "u", 5, "Big green day, three small days that stay inside it, then a green day closing above it.", "A pause inside an uptrend, then the trend resumes."),
    "fall3": ("Falling three methods", "d", 5, "Big red day, three small days that stay inside it, then a red day closing below it.", "A pause inside a downtrend, then the trend resumes."),
    "beltu": ("Bullish belt hold", "u", 1, "A long green day that opens at its low, after a fall.", "Buyers took over from the first minute."),
    "beltd": ("Bearish belt hold", "d", 1, "A long red day that opens at its high, after a rise.", "Sellers took over from the first minute."),
    "kickb": ("Bullish kicking", "u", 2, "A bearish marubozu, then a bullish marubozu that opens above it.", "A sudden reversal in sentiment."),
    "kicks": ("Bearish kicking", "d", 2, "A bullish marubozu, then a bearish marubozu that opens below it.", "A sudden reversal in sentiment."),
    "tristar": ("Tri-star", "e", 3, "Three doji in a row.", "Deep indecision. After a long move it can mark a turn."),
    "stick": ("Stick sandwich", "u", 3, "Red, green, red, with both red days closing at the same price, after a fall.", "A price that held twice. A possible bottom."),
    "matlow": ("Matching low", "u", 2, "Two red days closing at the same price, after a fall.", "Sellers could not push below it twice."),
    "pigeon": ("Homing pigeon", "u", 2, "A big red day, then a smaller red day inside it, after a fall.", "Selling is losing force."),
    "ldoji": ("Long-legged doji", "e", 1, "Open and close almost equal with long shadows on both sides.", "Wide swings but no winner. A sign of indecision."),
    "cntu": ("Bullish counterattack", "u", 2, "Big red day, then a big green day that gaps down but closes at the previous close.", "Buyers erased the gap down."),
    "cntd": ("Bearish counterattack", "d", 2, "Big green day, then a big red day that gaps up but closes at the previous close.", "Sellers erased the gap up."),
    "advblk": ("Advance block", "d", 3, "Three green days, each with a smaller body and longer upper shadow, after a rise.", "Buying is fading even as price rises."),
    "strkb": ("Bullish three-line strike", "u", 4, "Three red days falling, then a green day that opens low and closes above the first red open.", "A fast reversal of the whole fall."),
    "strks": ("Bearish three-line strike", "d", 4, "Three green days rising, then a red day that opens high and closes below the first green open.", "A fast reversal of the whole rise."),
    "fvgu": ("Bullish fair value gap", "u", 3, "A big green day whose low is above the high of two days before, leaving a gap.", "Price moved so fast it left an untraded zone. Traders watch it as support."),
    "fvgd": ("Bearish fair value gap", "d", 3, "A big red day whose high is below the low of two days before, leaving a gap.", "Price moved so fast it left an untraded zone. Traders watch it as resistance."),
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
    # ---- added in 3.7: more formations (TA-Lib / StockCharts / LuxAlgo lists)
    big = lambda k: body[k] >= avg_body
    z, y = n - 4, n - 5
    if n >= 8:
        a_, p_ = n - 3, n - 2
        if dn(a_) and big(a_) and up(p_) and o[p_] > c[a_] and c[p_] < o[a_] and up(i) and c[i] > o[a_] and c[a_] < c[n - 8] * 0.99:
            out.append("in3u")
        if up(a_) and big(a_) and dn(p_) and o[p_] < c[a_] and c[p_] > o[a_] and dn(i) and c[i] < o[a_] and c[a_] > c[n - 8] * 1.01:
            out.append("in3d")
        if dn(a_) and up(p_) and o[p_] <= c[a_] and c[p_] >= o[a_] and up(i) and c[i] > c[p_] and c[a_] < c[n - 8] * 0.99:
            out.append("out3u")
        if up(a_) and dn(p_) and o[p_] >= c[a_] and c[p_] <= o[a_] and dn(i) and c[i] < c[p_] and c[a_] > c[n - 8] * 1.01:
            out.append("out3d")
        if dn(a_) and big(a_) and body[p_] <= 0.1 * rng[p_] and h[p_] < l[a_] and up(i) and big(i) and l[i] > h[p_]:
            out.append("babyu")
        if up(a_) and big(a_) and body[p_] <= 0.1 * rng[p_] and l[p_] > h[a_] and dn(i) and big(i) and h[i] < l[p_]:
            out.append("babyd")
        if up(y) and body[y] >= 1.2 * avg_body and all(body[k] < 0.6 * body[y] and h[k] <= h[y] and l[k] >= l[y] and c[k] < c[y] for k in (z, a_, p_)) and up(i) and c[i] > c[y]:
            out.append("rise3")
        if dn(y) and body[y] >= 1.2 * avg_body and all(body[k] < 0.6 * body[y] and h[k] <= h[y] and l[k] >= l[y] and c[k] > c[y] for k in (z, a_, p_)) and dn(i) and c[i] < c[y]:
            out.append("fall3")
        if up(i) and body[i] >= 1.5 * avg_body and body[i] < 0.9 * rng[i] and o[i] <= l[i] + 0.03 * rng[i] and fell:
            out.append("beltu")
        if dn(i) and body[i] >= 1.5 * avg_body and body[i] < 0.9 * rng[i] and o[i] >= h[i] - 0.03 * rng[i] and rose:
            out.append("beltd")
        mar = lambda k: body[k] >= 0.9 * rng[k] and big(k)
        if dn(p) and mar(p) and up(i) and mar(i) and o[i] > o[p]:
            out.append("kickb")
        if up(p) and mar(p) and dn(i) and mar(i) and o[i] < o[p]:
            out.append("kicks")
        if all(body[k] <= 0.1 * rng[k] for k in (a_, p_, i)):
            out.append("tristar")
        if dn(a_) and up(p_) and dn(i) and abs(c[i] - c[a_]) <= 0.1 * avg_body and c[p_] > o[a_] and fell:
            out.append("stick")
        if dn(p) and dn(i) and big(p) and abs(c[i] - c[p]) <= 0.08 * avg_body and fell:
            out.append("matlow")
        if dn(p) and dn(i) and big(p) and o[i] < o[p] and c[i] > c[p] and o[i] > c[p] and fell:
            out.append("pigeon")
        if body[i] <= 0.1 * rng[i] and lo_sh >= 0.35 * rng[i] and up_sh >= 0.35 * rng[i]:
            out.append("ldoji")
        if dn(p) and big(p) and up(i) and big(i) and o[i] < c[p] and abs(c[i] - c[p]) <= 0.1 * avg_body and fell:
            out.append("cntu")
        if up(p) and big(p) and dn(i) and big(i) and o[i] > c[p] and abs(c[i] - c[p]) <= 0.1 * avg_body and rose:
            out.append("cntd")
        us = lambda k: h[k] - max(o[k], c[k])
        if all(up(k) for k in (a_, p_, i)) and c[a_] < c[p_] < c[i] and body[i] < body[p_] < body[a_] and us(i) > us(p_) > us(a_) and rose:
            out.append("advblk")
        if all(dn(k) for k in (z, a_, p_)) and c[z] > c[a_] > c[p_] and up(i) and o[i] < c[p_] and c[i] > o[z]:
            out.append("strkb")
        if all(up(k) for k in (z, a_, p_)) and c[z] < c[a_] < c[p_] and dn(i) and o[i] > c[p_] and c[i] < o[z]:
            out.append("strks")
    if n >= 8 and up(n - 2) and body[n - 2] >= 1.2 * avg_body and l[n - 1] - h[n - 3] >= 0.25 * avg_body:
        out.append("fvgu")
    if n >= 8 and dn(n - 2) and body[n - 2] >= 1.2 * avg_body and l[n - 3] - h[n - 1] >= 0.25 * avg_body:
        out.append("fvgd")
    if "doji" in out and any(k in out for k in ("hammer", "invham", "hang", "shoot", "dragon", "gravest", "ldoji")):
        out.remove("doji")
    if "bmaru" in out and "kickb" in out:
        out.remove("bmaru")
    if "rmaru" in out and "kicks" in out:
        out.remove("rmaru")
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
    "srsi_up": ("StochRSI climbing out of oversold", "u", "turn", "StochRSI measures where RSI sits inside its own 14-day range. It was under 0.2 in the last 4 days and has moved back above it."),
    "trix_up": ("TRIX crossed above its signal", "u", "turn", "TRIX is the speed of a triple-smoothed average. It crossed above its 9-day average in the last 3 days, which filters out short noise."),
    "tsi_up": ("True Strength Index crossed up", "u", "turn", "The True Strength Index (double-smoothed momentum) crossed above its signal line in the last 3 days."),
    "kst_up": ("KST crossed above its signal", "u", "turn", "Pring's Know Sure Thing blends four rates of change. It crossed above its signal line in the last 3 days."),
    "ao_up": ("Awesome Oscillator crossed above zero", "u", "turn", "The 5-day average of price rose above the 34-day average in the last 3 days (calculated from the day's middle price)."),
    "cop_up": ("Coppock Curve turning up from below zero", "u", "turn", "The Coppock Curve was below zero, bottomed, and has risen for 2 days. It was designed to spot the start of recoveries."),
    "aroon_up": ("Aroon up crossed above Aroon down", "u", "turn", "In the last 3 days the time since the recent high became shorter than the time since the recent low. A new uptrend may be starting."),
    "obv_up": ("On-balance volume crossed above its average", "u", "turn", "Volume on up days is now outweighing volume on down days over the recent weeks. OBV crossed above its 20-day average."),
    "cmf_up": ("Chaikin Money Flow crossed above zero", "u", "turn", "Over 20 days, closes are landing in the upper part of each day's range on more volume. Buying pressure is taking over."),
    "adx_up": ("Uptrend gaining strength (ADX / DMI)", "u", "turn", "+DI crossed above -DI in the last 3 days while ADX is above 20. Buyers are moving price more than sellers, and the trend has some strength."),
    "uo_os": ("Ultimate Oscillator oversold (under 30)", "u", "zone", "The Ultimate Oscillator blends three time spans. Under 30 means price is weak on all of them."),
    "wr_os": ("Williams %R oversold (under -80)", "u", "zone", "Today's close is in the bottom fifth of the 14-day range."),
    "mfi_os": ("Money Flow Index oversold (under 20)", "u", "zone", "A volume-weighted RSI. Under 20 means heavy selling pressure that may be exhausted."),
    "srsi_os": ("StochRSI oversold (under 0.2)", "u", "zone", "RSI itself is near the bottom of its recent range."),
    "crsi_os": ("Connors RSI oversold (under 10)", "u", "zone", "A short-term mix of RSI(3), the up/down streak and today's rank of the move. Under 10 is a deep short-term low."),
    "uo_ob": ("Ultimate Oscillator overbought (over 70)", "d", "zone", "Price is strong on all three time spans and may be stretched."),
    "wr_ob": ("Williams %R overbought (over -20)", "d", "zone", "Today's close is in the top fifth of the 14-day range."),
    "mfi_ob": ("Money Flow Index overbought (over 80)", "d", "zone", "A volume-weighted RSI. Over 80 means heavy buying that may be stretched."),
    "srsi_ob": ("StochRSI overbought (over 0.8)", "d", "zone", "RSI itself is near the top of its recent range."),
    "crsi_ob": ("Connors RSI overbought (over 90)", "d", "zone", "A short-term mix of RSI(3), the up/down streak and today's rank of the move. Over 90 is a short-term high."),
    "trix_dn": ("TRIX crossed below its signal", "d", "cool", "TRIX crossed below its 9-day average in the last 3 days."),
    "tsi_dn": ("True Strength Index crossed down", "d", "cool", "The True Strength Index crossed below its signal line in the last 3 days."),
    "kst_dn": ("KST crossed below its signal", "d", "cool", "Pring's Know Sure Thing crossed below its signal line in the last 3 days."),
    "ao_dn": ("Awesome Oscillator crossed below zero", "d", "cool", "The 5-day average of price fell below the 34-day average in the last 3 days."),
    "aroon_dn": ("Aroon down crossed above Aroon up", "d", "cool", "The recent low is now more recent than the recent high. A downtrend may be starting."),
    "obv_dn": ("On-balance volume crossed below its average", "d", "cool", "Volume on down days is now outweighing volume on up days."),
    "cmf_dn": ("Chaikin Money Flow crossed below zero", "d", "cool", "Closes are landing in the lower part of each day's range on more volume. Selling pressure is taking over."),
    "adx_dn": ("Downtrend gaining strength (ADX / DMI)", "d", "cool", "-DI crossed above +DI in the last 3 days while ADX is above 20."),
    "smi_up": ("Stochastic Momentum Index turned up", "u", "turn", "SMI measures where the close sits against the middle of the 14-day range. It crossed above its signal line while below zero in the last 3 days."),
    "dpo_up": ("Detrended Price Oscillator crossed above zero", "u", "turn", "DPO removes the long trend to show the short cycle. It crossed above zero today or yesterday, so the short cycle is turning up."),
    "elder_up": ("Elder-Ray: sellers weakening in an uptrend", "u", "turn", "The 13-day average is rising, Bear Power is still below zero but has risen 3 days in a row. A dip in an uptrend may be ending."),
    "efi_up": ("Elder Force Index crossed above zero", "u", "turn", "Price change multiplied by volume, smoothed over 13 days, crossed above zero in the last 2 days. Rising prices now come with real volume."),
    "eom_up": ("Ease of Movement crossed above zero", "u", "turn", "Price is rising on relatively light volume for the size of the move. It crossed above zero in the last 3 days."),
    "fish_up": ("Fisher Transform turned up from low", "u", "turn", "The Fisher Transform sharpens turning points. It crossed above its previous value while below zero in the last 3 days."),
    "vtx_up": ("Vortex: VI+ crossed above VI-", "u", "turn", "The Vortex Indicator compares upward and downward price movement. VI+ crossed above VI- in the last 3 days."),
    "rsi_bdiv": ("Bullish RSI divergence", "u", "turn", "Price made a lower low than 20 to 40 days ago, but RSI made a higher low. Selling pressure is weaker even though price fell."),
    "smi_os": ("Stochastic Momentum Index oversold (under -40)", "u", "zone", "The close is far below the middle of the recent range."),
    "imi_os": ("Intraday Momentum Index oversold (under 30)", "u", "zone", "Looks at open versus close each day. Under 30 means most recent days closed below their open."),
    "disp_os": ("Disparity Index stretched below average", "u", "zone", "Price is unusually far below its 14-day average, compared with its own recent history (2 standard deviations)."),
    "smi_ob": ("Stochastic Momentum Index overbought (over 40)", "d", "zone", "The close is far above the middle of the recent range."),
    "imi_ob": ("Intraday Momentum Index overbought (over 70)", "d", "zone", "Looks at open versus close each day. Over 70 means most recent days closed above their open."),
    "disp_ob": ("Disparity Index stretched above average", "d", "zone", "Price is unusually far above its 14-day average, compared with its own recent history (2 standard deviations)."),
    "smi_dn": ("Stochastic Momentum Index turned down", "d", "cool", "SMI crossed below its signal line while above zero in the last 3 days."),
    "dpo_dn": ("Detrended Price Oscillator crossed below zero", "d", "cool", "The short cycle turned down today or yesterday."),
    "elder_dn": ("Elder-Ray: buyers weakening in a downtrend", "d", "cool", "The 13-day average is falling, Bull Power is still above zero but has fallen 3 days in a row. A bounce in a downtrend may be ending."),
    "efi_dn": ("Elder Force Index crossed below zero", "d", "cool", "Price change multiplied by volume crossed below zero in the last 2 days."),
    "eom_dn": ("Ease of Movement crossed below zero", "d", "cool", "Price is falling with little resistance. It crossed below zero in the last 3 days."),
    "fish_dn": ("Fisher Transform turned down from high", "d", "cool", "The Fisher Transform crossed below its previous value while above zero in the last 3 days."),
    "vtx_dn": ("Vortex: VI- crossed above VI+", "d", "cool", "Downward movement now outweighs upward movement. VI- crossed above VI+ in the last 3 days."),
    "rsi_ddiv": ("Bearish RSI divergence", "d", "cool", "Price made a higher high than 20 to 40 days ago, but RSI made a lower high. Buying pressure is weaker even though price rose."),
    "roc_dn": ("Rate of change slowing", "d", "cool", "The 12-day price change is negative and lower than it was 5 days ago."),
}


def oscillators(c, v=None, hh=None, ll=None, oo=None):
    """Keys of the momentum oscillator signals active on the latest day.

    c: closing prices. v: volume (optional, needed for MFI, OBV, CMF). hh, ll: daily high and low (optional, used by
    ADX/DMI, Ultimate Oscillator, Williams %R, CMF and the Awesome Oscillator). All arrays are the same length, oldest first.
    """
    import pandas as pd
    c = pd.Series(np.asarray(c, float))
    if len(c) < 60:
        return []
    ok = lambda x: x is not None and len(x) == len(c)
    hh = pd.Series(np.asarray(hh, float)) if ok(hh) else None
    ll = pd.Series(np.asarray(ll, float)) if ok(ll) else None
    v = pd.Series(np.asarray(v, float)) if ok(v) else None
    oo = pd.Series(np.asarray(oo, float)) if ok(oo) else None
    has_hl = hh is not None and ll is not None and bool(np.isfinite(hh.iloc[-60:]).all() and np.isfinite(ll.iloc[-60:]).all())
    has_v = v is not None and bool(np.isfinite(v.iloc[-60:]).all() and (v.iloc[-60:] > 0).all())
    out = []
    ema = lambda s, n: s.ewm(span=n, adjust=False).mean()
    rs = lambda s, n: (lambda u, d_: 100 - 100 / (1 + u / d_.replace(0, np.nan)))(s.diff().clip(lower=0).ewm(alpha=1 / n, adjust=False).mean(), (-s.diff().clip(upper=0)).ewm(alpha=1 / n, adjust=False).mean())
    d = c.diff()
    rsi = rs(c, 14)
    macd = ema(c, 12) - ema(c, 26)
    hist = macd - ema(macd, 9)
    lo, hi = c.rolling(14).min(), c.rolling(14).max()
    k = 100 * (c - lo) / (hi - lo).replace(0, np.nan)
    dd = k.rolling(3).mean()
    cci = (c - c.rolling(20).mean()) / (0.015 * c.rolling(20).apply(lambda x: np.abs(x - x.mean()).mean(), raw=True))
    roc = c / c.shift(12) - 1
    r, k0, d0, cc, rc = rsi.iloc[-1], k.iloc[-1], dd.iloc[-1], cci.iloc[-1], roc.iloc[-1]
    if r != r:
        return []

    def cross_up(a, b, days=3):
        x = (a - b).iloc[-(days + 1):]
        return bool(x.iloc[-1] > 0 and (x.iloc[:-1] <= 0).any())

    def cross_dn(a, b, days=3):
        x = (a - b).iloc[-(days + 1):]
        return bool(x.iloc[-1] < 0 and (x.iloc[:-1] >= 0).any())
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
    # ---- added in 3.7
    sr = (rsi - rsi.rolling(14).min()) / (rsi.rolling(14).max() - rsi.rolling(14).min()).replace(0, np.nan)
    if sr.iloc[-1] == sr.iloc[-1]:
        if sr.iloc[-5:-1].min() < 0.2 <= sr.iloc[-1]:
            out.append("srsi_up")
        if sr.iloc[-1] < 0.2:
            out.append("srsi_os")
        if sr.iloc[-1] > 0.8:
            out.append("srsi_ob")
    t3 = ema(ema(ema(c, 15), 15), 15)
    trix = t3.pct_change() * 100
    tsig = ema(trix, 9)
    if cross_up(trix, tsig):
        out.append("trix_up")
    if cross_dn(trix, tsig):
        out.append("trix_dn")
    tsi = 100 * ema(ema(d, 25), 13) / ema(ema(d.abs(), 25), 13).replace(0, np.nan)
    tsg = ema(tsi, 7)
    if tsi.iloc[-1] == tsi.iloc[-1]:
        if cross_up(tsi, tsg):
            out.append("tsi_up")
        if cross_dn(tsi, tsg):
            out.append("tsi_dn")
    sm = lambda n: c.pct_change(n) * 100
    kst = sm(10).rolling(10).mean() + 2 * sm(15).rolling(10).mean() + 3 * sm(20).rolling(10).mean() + 4 * sm(30).rolling(15).mean()
    ksg = kst.rolling(9).mean()
    if kst.iloc[-1] == kst.iloc[-1] and ksg.iloc[-1] == ksg.iloc[-1]:
        if cross_up(kst, ksg):
            out.append("kst_up")
        if cross_dn(kst, ksg):
            out.append("kst_dn")
    mid = (hh + ll) / 2 if has_hl else c
    ao = mid.rolling(5).mean() - mid.rolling(34).mean()
    if ao.iloc[-1] == ao.iloc[-1]:
        if ao.iloc[-1] > 0 and ao.iloc[-4:-1].min() <= 0:
            out.append("ao_up")
        if ao.iloc[-1] < 0 and ao.iloc[-4:-1].max() >= 0:
            out.append("ao_dn")
    w10 = lambda s: s.rolling(10).apply(lambda x: (x * np.arange(1, 11)).sum() / 55.0, raw=True)
    cop = w10((c.pct_change(14) + c.pct_change(11)) * 100)
    cp = cop.iloc[-10:]
    if cp.notna().all() and cop.iloc[-1] < 0 and cop.iloc[-1] > cop.iloc[-2] > cop.iloc[-3] and cop.iloc[-3] <= cp.min():
        out.append("cop_up")
    # Aroon (25) from closes
    def aroon(i):
        w = c.iloc[i - 25:i + 1].to_numpy()
        return 100 * (25 - (25 - int(np.argmax(w)))) / 25.0, 100 * (25 - (25 - int(np.argmin(w)))) / 25.0
    ar = [aroon(len(c) - 1 - j) for j in range(3, -1, -1)]
    au, ad = [x[0] for x in ar], [x[1] for x in ar]
    if au[-1] > ad[-1] and au[-1] >= 50 and any(au[j] <= ad[j] for j in range(3)):
        out.append("aroon_up")
    if ad[-1] > au[-1] and ad[-1] >= 50 and any(ad[j] <= au[j] for j in range(3)):
        out.append("aroon_dn")
    # Connors RSI
    streak = np.zeros(len(c))
    cv = c.to_numpy()
    for j in range(1, len(c)):
        streak[j] = (streak[j - 1] + 1 if streak[j - 1] > 0 else 1) if cv[j] > cv[j - 1] else ((streak[j - 1] - 1 if streak[j - 1] < 0 else -1) if cv[j] < cv[j - 1] else 0)
    r1 = c.pct_change()
    if len(c) >= 102:
        pr = 100 * float((r1.iloc[-101:-1] < r1.iloc[-1]).mean())
        crsi = (rs(c, 3).iloc[-1] + rs(pd.Series(streak), 2).iloc[-1] + pr) / 3
        if crsi == crsi:
            if crsi < 10:
                out.append("crsi_os")
            if crsi > 90:
                out.append("crsi_ob")
    if has_v:
        tp = (hh + ll + c) / 3 if has_hl else c
        flow = tp * v
        pos = flow.where(tp.diff() > 0, 0.0).rolling(14).sum()
        neg = flow.where(tp.diff() < 0, 0.0).rolling(14).sum()
        mfi = 100 - 100 / (1 + pos / neg.replace(0, np.nan))
        if mfi.iloc[-1] == mfi.iloc[-1]:
            if mfi.iloc[-1] < 20:
                out.append("mfi_os")
            if mfi.iloc[-1] > 80:
                out.append("mfi_ob")
        obv = (np.sign(d.fillna(0)) * v).cumsum()
        oma = obv.rolling(20).mean()
        if cross_up(obv, oma):
            out.append("obv_up")
        if cross_dn(obv, oma):
            out.append("obv_dn")
    if has_hl:
        pc = c.shift(1)
        tr = pd.concat([hh - ll, (hh - pc).abs(), (ll - pc).abs()], axis=1).max(axis=1)
        up_m, dn_m = hh.diff(), -ll.diff()
        pdm = pd.Series(np.where((up_m > dn_m) & (up_m > 0), up_m, 0.0))
        mdm = pd.Series(np.where((dn_m > up_m) & (dn_m > 0), dn_m, 0.0))
        atr = tr.ewm(alpha=1 / 14, adjust=False).mean().replace(0, np.nan)
        pdi, mdi = 100 * pdm.ewm(alpha=1 / 14, adjust=False).mean() / atr, 100 * mdm.ewm(alpha=1 / 14, adjust=False).mean() / atr
        dx = 100 * (pdi - mdi).abs() / (pdi + mdi).replace(0, np.nan)
        adx = dx.ewm(alpha=1 / 14, adjust=False).mean()
        if adx.iloc[-1] == adx.iloc[-1] and adx.iloc[-1] > 20:
            if cross_up(pdi, mdi):
                out.append("adx_up")
            if cross_dn(pdi, mdi):
                out.append("adx_dn")
        bp = c - pd.concat([ll, pc], axis=1).min(axis=1)
        tr2 = pd.concat([hh, pc], axis=1).max(axis=1) - pd.concat([ll, pc], axis=1).min(axis=1)
        av = lambda n: bp.rolling(n).sum() / tr2.rolling(n).sum().replace(0, np.nan)
        uo = 100 * (4 * av(7) + 2 * av(14) + av(28)) / 7
        if uo.iloc[-1] == uo.iloc[-1]:
            if uo.iloc[-1] < 30:
                out.append("uo_os")
            if uo.iloc[-1] > 70:
                out.append("uo_ob")
        wr = -100 * (hh.rolling(14).max() - c) / (hh.rolling(14).max() - ll.rolling(14).min()).replace(0, np.nan)
        if wr.iloc[-1] == wr.iloc[-1]:
            if wr.iloc[-1] < -80:
                out.append("wr_os")
            if wr.iloc[-1] > -20:
                out.append("wr_ob")
        if has_v:
            mfm = ((c - ll) - (hh - c)) / (hh - ll).replace(0, np.nan)
            cmf = (mfm * v).rolling(20).sum() / v.rolling(20).sum()
            if cmf.iloc[-1] == cmf.iloc[-1]:
                if cross_up(cmf, pd.Series(0.0, index=cmf.index)):
                    out.append("cmf_up")
                if cross_dn(cmf, pd.Series(0.0, index=cmf.index)):
                    out.append("cmf_dn")
    # ---- added in 3.9: oscillators from the TA-Lib / TrendSpider lists
    sd = lambda s: s.rolling(60).std()
    z = (c / c.rolling(14).mean() - 1) * 100
    zs = sd(z).iloc[-1]
    if zs == zs and zs > 0:
        if z.iloc[-1] < -2 * zs:
            out.append("disp_os")
        if z.iloc[-1] > 2 * zs:
            out.append("disp_ob")
    dpo = c.shift(11) - c.rolling(20).mean()
    if dpo.iloc[-1] == dpo.iloc[-1]:
        if cross_up(dpo, pd.Series(0.0, index=dpo.index), 1):
            out.append("dpo_up")
        if cross_dn(dpo, pd.Series(0.0, index=dpo.index), 1):
            out.append("dpo_dn")
    mid2 = (hh + ll) / 2 if has_hl else c
    hi14, lo14 = (hh if has_hl else c).rolling(14).max(), (ll if has_hl else c).rolling(14).min()
    num = ema(ema(c - (hi14 + lo14) / 2, 3), 3)
    den = 0.5 * ema(ema(hi14 - lo14, 3), 3)
    smi = 100 * num / den.replace(0, np.nan)
    ssg = ema(smi, 10)
    if smi.iloc[-1] == smi.iloc[-1]:
        if smi.iloc[-1] < -40:
            out.append("smi_os")
        if smi.iloc[-1] > 40:
            out.append("smi_ob")
        if smi.iloc[-1] < 0 and cross_up(smi, ssg):
            out.append("smi_up")
        if smi.iloc[-1] > 0 and cross_dn(smi, ssg):
            out.append("smi_dn")
    rawv = 0.66 * ((mid2 - mid2.rolling(9).min()) / (mid2.rolling(9).max() - mid2.rolling(9).min()).replace(0, np.nan) - 0.5)
    fv, fs, prev_f = [], [], 0.0
    pv = 0.0
    for x in rawv.fillna(0).to_numpy():
        pv = float(np.clip(x + 0.67 * pv, -0.999, 0.999))
        f = 0.5 * np.log((1 + pv) / (1 - pv)) + 0.5 * prev_f
        fv.append(f)
        prev_f = f
    fish = pd.Series(fv)
    fsg = fish.shift(1)
    if fish.iloc[-1] < 0 and cross_up(fish, fsg):
        out.append("fish_up")
    if fish.iloc[-1] > 0 and cross_dn(fish, fsg):
        out.append("fish_dn")
    # RSI divergence: compare the last 20 days with the 20 days before
    def piv_low(a, b):
        w = c.iloc[a:b]
        return w.idxmin()
    def piv_high(a, b):
        w = c.iloc[a:b]
        return w.idxmax()
    n_ = len(c)
    i2, i1 = piv_low(n_ - 20, n_), piv_low(n_ - 45, n_ - 20)
    if n_ - 1 - i2 <= 15 and c[i2] < c[i1] * 0.99 and rsi[i2] > rsi[i1] + 3 and r < 55:
        out.append("rsi_bdiv")
    j2, j1 = piv_high(n_ - 20, n_), piv_high(n_ - 45, n_ - 20)
    if n_ - 1 - j2 <= 15 and c[j2] > c[j1] * 1.01 and rsi[j2] < rsi[j1] - 3 and r > 45:
        out.append("rsi_ddiv")
    if oo is not None and bool(np.isfinite(oo.iloc[-60:]).all()):
        body = c - oo
        g = body.where(body > 0, 0.0).rolling(14).sum()
        ls = (-body.where(body < 0, 0.0)).rolling(14).sum()
        imi = 100 * g / (g + ls).replace(0, np.nan)
        if imi.iloc[-1] == imi.iloc[-1]:
            if imi.iloc[-1] < 30:
                out.append("imi_os")
            if imi.iloc[-1] > 70:
                out.append("imi_ob")
    if has_v:
        efi = ema(d * v, 13)
        if cross_up(efi, pd.Series(0.0, index=efi.index), 2):
            out.append("efi_up")
        if cross_dn(efi, pd.Series(0.0, index=efi.index), 2):
            out.append("efi_dn")
    if has_hl:
        e13 = ema(c, 13)
        bear, bull = ll - e13, hh - e13
        if e13.iloc[-1] > e13.iloc[-2] > e13.iloc[-4] and bear.iloc[-1] < 0 and bear.iloc[-1] > bear.iloc[-2] > bear.iloc[-3] > bear.iloc[-4]:
            out.append("elder_up")
        if e13.iloc[-1] < e13.iloc[-2] < e13.iloc[-4] and bull.iloc[-1] > 0 and bull.iloc[-1] < bull.iloc[-2] < bull.iloc[-3] < bull.iloc[-4]:
            out.append("elder_dn")
        pcl = c.shift(1)
        trv = pd.concat([hh - ll, (hh - pcl).abs(), (ll - pcl).abs()], axis=1).max(axis=1)
        vmp, vmm = (hh - ll.shift(1)).abs(), (ll - hh.shift(1)).abs()
        vip, vim = vmp.rolling(14).sum() / trv.rolling(14).sum(), vmm.rolling(14).sum() / trv.rolling(14).sum()
        if vip.iloc[-1] == vip.iloc[-1]:
            if cross_up(vip, vim):
                out.append("vtx_up")
            if cross_dn(vip, vim):
                out.append("vtx_dn")
        if has_v:
            dm = ((hh + ll) / 2) - ((hh.shift(1) + ll.shift(1)) / 2)
            br = (v / 1e6) / (hh - ll).replace(0, np.nan)
            eom = (dm / br).rolling(14).mean()
            if eom.iloc[-1] == eom.iloc[-1]:
                if cross_up(eom, pd.Series(0.0, index=eom.index), 2):
                    out.append("eom_up")
                if cross_dn(eom, pd.Series(0.0, index=eom.index), 2):
                    out.append("eom_dn")
    return out


def signal_history(items, step=7, back=300, hor=21):
    # items: (closes, ohl dict or None, volume or None)
    """Run the oscillator and candlestick checks on past days and see how often price reached a target afterwards.

    items: list of (closes ndarray, ohl dict of full-length o/h/l arrays or None). The target is the 'measured move':
    one recent-range height (20-day high minus 20-day low) above the 20-day high or today's price, whichever is higher
    (below, for bearish signals). Returns dict(osc, cdl, all_u, all_d) of {n, reach, near, moved, tg}.
    """
    rec = {"osc": {}, "cdl": {}}
    allu, alld = [], []
    for it in items:
        c, ohl = it[0], it[1]
        vol = it[2] if len(it) > 2 else None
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
            full = ohl is not None and len(ohl["o"]) == n
            sl = slice(max(0, t + 1 - 120), t + 1)
            keys = [("osc", k) for k in oscillators(c[sl], None if vol is None else np.asarray(vol, float)[sl],
                                                     ohl["h"][sl] if full else None, ohl["l"][sl] if full else None, ohl["o"][sl] if full else None)]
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
