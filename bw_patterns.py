"""Chart-pattern finder (added in version 3.3).

Looks for the shapes described in the forex.com guide "11 chart patterns you should know":
staircase, ascending / descending / symmetrical triangle, flag, rising / falling wedge,
double top / bottom, head and shoulders (and its inverse), rounded top / bottom and
cup and handle. It works on real closing prices only (no intraday highs and lows), so a
line is drawn through closes. It describes a shape. It does not predict anything.

Every pattern found has
  key    short id (see CATALOG)
  bias   'u' bullish, 'd' bearish, 'e' either way
  state  'f' forming (price has not crossed the trigger yet)
         'c' confirmed (price crossed the trigger within the last 5 trading days)
  trig   the price that would confirm it (neckline, resistance or support)
  tgt    the measured target: the pattern's height projected from the trigger
  stop   the price where the idea is broken
  conf   0 to 1, how neat the shape is
  lines  drawn segments [bars_ago_start, price, bars_ago_end, price, 's' shape or 't' trigger]
"""
import numpy as np

WIN = 140

CATALOG = {
    "stairu": ("Ascending staircase", "u"), "staird": ("Descending staircase", "d"),
    "asc": ("Ascending triangle", "u"), "desc": ("Descending triangle", "d"), "sym": ("Symmetrical triangle", "e"),
    "bflag": ("Bull flag", "u"), "rflag": ("Bear flag", "d"),
    "fwedge": ("Falling wedge", "u"), "rwedge": ("Rising wedge", "d"),
    "dbot": ("Double bottom", "u"), "dtop": ("Double top", "d"),
    "ihns": ("Inverse head and shoulders", "u"), "hns": ("Head and shoulders", "d"),
    "rbot": ("Rounded bottom", "u"), "rtop": ("Rounded top", "d"),
    "cup": ("Cup and handle", "u"),
    "ttop": ("Triple top", "d"), "tbot": ("Triple bottom", "u"), "rect": ("Rectangle", "e"),
    "bpen": ("Bull pennant", "u"), "rpen": ("Bear pennant", "d"),
    "dmt": ("Diamond top", "d"), "dmb": ("Diamond bottom", "u"),
    "mega": ("Broadening formation", "e"), "abw": ("Ascending broadening wedge", "d"), "dbw": ("Descending broadening wedge", "u"),
    "chup": ("Rising channel", "u"), "chdn": ("Falling channel", "d"),
    "isltop": ("Island reversal top", "d"), "islbot": ("Island reversal bottom", "u"),
    "vbot": ("V-shaped bottom", "u"), "vtop": ("V-shaped top", "d"),
    "adam": ("Adam and Eve double bottom", "u"), "aetop": ("Adam and Eve double top", "d"),
    "drvtop": ("Three drives to a top", "d"), "drvbot": ("Three drives to a bottom", "u"),
    "gart": ("Gartley harmonic", "e"), "bat": ("Bat harmonic", "e"), "bfly": ("Butterfly harmonic", "e"), "crab": ("Crab harmonic", "e"),
}


# ------------------------------------------------------------------ helpers


def zigzag(c, th):
    """Turning points of a price series: (index, price, 'H' or 'L'), alternating.

    A turn counts only once price has moved at least `th` (for example 0.03 = 3%) away from the last extreme.
    The newest extreme is included even though it is not confirmed yet. The first bar is never a turning point.
    """
    n = len(c)
    piv, trend, ext = [], 0, 0
    for i in range(1, n):
        if trend == 0:
            if c[i] >= c[0] * (1 + th):
                trend, ext = 1, i
                piv.append((0, float(c[0]), "L"))
            elif c[i] <= c[0] * (1 - th):
                trend, ext = -1, i
                piv.append((0, float(c[0]), "H"))
            continue
        if trend == 1:
            if c[i] > c[ext]:
                ext = i
            elif c[i] <= c[ext] * (1 - th):
                piv.append((ext, float(c[ext]), "H"))
                trend, ext = -1, i
        else:
            if c[i] < c[ext]:
                ext = i
            elif c[i] >= c[ext] * (1 + th):
                piv.append((ext, float(c[ext]), "L"))
                trend, ext = 1, i
    if trend != 0:
        piv.append((ext, float(c[ext]), "H" if trend == 1 else "L"))
    return [p for p in piv if p[0] > 0]


def _fit(points):
    xs = np.array([p[0] for p in points], float)
    ys = np.array([p[1] for p in points], float)
    if len(points) < 2 or xs.max() == xs.min():
        return None
    s, b = np.polyfit(xs, ys, 1)
    return float(s), float(b)


def _first_cross(c, level, up, start):
    for i in range(max(start, 0), len(c)):
        if (c[i] > level) if up else (c[i] < level):
            return i
    return None


def _make(n, key, state, trig, tgt, stop, conf, lines, bias=None):
    name, b = CATALOG[key]
    out = []
    for ln in lines:
        out.append([n - 1 - ln[0], round(float(ln[1]), 4), n - 1 - ln[2], round(float(ln[3]), 4), ln[4]])
    return dict(key=key, name=name, bias=bias or b, state=state, trig=None if trig is None else float(trig), tgt=float(tgt), stop=float(stop),
                conf=float(max(0.0, min(1.0, conf))), lines=out)


# ----------------------------------------------------------------- detectors


