"""AI methods (added in version 4.0). Plain numpy, no outside service.

"AI" here means statistical machine learning that this site trains itself, every run, on real past prices:

  1. Learned model: a logistic regression over about 16 chart measurements per stock-day. It learns which mixes of
     closeness to the high, squeeze, trend, volume, momentum and so on were followed by a breakout, a swing-trade win
     or a good next day.
  2. Look-alike days: the 150 past days (of any stock) whose measurements are closest to today's. What happened next
     to those days gives a second opinion and a price range (the 25th, 50th and 75th percentile of their next 10 days).

The two are averaged. Every claim is then tested on days the models never saw (see evaluate), next to the site's own
rule-based scores, so the Track record can show whether the AI methods did better, the same or worse.
"""
import warnings

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore", category=RuntimeWarning)

H = 10                  # trading days ahead for breakout, swing and price range
K = 150                 # look-alike neighbours
STEP = 3                # use every 3rd day as a training sample
FEATS = ["gap", "rng", "pos", "squeeze", "vr5", "rsi", "macdh", "trend", "mom20", "mom60", "d50", "adm", "ret1z", "ret5", "score", "outlook"]
PH = {
    "gap": ("far below its 20-day high", "very close to its 20-day high"), "rng": ("a wide recent range", "a tight recent range"),
    "pos": ("near the top of its range", "near the bottom of its range"), "squeeze": ("choppy recent prices", "price squeezed quiet"),
    "vr5": ("volume picking up", "volume drying up"), "rsi": ("strong RSI", "weak RSI"), "macdh": ("rising MACD momentum", "falling MACD momentum"),
    "trend": ("an uptrend", "no uptrend"), "mom20": ("up over 20 days", "down over 20 days"), "mom60": ("up over 3 months", "down over 3 months"),
    "d50": ("above its 50-day average", "below its 50-day average"), "adm": ("big daily moves", "calm daily moves"),
    "ret1z": ("a big gain today", "a dip today"), "ret5": ("up this week", "down this week"),
    "score": ("a high breakout score", "a low breakout score"), "outlook": ("a positive chart outlook", "a negative chart outlook"),
}


def _ff(x, lo, hi, fill=0.0):
    return np.clip(np.nan_to_num(np.asarray(x, float), nan=fill, posinf=hi, neginf=lo), lo, hi)


def samples(sym, fr, bs=None):
    """Feature rows and outcome labels for one stock. fr: readiness frame. bs: buy-low score series (or None)."""
    c = fr["close"].to_numpy(float)
    n = len(c)
    if n < 160:
        return None
    s = pd.Series(c)
    adm = s.pct_change().rolling(20).std().to_numpy()
    admc = np.clip(np.nan_to_num(adm, nan=0.02), 0.004, 0.15)
    adm60 = s.pct_change().rolling(60).std().to_numpy()
    admL = np.clip(np.nan_to_num(adm60, nan=0.02), 0.004, 0.15)      # labels use the steadier 60-day figure
    hi, lo = fr["hi"].to_numpy(float), fr["lo"].to_numpy(float)
    gap = fr["gap"].to_numpy(float)
    rngv = (hi - lo) / c
    pos = (c - lo) / np.where(hi > lo, hi - lo, np.nan)
    s50 = fr["s50"].to_numpy(float)
    F = dict(
        gap=_ff(gap, -0.15, 0.3), rng=_ff(rngv, 0, 0.6), pos=_ff(pos, -0.5, 1.5, 0.5), squeeze=_ff(fr["rank"].to_numpy(float), 0, 1, 0.5),
        vr5=np.log(_ff(fr["vr5"].to_numpy(float), 0.2, 5, 1.0)), rsi=_ff(fr["rsi"].to_numpy(float) / 100, 0, 1, 0.5),
        macdh=_ff(fr["hist"].to_numpy(float) / c / admc, -3, 3), trend=fr["p_trend"].to_numpy(float) / 20,
        mom20=_ff(s.pct_change(20).to_numpy(), -0.5, 0.5), mom60=_ff(s.pct_change(60).to_numpy(), -1, 1), d50=_ff(c / s50 - 1, -0.5, 0.5),
        adm=_ff(adm, 0, 0.15, 0.02), ret1z=_ff(s.pct_change().to_numpy() / admc, -5, 5), ret5=_ff(s.pct_change(5).to_numpy() / admc, -8, 8),
        score=fr["score"].to_numpy(float) / 100, outlook=fr["outlook"].to_numpy(float) / 5)
    # outcomes
    fmax = pd.Series(c[::-1]).rolling(H, min_periods=H).max().to_numpy()[::-1]
    fmax = np.r_[fmax[1:], np.nan]
    y_brk = np.where((gap >= 0) & (gap <= 0.15) & np.isfinite(fmax), (fmax > hi).astype(float), np.nan)
    up, dn = c * (1 + 2.5 * admL), c * (1 - 1.5 * admL)
    y_sw = np.full(n, np.nan)
    done = np.zeros(n, bool)
    win = np.zeros(n, bool)
    for k in range(1, H + 1):
        fut = np.r_[c[k:], np.full(k, np.nan)]
        u, d = (fut >= up) & ~done, (fut <= dn) & ~done
        win |= u
        done |= u | d
    valid = np.r_[np.ones(n - H, bool), np.zeros(H, bool)]
    y_sw = np.where(valid, win.astype(float), np.nan)
    nxt = np.r_[c[1:], np.nan]
    y_day = np.where(np.isfinite(nxt), (nxt / c - 1 >= 1.0 * admL).astype(float), np.nan)
    r10 = np.r_[c[H:], np.full(H, np.nan)] / c - 1
    idx = np.arange(120, n, STEP)
    if idx[-1] != n - 1:
        idx = np.r_[idx, n - 1]
    dates = np.arange(n) - (n - 1)          # trading days before the latest day (every stock ends on the same day)
    out = {k: F[k][idx].astype(np.float32) for k in FEATS}
    out.update(y_brk=y_brk[idx], y_sw=y_sw[idx], y_day=y_day[idx], r10=r10[idx], date=dates[idx], price=c[idx], adm=admc[idx],
               h_score=fr["score"].to_numpy(float)[idx], h_vr5=_ff(fr["vr5"].to_numpy(float), 0, 20, 1.0)[idx],
               h_bs=(np.nan_to_num(bs.reindex(fr.index).to_numpy(float), nan=0.0)[idx] if bs is not None else np.zeros(len(idx))),
               last=(idx == n - 1))
    out["sym"] = np.array([sym] * len(idx))
    return out