def _double(c, piv, bottom):
    n, last = len(c), float(c[-1])
    sdv = float(np.std(np.diff(np.log(c))))
    typ = "L" if bottom else "H"
    if len(piv) < 3:
        return None
    if piv[-1][2] == typ:
        tri = piv[-3:]
    elif len(piv) >= 4:
        tri = piv[-4:-1]
    else:
        return None
    if tri[0][2] != typ or tri[2][2] != typ:
        return None
    a, b, d = tri
    p1, nk, p2 = a[1], b[1], d[1]
    ref = min(p1, p2) if bottom else max(p1, p2)
    diff = abs(p1 - p2) / ref
    depth = abs(nk - ref) / ref
    if diff > min(0.03, 0.3 * depth) or depth < 0.08:
        return None
    if not (10 <= d[0] - a[0] <= 80) or n - 1 - d[0] > 45:
        return None
    if depth < 1.2 * sdv * np.sqrt(d[0] - a[0]):
        return None
    height = abs(nk - (p1 + p2) / 2)
    cross = _first_cross(c, nk, bottom, d[0] + 1)
    if cross is None:
        if bottom and last < p2 * 0.985:
            return None
        if (not bottom) and last > p2 * 1.015:
            return None
        state = "f"
    else:
        if n - 1 - cross > 5:
            return None
        if (bottom and last <= nk) or ((not bottom) and last >= nk):
            return None
        state = "c"
    tgt = nk + height if bottom else nk - height
    stop = min(p1, p2) if bottom else max(p1, p2)
    lines = [(a[0], p1, b[0], nk, "s"), (b[0], nk, d[0], p2, "s"), (a[0], nk, n - 1, nk, "t")]
    return _make(n, "dbot" if bottom else "dtop", state, nk, tgt, stop, 0.6 + 0.4 * (1 - diff / 0.03), lines)


def _hns(c, piv, top):
    n, last = len(c), float(c[-1])
    typ = "H" if top else "L"
    opts = []
    if len(piv) >= 5 and piv[-1][2] == typ:
        opts.append(piv[-5:])
    if len(piv) >= 6 and piv[-1][2] != typ:
        opts.append(piv[-6:-1])
    for seq in opts:
        if seq[0][2] != typ:
            continue
        s1, v1, hd, v2, s3 = seq
        if top:
            sh = max(s1[1], s3[1])
            if hd[1] < sh * 1.05 or abs(s1[1] - s3[1]) / sh > 0.06:
                continue
            sd = abs(s1[1] - s3[1]) / sh
        else:
            sh = min(s1[1], s3[1])
            if hd[1] > sh * 0.95 or abs(s1[1] - s3[1]) / sh > 0.06:
                continue
            sd = abs(s1[1] - s3[1]) / sh
        if abs(v1[1] - v2[1]) / min(v1[1], v2[1]) > 0.05:
            continue
        if not (30 <= s3[0] - s1[0] <= 110) or n - 1 - s3[0] > 45:
            continue
        sl, ic = _fit([(v1[0], v1[1]), (v2[0], v2[1])])
        neck = lambda i: sl * i + ic
        nk_now, nk_head = neck(n - 1), neck(hd[0])
        height = (hd[1] - nk_head) if top else (nk_head - hd[1])
        if height <= 0 or nk_now <= 0:
            continue
        cross = None
        for i in range(s3[0] + 1, n):
            if (c[i] < neck(i)) if top else (c[i] > neck(i)):
                cross = i
                break
        if cross is None:
            if top and last < nk_now * 0.995:
                continue
            if (not top) and last > nk_now * 1.005:
                continue
            state = "f"
        else:
            if n - 1 - cross > 5:
                continue
            if (top and last >= nk_now) or ((not top) and last <= nk_now):
                continue
            state = "c"
        tgt = nk_now - height if top else nk_now + height
        lines = [(s1[0], s1[1], v1[0], v1[1], "s"), (v1[0], v1[1], hd[0], hd[1], "s"), (hd[0], hd[1], v2[0], v2[1], "s"), (v2[0], v2[1], s3[0], s3[1], "s"),
                 (v1[0], neck(v1[0]), n - 1, nk_now, "t")]
        return _make(n, "hns" if top else "ihns", state, nk_now, tgt, s3[1], 0.6 + 0.4 * (1 - sd / 0.06), lines)
    return None


def _channel(c, piv):
    """Triangles and wedges: two trend lines through recent turning points that close in on each other.

    Only confirmed turning points are used (the newest, unconfirmed extreme is left out), and at least five touches are needed.
    """
    n, last = len(c), float(c[-1])
    P = [p for p in piv[:-1] if p[0] >= n - 75]
    H = [(p[0], p[1]) for p in P if p[2] == "H"][-4:]
    L = [(p[0], p[1]) for p in P if p[2] == "L"][-4:]
    if len(H) < 2 or len(L) < 2 or len(H) + len(L) < 5:
        return None
    fu, fl = _fit(H), _fit(L)
    if fu is None or fl is None:
        return None
    s0 = min(H[0][0], L[0][0])
    e = n - 1
    if e - s0 < 15:
        return None
    U = lambda i: fu[0] * i + fu[1]
    D = lambda i: fl[0] * i + fl[1]
    g0, g1 = U(s0) - D(s0), U(e) - D(e)
    if g0 <= 0 or g1 <= 0:
        return None
    m = float(np.mean(c[s0:]))
    if g0 / m < 0.05 or g0 / m > 0.5:
        return None
    seg = np.arange(s0, n - 5)
    if len(seg) < 10:
        return None
    up_l = np.array([U(i) for i in seg])
    lo_l = np.array([D(i) for i in seg])
    if (c[seg] > up_l * 1.02).any() or (c[seg] < lo_l * 0.98).any():
        return None
    if g1 / g0 > 0.7:
        return None
    du, dl = (U(e) - U(s0)) / m, (D(e) - D(s0)) / m
    if abs(du) <= 0.025 and dl >= 0.03:
        key = "asc"
    elif abs(dl) <= 0.025 and du <= -0.03:
        key = "desc"
    elif du <= -0.025 and dl >= 0.025:
        key = "sym"
    elif du >= 0.02 and dl >= 0.02 and dl > du:
        key = "rwedge"
    elif du <= -0.02 and dl <= -0.02 and du < dl:
        key = "fwedge"
    else:
        return None
    Un, Dn = U(e), D(e)
    bias = CATALOG[key][1]
    if key == "sym":
        prior = float(c[s0] / c[max(0, s0 - 30)] - 1)
        bias = "u" if prior >= 0.06 else "d" if prior <= -0.06 else "e"
    touches = len(H) + len(L)
    conf = 0.5 + 0.1 * (touches - 4)
    lines = [(s0, U(s0), e, Un, "t"), (s0, D(s0), e, Dn, "t")]
    if bias == "e":
        if last > Un * 1.0:
            if last > Un * 1.08:
                return None
            return _make(n, key, "c", Un, Un + g0, Dn, conf, lines, "u")
        if last < Dn * 1.0:
            if last < Dn * 0.92:
                return None
            return _make(n, key, "c", Dn, Dn - g0, Un, conf, lines, "d")
        return _make(n, key, "f", Un, Un + g0, Dn, conf, lines, "e")
    if bias == "u":
        if last > Un:
            if last > Un * 1.08:
                return None
            return _make(n, key, "c", Un, Un + g0, Dn, conf, lines, "u")
        if last < Dn * 0.99:
            return None
        return _make(n, key, "f", Un, Un + g0, Dn, conf, lines, "u")
    if last < Dn:
        if last < Dn * 0.92:
            return None
        return _make(n, key, "c", Dn, Dn - g0, Un, conf, lines, "d")
    if last > Un * 1.01:
        return None
    return _make(n, key, "f", Dn, Dn - g0, Un, conf, lines, "d")


def _flag(c):
    """A sharp move (the pole) followed by a small drift against it (the flag)."""
    n, last = len(c), float(c[-1])
    best = None
    sd = float(np.std(np.diff(np.log(c))))
    for L in range(6, 29):
        k = n - L
        if k < 26:
            continue
        for up in (True, False):
            pre = c[k - 25:k]
            seg = c[k:]
            if up:
                if c[k] < seg.max() * 0.995 or c[k] < c[k - 6:k].max() * 0.995:
                    continue
                low = float(pre.min())
                pole = c[k] / low - 1
                li = int(np.argmin(pre))
                if pole < 0.15 or 25 - li < 3 or np.log(1 + pole) / (sd * np.sqrt(25 - li)) < 3:
                    continue
                height = float(c[k] - low)
                retr = (c[k] - seg.min()) / height
                trig = float(seg[:-2].max()) if len(seg) > 3 else float(c[k])
            else:
                if c[k] > seg.min() * 1.005 or c[k] > c[k - 6:k].min() * 1.005:
                    continue
                hi = float(pre.max())
                pole = hi / c[k] - 1
                li = int(np.argmax(pre))
                if (hi - c[k]) / hi < 0.13 or 25 - li < 3 or np.log(hi / c[k]) / (sd * np.sqrt(25 - li)) < 3:
                    continue
                height = float(hi - c[k])
                retr = (seg.max() - c[k]) / height
                trig = float(seg[:-2].min()) if len(seg) > 3 else float(c[k])
            if retr > 0.5:
                continue
            s, b = np.polyfit(np.arange(len(seg), dtype=float), seg, 1)
            dseg = s * (len(seg) - 1) / float(c[k])
            if up and not (-0.12 <= dseg <= 0.02):
                continue
            if (not up) and not (-0.02 <= dseg <= 0.12):
                continue
            if up:
                if last > trig:
                    if last > trig * 1.08 or _first_cross(seg, trig, True, len(seg) - 4) is None:
                        continue
                    state = "c"
                else:
                    state = "f"
                tgt, stop = trig + height, float(seg.min())
            else:
                if last < trig:
                    if last < trig * 0.92 or _first_cross(seg, trig, False, len(seg) - 4) is None:
                        continue
                    state = "c"
                else:
                    state = "f"
                tgt, stop = trig - height, float(seg.max())
            lo_i = k - 25 + li
            lines = [(lo_i, float(c[lo_i]), k, float(c[k]), "s"), (k, float(c[k]), n - 1, float(s * (len(seg) - 1) + b), "s"), (k, trig, n - 1, trig, "t")]
            r = _make(n, "bflag" if up else "rflag", state, trig, tgt, stop, 0.55 + min(0.4, pole), lines)
            if best is None or pole > best[0]:
                best = (pole, r)
    return best[1] if best else None


def _stairs(c, piv):
    n, last = len(c), float(c[-1])
    H = [p for p in piv[:-1] if p[2] == "H" and p[0] >= n - 110][-3:]
    L = [p for p in piv[:-1] if p[2] == "L" and p[0] >= n - 110][-3:]
    if len(H) < 3 or len(L) < 3:
        return None
    up = H[0][1] * 1.015 < H[1][1] < H[2][1] / 1.015 and L[0][1] * 1.015 < L[1][1] < L[2][1] / 1.015
    dn = H[0][1] / 1.015 > H[1][1] > H[2][1] * 1.015 and L[0][1] / 1.015 > L[1][1] > L[2][1] * 1.015
    if not (up or dn):
        return None
    if piv[-1][2] == "L":
        lp, hp = piv[-1][1], piv[-2][1]
    else:
        hp, lp = piv[-1][1], piv[-2][1]
    rng = abs(hp - lp)
    if rng <= 0:
        return None
    fh, fl = _fit([(p[0], p[1]) for p in H]), _fit([(p[0], p[1]) for p in L])
    lines = [(H[0][0], fh[0] * H[0][0] + fh[1], n - 1, fh[0] * (n - 1) + fh[1], "s"), (L[0][0], fl[0] * L[0][0] + fl[1], n - 1, fl[0] * (n - 1) + fl[1], "s")]
    if up:
        pos = (last - lp) / (hp - lp) if hp > lp else 1.0
        if pos > 0.55 or last < lp * 0.99:
            return None
        return _make(n, "stairu", "f", None, hp + rng, lp, 0.5, lines)
    pos = (last - lp) / (hp - lp) if hp > lp else 0.0
    if pos < 0.45 or last > hp * 1.01:
        return None
    return _make(n, "staird", "f", None, lp - rng, hp, 0.5, lines)