def _stack(parts):
    keys = parts[0].keys()
    return {k: np.concatenate([p[k] for p in parts]) for k in keys}


def _sig(z):
    return 1 / (1 + np.exp(-np.clip(z, -30, 30)))


class Logit:
    def fit(self, X, y, l2=20.0, iters=14):
        self.mu, self.sd = X.mean(0), X.std(0) + 1e-6
        Z = np.clip((X - self.mu) / self.sd, -5, 5)
        Z = np.c_[np.ones(len(Z)), Z].astype(np.float64)
        w = np.zeros(Z.shape[1])
        R = l2 * np.eye(Z.shape[1])
        R[0, 0] = 0
        for _ in range(iters):
            p = _sig(Z @ w)
            Wt = p * (1 - p) + 1e-6
            g = Z.T @ (p - y) + R @ w
            Hs = (Z * Wt[:, None]).T @ Z + R
            step = np.linalg.solve(Hs, g)
            w -= step
            if np.abs(step).max() < 1e-5:
                break
        self.w = w
        return self

    def z(self, X):
        return np.clip((X - self.mu) / self.sd, -5, 5)

    def predict(self, X):
        return _sig(self.z(X) @ self.w[1:] + self.w[0])

    def why(self, x, top=2):
        z = self.z(x[None, :])[0]
        contrib = z * self.w[1:]
        order = np.argsort(-contrib)
        out = []
        for j in order[:top]:
            if contrib[j] > 0.08:
                out.append(PH[FEATS[j]][0 if z[j] > 0 else 1])
        return out


def _knn(Xb, Xq, k=K, chunk=250):
    """Indices of the k nearest rows of Xb (already standardised) for every row of Xq."""
    Xb32, nb = Xb.astype(np.float32), (Xb.astype(np.float32) ** 2).sum(1)
    out = np.empty((len(Xq), k), np.int32)
    for a in range(0, len(Xq), chunk):
        q = Xq[a:a + chunk].astype(np.float32)
        d = (q ** 2).sum(1)[:, None] + nb[None, :] - 2 * q @ Xb32.T
        out[a:a + chunk] = np.argpartition(d, k, axis=1)[:, :k]
    return out


def _nanmean_rows(v, idx):
    a = v[idx]
    cnt = np.isfinite(a).sum(1)
    return np.where(cnt >= 30, np.nanmean(np.where(np.isfinite(a), a, np.nan), axis=1), np.nan)


def _pct(v, idx, q):
    return np.nanpercentile(np.where(np.isfinite(v[idx]), v[idx], np.nan), q, axis=1)