def _rounded(c, bottom):
    n, last = len(c), float(c[-1])
    best = None
    for ln in (40, 60, 80, 100):
        if n < ln:
            continue
        y = c[-ln:]
        x = np.linspace(0, 1, ln)
        co = np.polyfit(x, y, 2)
        a, b = co[0], co[1]
        if (bottom and a <= 0) or ((not bottom) and a >= 0):
            continue
        xv = -b / (2 * a)
        if not (0.25 <= xv <= 0.8):
            continue
        fit = np.polyval(co, x)
        sst = float(((y - y.mean()) ** 2).sum())
        r2 = 1 - float(((y - fit) ** 2).sum()) / sst if sst > 0 else 0
        if r2 < 0.9:
            continue
        if bottom:
            ext = float(y.min())
            rim = float(y[:8].max())
            depth = (rim - ext) / rim
            if depth < 0.10 or last < ext * 1.03:
                continue
            zone = float((y <= ext + 0.3 * (rim - ext)).mean())
        else:
            ext = float(y.max())
            rim = float(y[:8].min())
            depth = (ext - rim) / ext
            if depth < 0.10 or last > ext * 0.97:
                continue
            zone = float((y >= ext - 0.3 * (ext - rim)).mean())
        if zone < 0.30:
            continue
        cross = _first_cross(c[-ln:], rim, bottom, int(xv * ln))
        if cross is None:
            state = "f"
            if (bottom and last > rim) or ((not bottom) and last < rim):
                continue
        else:
            if ln - 1 - cross > 5:
                continue
            if (bottom and last <= rim) or ((not bottom) and last >= rim):
                continue
            state = "c"
        if bottom and state == "c" and last > rim * 1.08:
            continue
        if (not bottom) and state == "c" and last < rim * 0.92:
            continue
        tgt = rim + (rim - ext) if bottom else rim - (ext - rim)
        pts = [(n - ln + int(t * (ln - 1)), float(np.polyval(co, t))) for t in np.linspace(0, 1, 12)]
        lines = [(pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1], "s") for i in range(len(pts) - 1)] + [(n - ln, rim, n - 1, rim, "t")]
        r = _make(n, "rbot" if bottom else "rtop", state, rim, tgt, ext, 0.4 + 0.5 * r2, lines)
        if best is None or r2 > best[0]:
            best = (r2, r)
    return best[1] if best else None


def _cup(c, piv):
    n, last = len(c), float(c[-1])
    best = None
    for p in piv:
        if p[2] != "H" or not (n - 130 <= p[0] <= n - 35):
            continue
        iL, rim = p[0], p[1]
        iB = iL + int(np.argmin(c[iL:]))
        depth = (rim - c[iB]) / rim
        if not (0.15 <= depth <= 0.40) or iB - iL < 10 or n - iB < 14:
            continue
        iR = iB + int(np.argmax(c[iB:n - 4]))
        rr = float(c[iR])
        if iR - iB < 10 or iR - iL < 30 or rr < rim * 0.93 or rr > rim * 1.05:
            continue
        y = c[iL:iR + 1]
        x = np.linspace(0, 1, len(y))
        co = np.polyfit(x, y, 2)
        if co[0] <= 0:
            continue
        sst = float(((y - y.mean()) ** 2).sum())
        r2 = 1 - float(((y - np.polyval(co, x)) ** 2).sum()) / sst if sst > 0 else 0
        if r2 < 0.8:
            continue
        hlow = float(c[iR:].min())
        if (rr - hlow) / (rr - c[iB]) > 0.4 or n - 1 - iR < 5:
            continue
        cross = _first_cross(c, rr, True, iR + 1)
        if cross is None:
            state = "f"
        else:
            if n - 1 - cross > 5 or last <= rr or last > rr * 1.08:
                continue
            state = "c"
        r = _make(n, "cup", state, rr, rr + (rim - c[iB]), hlow, 0.4 + 0.5 * r2,
                  [(iL, rim, iB, float(c[iB]), "s"), (iB, float(c[iB]), iR, rr, "s"), (iR, rr, n - 1, rr, "t")])
        if best is None or r2 > best[0]:
            best = (r2, r)
    return best[1] if best else None


# ------------------------------------------------------------------ public


def _triple(c, piv, bottom):
    """Three turning points at about the same level with two opposite turns between them (version 3.4)."""
    n, last = len(c), float(c[-1])
    typ = "L" if bottom else "H"
    P = [p for p in piv if p[0] >= n - 120]
    if len(P) < 5:
        return None
    seq = P[-5:] if P[-1][2] == typ else P[-6:-1] if len(P) >= 6 else None
    if not seq or len(seq) < 5 or seq[0][2] != typ:
        return None
    a, m1, b, m2, d = seq
    lv = [a[1], b[1], d[1]]
    ref = min(lv) if bottom else max(lv)
    if (max(lv) - min(lv)) / ref > 0.02:
        return None
    nk = max(m1[1], m2[1]) if bottom else min(m1[1], m2[1])
    depth = abs(nk - ref) / ref
    sdv = float(np.std(np.diff(np.log(c))))
    if depth < 0.08 or depth < 1.2 * sdv * np.sqrt(d[0] - a[0]) or not (20 <= d[0] - a[0] <= 110) or n - 1 - d[0] > 45:
        return None
    cross = _first_cross(c, nk, bottom, d[0] + 1)
    if cross is None:
        if bottom and last < ref * 0.985:
            return None
        if (not bottom) and last > ref * 1.015:
            return None
        state = "f"
    else:
        if n - 1 - cross > 5 or (bottom and last <= nk) or ((not bottom) and last >= nk):
            return None
        state = "c"
    height = abs(nk - sum(lv) / 3)
    tgt = nk + height if bottom else nk - height
    lines = [(a[0], a[1], m1[0], m1[1], "s"), (m1[0], m1[1], b[0], b[1], "s"), (b[0], b[1], m2[0], m2[1], "s"), (m2[0], m2[1], d[0], d[1], "s"), (a[0], nk, n - 1, nk, "t")]
    return _make(n, "tbot" if bottom else "ttop", state, nk, tgt, ref, 0.8, lines)


def _rect(c, piv):
    """Rectangle: price bounces between a flat ceiling and a flat floor, at least two touches on each."""
    n, last = len(c), float(c[-1])
    P = [p for p in piv[:-1] if p[0] >= n - 80]
    H = [p for p in P if p[2] == "H"][-4:]
    L = [p for p in P if p[2] == "L"][-4:]
    if len(H) < 2 or len(L) < 2 or len(H) + len(L) < 4:
        return None
    hh, ll = [p[1] for p in H], [p[1] for p in L]
    top, bot = float(np.mean(hh)), float(np.mean(ll))
    if (max(hh) - min(hh)) / top > 0.03 or (max(ll) - min(ll)) / bot > 0.03:
        return None
    s0 = min(H[0][0], L[0][0])
    height = top - bot
    if n - 1 - s0 < 20 or not (0.05 <= height / bot <= 0.25):
        return None
    seg = c[s0:n - 3]
    if (seg > top * 1.02).any() or (seg < bot * 0.98).any():
        return None
    prior = float(c[s0] / c[max(0, s0 - 30)] - 1)
    bias = "u" if prior >= 0.06 else "d" if prior <= -0.06 else "e"
    lines = [(s0, top, n - 1, top, "t"), (s0, bot, n - 1, bot, "t")]
    conf = 0.5 + 0.1 * (len(H) + len(L) - 4)
    if last > top:
        if last > top * 1.08 or bias == "d":
            return None
        return _make(n, "rect", "c", top, top + height, bot, conf, lines, "u")
    if last < bot:
        if last < bot * 0.92 or bias == "u":
            return None
        return _make(n, "rect", "c", bot, bot - height, top, conf, lines, "d")
    if bias == "d":
        return _make(n, "rect", "f", bot, bot - height, top, conf, lines, "d")
    return _make(n, "rect", "f", top, top + height, bot, conf, lines, "u" if bias == "u" else "e")