def evaluate(D, log=print):
    """Train on the older 60% of days, score the newer 40% the models never saw, compare with the site's own rules."""
    dates = np.unique(D["date"])
    if len(dates) < 120:
        return None
    cut = dates[int(len(dates) * 0.6)]
    tr = (D["date"] <= cut - 14) & ~D["last"]
    te = (D["date"] > cut) & ~D["last"]
    if tr.sum() < 5000 or te.sum() < 2000:
        return None
    X = np.column_stack([D[k] for k in FEATS]).astype(np.float64)
    rng = np.random.default_rng(7)
    te_idx = np.flatnonzero(te)
    S = rng.permutation(te_idx)[:6000]
    base_idx = rng.permutation(np.flatnonzero(tr))[:100000]
    mu, sd = X[tr].mean(0), X[tr].std(0) + 1e-6
    Zb = np.clip((X[base_idx] - mu) / sd, -5, 5)
    Zq = np.clip((X[S] - mu) / sd, -5, 5)
    nn = _knn(Zb, Zq)
    wk = (D["date"][S] // 7)
    tasks, use = [], {}
    specs = [("brk", "Near a breakout: closed above its 20-day high within 10 trading days", [("Human: breakout score", "h_score", "human")]),
             ("sw", "Swing trade: rose 2.5 typical daily moves before falling 1.5, within 10 trading days", [("Human: breakout score", "h_score", "human"), ("Human: buy-low score", "h_bs", "human")]),
             ("day", "Day-trade watch: next day's close up at least 1 typical daily move", [("Human: relative volume", "h_vr5", "human")])]
    for key, title, humans in specs:
        yk = "y_" + key
        ok = np.isfinite(D[yk])
        trm = tr & ok
        if trm.sum() < 3000 or np.nanmean(D[yk][trm]) in (0.0, 1.0):
            continue
        m = Logit().fit(X[trm], D[yk][trm])
        pl = m.predict(X[S])
        y_all = D[yk]
        pk = _nanmean_rows(y_all[base_idx], nn)
        pc = np.where(np.isfinite(pk), (pl + pk) / 2, pl)
        y = y_all[S]
        valid = np.isfinite(y)
        if valid.sum() < 500:
            continue
        r10 = D["r10"][S]
        meths = [(n, D[c][S], "human", None) for n, c, _ in humans] + [("AI: learned model", pl, "ai", "learned"), ("AI: look-alike days", np.where(np.isfinite(pk), pk, pl), "ai", "knn"), ("AI: both combined", pc, "ai", "both")]
        base = float(y[valid].mean())
        rows = []
        for name, sc, kind, mkey in meths:
            sc_v = sc[valid]
            thr = np.quantile(sc_v, 0.9)
            pickv = sc_v >= thr
            yv, rv, wv = y[valid], r10[valid], wk[valid]
            n = int(pickv.sum())
            if n < 30:
                continue
            beat, tot = 0, 0
            for w in np.unique(wv[pickv]):
                mp, mw = pickv & (wv == w), (wv == w)
                if mp.sum() >= 4 and mw.sum() >= 20:
                    tot += 1
                    beat += yv[mp].mean() > yv[mw].mean()
            rows.append(dict(name=name, kind=kind, m=mkey, n=n, hit=float(yv[pickv].mean()), lift=float(yv[pickv].mean() / base) if base > 0 else None,
                             ret=float(np.nanmean(rv[pickv])), weeks=(float(beat / tot) if tot >= 8 else None)))
        ai_rows = [r_ for r_ in rows if r_["kind"] == "ai"]
        if ai_rows:
            best = max(ai_rows, key=lambda r_: (round(r_["hit"], 2), r_["m"] == "both"))
            best["used"] = True
            use[key] = best["m"]
        tasks.append(dict(key=key, title=title, base=dict(n=int(valid.sum()), hit=base, ret=float(np.nanmean(r10[valid]))), rows=rows))
    # price range check
    q25, q50, q75 = _pct(D["r10"][base_idx], nn, 25), _pct(D["r10"][base_idx], nn, 50), _pct(D["r10"][base_idx], nn, 75)
    r = D["r10"][S]
    v = np.isfinite(r) & np.isfinite(q50)
    drift = float(np.nanmean(D["r10"][base_idx]))
    price = dict(n=int(v.sum()), coverage=float(((r >= q25) & (r <= q75))[v].mean()), mae_ai=float(np.abs(r - q50)[v].mean()),
                 mae_zero=float(np.abs(r)[v].mean()), mae_drift=float(np.abs(r - drift)[v].mean()),
                 mae_band=float(np.abs(r - 0)[v].mean()))
    meta = dict(n_train=int(tr.sum()), n_test=int(te.sum()), test_days=int(-cut), horizon=H,
                stocks=int(len(np.unique(D["sym"]))), neighbours=K, use=use)
    return dict(meta=meta, tasks=tasks, price=price)


def score_today(D, use=None, log=print):
    """Train on every labelled day, then score the latest day of every stock. Returns {sym: row list}."""
    X = np.column_stack([D[k] for k in FEATS]).astype(np.float64)
    last = D["last"]
    L = np.flatnonzero(last)
    out = {}
    if len(L) == 0:
        return out
    lab = ~last
    mods, ps = {}, {}
    for key in ("brk", "sw", "day"):
        yk = "y_" + key
        trm = lab & np.isfinite(D[yk])
        if trm.sum() < 3000 or np.nanmean(D[yk][trm]) in (0.0, 1.0):
            continue
        mods[key] = Logit().fit(X[trm], D[yk][trm])
        ps[key] = mods[key].predict(X[L])
    if not ps:
        return out
    # look-alikes for the stocks most likely to matter
    gapv = D["gap"][L]
    cand = set()
    for key, mask in (("brk", (gapv >= 0) & (gapv <= 0.15)), ("sw", np.ones(len(L), bool)), ("day", np.ones(len(L), bool))):
        if key in ps:
            sc = np.where(mask, ps[key], -1)
            cand |= set(np.argsort(-sc)[:150].tolist())
    cand = np.array(sorted(cand))
    rng = np.random.default_rng(3)
    base_idx = rng.permutation(np.flatnonzero(lab))[:120000]
    mu, sd = X[lab].mean(0), X[lab].std(0) + 1e-6
    nn = _knn(np.clip((X[base_idx] - mu) / sd, -5, 5), np.clip((X[L[cand]] - mu) / sd, -5, 5))
    knn = {}
    for key in ps:
        knn[key] = _nanmean_rows(D["y_" + key][base_idx], nn)
    q25, q50, q75 = (_pct(D["r10"][base_idx], nn, q) for q in (25, 50, 75))
    pos_of = {int(j): i for i, j in enumerate(cand)}
    final = {}
    use = use or {}
    for key in ps:
        p = ps[key].copy()
        mode = use.get(key, "both")
        for j, i in pos_of.items():
            if np.isfinite(knn[key][i]) and mode != "learned":
                p[j] = knn[key][i] if mode == "knn" else (p[j] + knn[key][i]) / 2
        final[key] = p
    near = (gapv >= 0) & (gapv <= 0.15)
    # percentile ranks among everyone scored
    def rank(a):
        o = np.argsort(np.argsort(a))
        return o / max(1, len(a) - 1) * 100
    rk = {k: rank(v) for k, v in final.items()}
    if "brk" in final:
        r_ = np.full(len(L), np.nan)
        r_[near] = rank(final["brk"][near]) if near.sum() > 1 else 50.0
        rk["brk"] = r_
    for j, i in enumerate(L):
        sym = str(D["sym"][i])
        c = float(D["price"][i])
        adm = float(D["adm"][i])
        if j in pos_of and np.isfinite(q50[pos_of[j]]):
            a = pos_of[j]
            lo_, mid_, hi_ = c * (1 + q25[a]), c * (1 + q50[a]), c * (1 + q75[a])
            src = "k"
        else:
            band = 0.674 * adm * np.sqrt(H)
            lo_, mid_, hi_, src = c * (1 - band), c, c * (1 + band), "v"
        why = lambda key: (mods[key].why(X[i]) if key in mods else [])
        out[sym] = [round(float(final["brk"][j]), 3) if "brk" in final and near[j] else None, round(float(rk["brk"][j]), 1) if "brk" in rk and near[j] else None,
                    round(float(final["sw"][j]), 3) if "sw" in final else None, round(float(rk["sw"][j]), 1) if "sw" in rk else None,
                    round(float(final["day"][j]), 3) if "day" in final else None, round(float(rk["day"][j]), 1) if "day" in rk else None,
                    round(lo_, 4), round(mid_, 4), round(hi_, 4), src, why("brk"), why("sw")]
    return out


def run(parts, log=print):
    """parts: list of samples() dicts for liquid stocks. Returns (scores by symbol, evaluation dict or None)."""
    parts = [p for p in parts if p]
    if len(parts) < 30:
        return {}, None
    D = _stack(parts)
    try:
        ev = evaluate(D)
    except Exception as ex:
        log("AI evaluation skipped (%s: %s)" % (type(ex).__name__, ex))
        ev = None
    try:
        sc = score_today(D, (ev or {}).get("meta", {}).get("use"))
    except Exception as ex:
        log("AI scoring skipped (%s: %s)" % (type(ex).__name__, ex))
        sc = {}
    return sc, ev