def _pennant(c):
    """Pennant: a sharp move (the pole) followed by a small, tightening pause."""
    n, last = len(c), float(c[-1])
    sd = float(np.std(np.diff(np.log(c))))
    for k in range(8, 21):
        base = n - 1 - k
        if base < 20:
            break
        for pl in (8, 12, 16, 20):
            p0 = base - pl
            if p0 < 0:
                continue
            pole = c[base] / c[p0] - 1
            if abs(pole) < max(0.12, 3.0 * sd * np.sqrt(pl)):
                continue
            seg = c[base:]
            h1, h2 = seg[:k // 2 + 1], seg[k // 2:]
            r1, r2 = float(h1.max() - h1.min()), float(h2.max() - h2.min())
            hi, lo = float(seg.max()), float(seg.min())
            if r1 <= 0 or r2 > 0.6 * r1 or (hi - lo) > 0.45 * abs(c[base] - c[p0]):
                continue
            up = pole > 0
            if (up and lo < c[base] - 0.5 * (c[base] - c[p0])) or ((not up) and hi > c[base] + 0.5 * (c[p0] - c[base])):
                continue
            height = abs(c[base] - c[p0])
            lines = [(p0, c[p0], base, c[base], "s"), (base, hi, n - 1, hi - 0.6 * (hi - lo) * 0, "t"), (base, lo, n - 1, lo, "t")]
            trig = hi if up else lo
            if (up and last > hi) or ((not up) and last < lo):
                if abs(last / trig - 1) > 0.08:
                    continue
                return _make(n, "bpen" if up else "rpen", "c", trig, trig + height if up else trig - height, lo if up else hi, 0.6, lines)
            if lo * 0.99 <= last <= hi * 1.01:
                return _make(n, "bpen" if up else "rpen", "f", trig, trig + height if up else trig - height, lo if up else hi, 0.6, lines)
    return None


# ------------------------------------------------------------ added in 3.8: more shapes

def _lines_from(P, n):
    return [(P[i][0], P[i][1], P[i + 1][0], P[i + 1][1], "s") for i in range(len(P) - 1)]


def _prior(c, i, back=30):
    return float(c[i] / c[max(0, i - back)] - 1)


def _diamond(c, piv, top):
    n, last = len(c), float(c[-1])
    P = [q for q in piv[:-1] if q[0] >= n - 100]
    if len(P) < 7:
        return None
    Q = P[-8:] if len(P) >= 8 else P[-7:]
    sw = [abs(Q[i + 1][1] - Q[i][1]) for i in range(len(Q) - 1)]
    m = int(np.argmax(sw))
    if m < 2 or m > len(sw) - 3:
        return None
    if not all(sw[i + 1] >= sw[i] for i in range(m)) or not all(sw[i + 1] <= sw[i] for i in range(m, len(sw) - 1)):
        return None
    if sw[0] > 0.75 * sw[m] or sw[-1] > 0.6 * sw[m]:
        return None
    hi, lo = max(q[1] for q in Q), min(q[1] for q in Q)
    if (hi - lo) / lo < 0.10 or not (30 <= Q[-1][0] - Q[0][0] <= 95) or n - 1 - Q[-1][0] > 25:
        return None
    pr = _prior(c, Q[0][0])
    if (top and pr < 0.06) or ((not top) and pr > -0.06):
        return None
    lows, highs = [q[1] for q in Q if q[2] == "L"], [q[1] for q in Q if q[2] == "H"]
    if top:
        trig, stop = min(lows[-2:]), max(highs[-2:])
        cross = _first_cross(c, trig, False, Q[-1][0] + 1)
    else:
        trig, stop = max(highs[-2:]), min(lows[-2:])
        cross = _first_cross(c, trig, True, Q[-1][0] + 1)
    if cross is None:
        state = "f"
        if (top and last < trig * 0.97) or ((not top) and last > trig * 1.03):
            return None
    else:
        if n - 1 - cross > 5:
            return None
        state = "c"
    tgt = trig - (hi - lo) if top else trig + (hi - lo)
    lines = _lines_from(Q, n) + [(Q[-2][0], trig, n - 1, trig, "t")]
    return _make(n, "dmt" if top else "dmb", state, trig, tgt, stop, 0.5, lines)


def _broaden(c, piv):
    """Highs getting higher while lows get lower (megaphone), or two rising / two falling lines that spread apart."""
    n, last = len(c), float(c[-1])
    P = [q for q in piv[:-1] if q[0] >= n - 100]
    H, L = [q for q in P if q[2] == "H"][-3:], [q for q in P if q[2] == "L"][-3:]
    if len(H) < 3 or len(L) < 3:
        return None
    s0 = min(H[0][0], L[0][0])
    if n - 1 - max(H[-1][0], L[-1][0]) > 25 or n - 1 - s0 < 25:
        return None
    fh, fl = _fit(H), _fit(L)
    if not fh or not fl:
        return None
    (sh, bh), (sl, bl) = fh, fl
    x = n - 1
    up_end, lo_end = sh * x + bh, sl * x + bl
    wid0 = (sh * s0 + bh) - (sl * s0 + bl)
    wid1 = up_end - lo_end
    ref = float(np.mean([q[1] for q in H + L]))
    if wid0 <= 0 or wid1 < 1.35 * wid0 or wid1 / ref < 0.08:
        return None
    # each swing must be bigger than the one before
    if not (H[1][1] > H[0][1] and H[2][1] > H[1][1] and L[1][1] < L[0][1] and L[2][1] < L[1][1]) and not (sh > 0 and sl > 0 and sh > 1.3 * sl) and not (sh < 0 and sl < 0 and sl < 1.3 * sh):
        return None
    if (up_end - lo_end) <= 0 or last > up_end * 1.03 or last < lo_end * 0.97:
        return None
    height = wid1
    lines = [(s0, sh * s0 + bh, n - 1, up_end, "s"), (s0, sl * s0 + bl, n - 1, lo_end, "s")]
    hv, lv = [q[1] for q in H], [q[1] for q in L]
    if sh > 0 and sl > 0:
        if not (hv[0] < hv[1] < hv[2] and lv[0] < lv[1] < lv[2]):
            return None
        return _make(n, "abw", "f", lo_end, lo_end - height * 0.5, up_end, 0.5, lines)
    if sh < 0 and sl < 0:
        if not (hv[0] > hv[1] > hv[2] and lv[0] > lv[1] > lv[2]):
            return None
        return _make(n, "dbw", "f", up_end, up_end + height * 0.5, lo_end, 0.5, lines)
    pr = _prior(c, s0)
    bias = "d" if pr > 0.05 else "u" if pr < -0.05 else "e"
    if bias == "u":
        return _make(n, "mega", "f", up_end, up_end + height * 0.5, lo_end, 0.45, lines, "u")
    return _make(n, "mega", "f", lo_end, lo_end - height * 0.5, up_end, 0.45, lines, bias)


def _chan(c, piv):
    """Two parallel lines sloping the same way, with at least three touches on one and two on the other."""
    n, last = len(c), float(c[-1])
    P = [q for q in piv[:-1] if q[0] >= n - 100]
    H, L = [q for q in P if q[2] == "H"][-4:], [q for q in P if q[2] == "L"][-4:]
    if len(H) < 3 or len(L) < 3 and len(H) + len(L) < 5 or len(L) < 2:
        return None
    s0 = min(H[0][0], L[0][0])
    if n - 1 - s0 < 30 or n - 1 - max(H[-1][0], L[-1][0]) > 20:
        return None
    fh, fl = _fit(H), _fit(L)
    if not fh or not fl:
        return None
    (sh, bh), (sl, bl) = fh, fl
    ref = float(np.mean(c[s0:]))
    slope = (sh + sl) / 2 / ref * 100
    if abs(slope) < 0.12 or sh * sl <= 0 or abs(sh - sl) > 0.25 * max(abs(sh), abs(sl)):
        return None
    for q in H:
        if abs(q[1] - (sh * q[0] + bh)) / ref > 0.025:
            return None
    for q in L:
        if abs(q[1] - (sl * q[0] + bl)) / ref > 0.025:
            return None
    x = n - 1
    up_end, lo_end = sh * x + bh, sl * x + bl
    width = up_end - lo_end
    if not (0.05 <= width / ref <= 0.25):
        return None
    seg = c[s0:]
    xs = np.arange(s0, n)
    if (seg > sh * xs + bh + 0.03 * ref).any() or (seg < sl * xs + bl - 0.03 * ref).any():
        return None
    lines = [(s0, sh * s0 + bh, n - 1, up_end, "s"), (s0, sl * s0 + bl, n - 1, lo_end, "s")]
    if slope > 0:
        return _make(n, "chup", "f", up_end, up_end + width, lo_end, 0.55, lines)
    return _make(n, "chdn", "f", lo_end, lo_end - width, up_end, 0.55, lines)


def _island(c):
    """A jump of 4% or more, a few days at the new level, then a jump back (closing prices only, so gaps are approximated)."""
    n, last = len(c), float(c[-1])
    r = c[1:] / c[:-1] - 1
    for up in (True, False):
        j2 = [i for i in range(n - 12, n - 1) if (r[i] <= -0.04 if up else r[i] >= 0.04)]
        for k in j2[::-1]:                      # r[k] is the move from bar k to bar k+1
            for s in range(max(1, k - 9), k - 1):
                if (r[s] >= 0.04 if up else r[s] <= -0.04) and 2 <= k - s <= 9:
                    isl = c[s + 1:k + 1]
                    base = float(c[s])
                    if (up and isl.min() > base * 1.015 and c[k + 1] < base * 1.03) or ((not up) and isl.max() < base * 0.985 and c[k + 1] > base * 0.97):
                        if n - 1 - (k + 1) > 5:
                            continue
                        top = float(isl.max() if up else isl.min())
                        h = abs(top - base)
                        trig = base
                        tgt = base - h if up else base + h
                        lines = [(s, base, k + 1, base, "t"), (s + 1, float(c[s + 1]), k, float(c[k]), "s")]
                        return _make(n, "isltop" if up else "islbot", "c", trig, tgt, top, 0.55, lines)
    return None


def _vshape(c, top):
    n, last = len(c), float(c[-1])
    seg = c[-40:]
    i = int(np.argmax(seg)) if top else int(np.argmin(seg))
    ext = float(seg[i])
    i += n - len(seg)
    if n - 1 - i > 10 or n - 1 - i < 3:
        return None
    b0 = max(0, i - 12)
    start = float(c[b0:i].max()) if not top else float(c[b0:i].min())
    mv_in = (ext / start - 1) if top else (start / ext - 1)
    if mv_in < 0.15:
        return None
    mv_out = (ext / last - 1) if top else (last / ext - 1)
    if mv_out < 0.5 * mv_in * 0.5 or mv_out < 0.07:
        return None
    if top and last > ext * 0.97 or (not top) and last < ext * 1.03:
        return None
    jb = int(np.argmax(c[b0:i])) + b0 if not top else int(np.argmin(c[b0:i])) + b0
    trig = start
    height = abs(start - ext)
    tgt = start - height if top else start + height
    state = "c" if ((not top and last > trig) or (top and last < trig)) else "f"
    return _make(n, "vtop" if top else "vbot", state, trig, tgt, ext, 0.5, [(jb, start, i, ext, "s"), (i, ext, n - 1, last, "s"), (jb, trig, n - 1, trig, "t")])


def _adam_eve(c, piv, bottom):
    """A double bottom (or top) whose first extreme is a sharp spike and whose second is a wide, rounded turn."""
    d = _double(c, piv, bottom)
    if not d:
        return None
    n = len(c)
    typ = "L" if bottom else "H"
    tri = piv[-3:] if piv[-1][2] == typ else piv[-4:-1]
    if len(tri) < 3 or tri[0][2] != typ:
        return None
    a, e = tri[0], tri[2]

    def width(i):
        lv, k = c[i], 0
        for j in range(i, max(0, i - 15), -1):
            if abs(c[j] / lv - 1) > 0.02:
                break
            k += 1
        for j in range(i + 1, min(n, i + 16)):
            if abs(c[j] / lv - 1) > 0.02:
                break
            k += 1
        return k
    if width(a[0]) <= 3 and width(e[0]) >= 6:
        out = dict(d)
        out["key"], out["name"] = ("adam", CATALOG["adam"][0]) if bottom else ("aetop", CATALOG["aetop"][0])
        out["conf"] = min(1.0, d["conf"] + 0.1)
        return out
    return None


def _drives(c, piv, top):
    n = len(c)
    P = [q for q in piv[:-1] if q[0] >= n - 110]
    want = ["L", "H", "L", "H", "L", "H"] if top else ["H", "L", "H", "L", "H", "L"]
    for end in (len(P), len(P) - 1):
        seq = P[end - 6:end] if end >= 6 else None
        if seq and [q[2] for q in seq] == want:
            break
    else:
        return None
    v = [q[1] for q in seq]
    if top:
        d1, d2, d3 = v[1] - v[0], v[3] - v[2], v[5] - v[4]
        c1, c2 = v[1] - v[2], v[3] - v[4]
        ok = v[1] < v[3] < v[5] and v[2] < v[4]
    else:
        d1, d2, d3 = v[0] - v[1], v[2] - v[3], v[4] - v[5]
        c1, c2 = v[2] - v[1], v[4] - v[3]
        ok = v[1] > v[3] > v[5] and v[2] > v[4]
    if not ok or min(d1, d2, d3) <= 0 or min(c1, c2) <= 0:
        return None
    if max(d1, d2, d3) / min(d1, d2, d3) > 1.5:
        return None
    if not (0.3 <= c1 / d1 <= 0.85 and 0.3 <= c2 / d2 <= 0.85):
        return None
    if n - 1 - seq[-1][0] > 12 or seq[-1][0] - seq[0][0] > 100 or abs(v[5] / v[0] - 1) < 0.10:
        return None
    trig = v[4]
    last = float(c[-1])
    if (top and last < trig * 0.96) or ((not top) and last > trig * 1.04):
        return None
    state = "c" if ((top and last < trig) or ((not top) and last > trig)) else "f"
    tgt = v[0] if top else v[0]
    stop = v[5]
    lines = _lines_from(seq, n) + [(seq[4][0], trig, n - 1, trig, "t")]
    return _make(n, "drvtop" if top else "drvbot", state, trig, tgt, stop, 0.55, lines)


HARM = {  # key: (AB/XA range, BC/AB range, CD/BC range, AD/XA target)
    "gart": ((0.58, 0.66), (0.382, 0.886), (1.13, 1.618), 0.786),
    "bat": ((0.382, 0.5), (0.382, 0.886), (1.618, 2.618), 0.886),
    "bfly": ((0.74, 0.82), (0.382, 0.886), (1.618, 2.24), 1.27),
    "crab": ((0.382, 0.618), (0.382, 0.886), (2.24, 3.618), 1.618),
}


def _harmonic(c, piv):
    n, last = len(c), float(c[-1])
    P = [q for q in piv if q[0] >= n - 110]
    if len(P) < 5:
        return None
    for end in (len(P), len(P) - 1):
        if end < 5:
            continue
        X, A, B, C, D = P[end - 5:end]
        if n - 1 - D[0] > 6 or D[0] - X[0] > 105:
            continue
        xa, ab, bc, cd, ad = A[1] - X[1], B[1] - A[1], C[1] - B[1], D[1] - C[1], D[1] - A[1]
        if xa == 0 or ab == 0 or bc == 0:
            continue
        bull = X[2] == "L"
        if abs(xa) / min(X[1], A[1]) < 0.06:
            continue
        r1, r2, r3, r4 = abs(ab / xa), abs(bc / ab), abs(cd / bc), abs(ad / xa) if bull else abs((D[1] - A[1]) / xa)
        # AD/XA measured from A back toward X: retracement of XA
        r4 = abs((A[1] - D[1]) / xa)
        for key, (rg1, rg2, rg3, tg4) in HARM.items():
            if rg1[0] - 0.03 <= r1 <= rg1[1] + 0.03 and rg2[0] <= r2 <= rg2[1] and rg3[0] - 0.05 <= r3 <= rg3[1] + 0.05 and abs(r4 - tg4) <= 0.07:
                if bull and not (D[2] == "L"):
                    continue
                if (not bull) and not (D[2] == "H"):
                    continue
                trig = D[1] + (0.382 if bull else -0.382) * abs(C[1] - D[1]) * (1 if bull else 1)
                trig = D[1] + 0.382 * (C[1] - D[1])
                tgt = D[1] + 0.618 * (C[1] - D[1])
                stop = D[1] - 0.1 * abs(xa) if bull else D[1] + 0.1 * abs(xa)
                lines = _lines_from([X, A, B, C, D], n)
                return _make(n, key, "f", trig, tgt, stop, 0.5, lines, "u" if bull else "d")
    return None


def find_patterns(close):
    """All patterns found in the last ~140 closes, best first. [] when there is not enough history."""
    c = np.asarray(close, dtype=float)[-WIN:]
    n = len(c)
    if n < 60 or not np.isfinite(c).all() or (c <= 0).any():
        return []
    sd = float(np.std(np.diff(np.log(c))))
    piv = zigzag(c, max(0.03, 2.0 * sd))
    found = []
    for fn in (lambda: _double(c, piv, True), lambda: _double(c, piv, False), lambda: _hns(c, piv, True), lambda: _hns(c, piv, False),
               lambda: _channel(c, piv), lambda: _flag(c), lambda: _stairs(c, piv), lambda: _rounded(c, True), lambda: _rounded(c, False), lambda: _cup(c, piv),
               lambda: _triple(c, piv, True), lambda: _triple(c, piv, False), lambda: _rect(c, piv), lambda: _pennant(c),
               lambda: _diamond(c, piv, True), lambda: _diamond(c, piv, False), lambda: _broaden(c, piv), lambda: _chan(c, piv), lambda: _island(c),
               lambda: _vshape(c, True), lambda: _vshape(c, False), lambda: _adam_eve(c, piv, True), lambda: _adam_eve(c, piv, False),
               lambda: _drives(c, piv, True), lambda: _drives(c, piv, False), lambda: _harmonic(c, piv)):
        try:
            r = fn()
        except Exception:
            r = None
        if r:
            found.append(r)
    ks = set(r['key'] for r in found)
    if 'adam' in ks:
        found = [r for r in found if r['key'] != 'dbot']
    if 'aetop' in ks:
        found = [r for r in found if r['key'] != 'dtop']
    found.sort(key=lambda r: -(r["conf"] + (0.2 if r["state"] == "c" else 0) - (0.3 if r["key"].startswith("stair") else 0)))
    return found


def compact(p, dec=4):
    """One pattern as a short list for the page: [key, bias, state, trigger, target, stop, confidence, lines]."""
    if not p:
        return None
    r = lambda x: None if x is None else round(float(x), dec)
    return [p["key"], p["bias"], p["state"], r(p["trig"]), r(p["tgt"]), r(p["stop"]), round(p["conf"], 2), p["lines"]]


def history_sample(series_list, step=5, back=300, hor=(10, 21)):
    """Run the finder on past days of many stocks and see what followed. series_list: arrays of closes.

    Returns {group: dict(n, f10, f21, up10, up21)} where group is 'none', 'stair', or bias+state ('uf', 'uc', 'df', 'dc', 'ef').
    """
    rows, bykey = [], {}
    h1, h2 = hor
    for c in series_list:
        c = np.asarray(c, float)
        n = len(c)
        for t in range(max(WIN, n - back), n - h2 - 1, step):
            ps = find_patterns(c[:t + 1])
            top = ps[0] if ps else None
            g = "none" if not top else "stair" if top["key"].startswith("stair") else top["bias"] + top["state"]
            rows.append((g, c[t + h1] / c[t] - 1, c[t + h2] / c[t] - 1))
            if top and top.get("tgt") is not None and top["bias"] in ("u", "d"):
                fut = c[t + 1:t + h2 + 1]
                lo_ = c[t]
                kk = top["key"] if CATALOG[top["key"]][1] != "e" else top["key"] + "." + top["bias"]
                if top["bias"] == "u" and top["tgt"] > lo_ * 1.005:
                    fr_ = (fut.max() - lo_) / (top["tgt"] - lo_)
                    bykey.setdefault(kk, []).append(("u", fr_, c[t + h2] / lo_ - 1, top["tgt"] / lo_ - 1))
                elif top["bias"] == "d" and top["tgt"] < lo_ * 0.995:
                    fr_ = (lo_ - fut.min()) / (lo_ - top["tgt"])
                    bykey.setdefault(kk, []).append(("d", fr_, c[t + h2] / lo_ - 1, top["tgt"] / lo_ - 1))
    out = {}
    out["_keys"] = {}
    for k, v in bykey.items():
        a = np.array([x[1:] for x in v], float)
        out["_keys"][k] = dict(n=int(len(a)), bias=v[0][0], reach=float((a[:, 0] >= 1).mean()), near=float(((a[:, 0] >= 0.8) & (a[:, 0] < 1)).mean()),
                               moved=float((a[:, 1] > 0).mean() if v[0][0] == "u" else (a[:, 1] < 0).mean()), tg=float(np.median(np.abs(a[:, 2]))))
    for g in sorted(set(r[0] for r in rows)):
        a = np.array([(r[1], r[2]) for r in rows if r[0] == g])
        out[g] = dict(n=int(len(a)), f10=float(a[:, 0].mean()), f21=float(a[:, 1].mean()), up10=float((a[:, 0] > 0).mean()), up21=float((a[:, 1] > 0).mean()))
    return out
