/* Breakout Watch front end. Reads window.BW (stocks.js) and window.BW_CHARTS (charts.js).
   Every number shown comes from that data; nothing is made up here. */
(function () {
  'use strict';
  var BW = window.BW || { meta: {}, cols: [], rows: [], arts: [], feeds: [], cal: null, analyst: {}, log: [] };
  var CH = window.BW_CHARTS || {};
  var META = BW.meta || {};
  var reduce = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  // ------------------------------------------------------------ helpers
  function h(tag, a) {
    var n = document.createElement(tag);
    if (a) for (var k in a) {
      var v = a[k];
      if (k === 'class') n.className = v;
      else if (k === 'text') n.textContent = v;
      else if (k.slice(0, 2) === 'on') n.addEventListener(k.slice(2), v);
      else if (v !== false && v != null) n.setAttribute(k, v);
    }
    for (var i = 2; i < arguments.length; i++) add(n, arguments[i]);
    return n;
  }
  function add(n, c) {
    if (c == null || c === false) return;
    if (Array.isArray(c)) { c.forEach(function (x) { add(n, x); }); return; }
    n.appendChild(c.nodeType ? c : document.createTextNode(String(c)));
  }
  var NS = 'http://www.w3.org/2000/svg';
  function sv(tag, a, text) {
    var n = document.createElementNS(NS, tag);
    for (var k in a) n.setAttribute(k, a[k]);
    if (text != null) n.textContent = text;
    return n;
  }
  function pct(x, d) {
    if (x == null || isNaN(x)) return '-';
    d = d == null ? 1 : d;
    if (Math.abs(x) < Math.pow(10, -d) / 2 / 100) return (0).toFixed(d) + '%';
    return (x > 0 ? '+' : '') + (x * 100).toFixed(d) + '%';
  }
  function pc0(x) { return x == null ? '-' : Math.round(x * 100) + '%'; }
  function money(x) {
    if (x == null) return '-';
    return '$' + (x >= 1000 ? x.toLocaleString('en-US', { maximumFractionDigits: 0 }) : x.toFixed(2));
  }
  function big$(x) {
    if (x == null) return '-';
    if (x >= 1e9) return '$' + (x / 1e9).toFixed(1) + 'B';
    if (x >= 1e6) return '$' + (x / 1e6).toFixed(1) + 'M';
    return '$' + Math.round(x / 1e3) + 'K';
  }
  function tone(x) { return x > 0.0005 ? 't-up' : x < -0.0005 ? 't-down' : ''; }
  function safeUrl(u) { return typeof u === 'string' && /^https?:\/\//i.test(u) ? u : ''; }
  function link(u, text) { var s = safeUrl(u); return s ? h('a', { href: s, target: '_blank', rel: 'noopener noreferrer', text: text }) : h('span', { text: text }); }
  function go(hash) { location.hash = hash; }

  // ------------------------------------------------------------ data
  var C = BW.cols || [];
  var R = (BW.rows || []).map(function (a) { var o = {}; C.forEach(function (k, i) { o[k] = a[i]; }); return o; });
  var IXR = (BW.ix || []).map(function (a) { var o = {}; C.forEach(function (k, i) { o[k] = a[i]; }); return o; });
  var BY = {};
  R.forEach(function (r) { BY[r.sym] = r; });
  IXR.forEach(function (r) { BY[r.sym] = r; });
  var M = {};
  (BW.arts || []).forEach(function (a) { (a.tickers || []).forEach(function (t) { (M[t] = M[t] || []).push(a); }); });
  var CAPS = BW.caps || {}, MOVES = BW.moves || [];
  var CAL = BW.cal && BW.cal.buckets ? BW.cal : null;
  var CALHZ = BW.cal && BW.cal.hz ? BW.cal.hz : null;

  function flagOf(r) {
    if (r.o && r.o[3] === -1) return { t: 'Breakdown', c: 'down', tip: 'Closed below the lowest close of the previous 20 days.' };
    if (r.st === 'a') return r.vr5 != null && r.vr5 >= 1.4 ? { t: 'Broke out', c: 'up', tip: 'Closed above its 20-day high on heavy volume.' } : { t: 'Possible breakout', c: 'watch', tip: 'Closed above its 20-day high, but volume is not confirming yet.' };
    if (r.gap <= 0.02) return { t: 'Near breakout', c: 'watch', tip: 'Within 2% of its 20-day high.' };
    if (r.rank <= 0.2 && r.gap <= 0.06) return { t: 'Coiling', c: 'watch', tip: 'Quiet price squeeze, within 6% of its 20-day high.' };
    return null;
  }
  function outlookOf(r) { return r.out >= 3 ? { t: 'Leaning up', c: 'up' } : r.out <= -3 ? { t: 'Leaning down', c: 'down' } : { t: 'Mixed', c: 'mixed' }; }
  function bucketFor(score) {
    if (!CAL) return null;
    for (var i = 0; i < CAL.buckets.length; i++) { var b = CAL.buckets[i]; if (score >= b.lo && score < b.hi && b.n >= 50) return b; }
    return null;
  }
  function lean(sym) {
    var a = M[sym] || [], u = 0, d = 0;
    a.forEach(function (x) { if (x.tone === 'up') u++; else if (x.tone === 'down') d++; });
    var names = Array.from(new Set(a.map(function (x) { return x.source; })));
    return { up: u, down: d, n: a.length, sites: names.length, names: names };
  }
  // ------------------------------------------------------------ chart patterns and setup stages
  // Shapes from the forex.com guide "11 chart patterns you should know". The finder (bw_patterns.py) works on closing prices.
  function mir(p) { return p.map(function (q) { return [q[0], 1 - q[1]]; }); }
  var SH = {
    stairu: [[0, .05], [.12, .3], [.22, .18], [.4, .5], [.5, .36], [.7, .75], [.8, .62], [1, .85]],
    asc: [[0, .2], [.1, .8], [.25, .3], [.4, .8], [.55, .45], [.7, .8], [.85, .6], [1, .95]],
    sym: [[0, .5], [.1, .95], [.28, .1], [.45, .8], [.6, .25], [.75, .65], [.88, .42], [1, .6]],
    bflag: [[0, .05], [.35, .8], [.45, .72], [.55, .78], [.65, .65], [.75, .72], [.85, .6], [1, .95]],
    fwedge: [[0, .9], [.1, .98], [.25, .4], [.4, .85], [.55, .35], [.7, .7], [.8, .4], [1, .85]],
    dbot: [[0, .8], [.15, .15], [.5, .65], [.75, .15], [1, .85]],
    ihns: [[0, .9], [.12, .45], [.25, .65], [.45, .05], [.65, .65], [.8, .45], [1, .85]],
    rbot: [[0, .85], [.1, .5], [.25, .22], [.5, .1], [.75, .22], [.9, .5], [1, .8]],
    cup: [[0, .8], [.1, .5], [.3, .15], [.5, .1], [.7, .2], [.85, .6], [.9, .78], [.95, .65], [1, .9]],
    tbot: [[0, .85], [.12, .15], [.28, .6], [.42, .15], [.58, .6], [.74, .15], [.9, .8], [1, .95]],
    rect: [[0, .2], [.1, .8], [.25, .2], [.4, .8], [.55, .2], [.7, .8], [.85, .2], [1, .95]],
    bpen: [[0, .05], [.3, .85], [.4, .6], [.5, .8], [.6, .66], [.7, .76], [.8, .7], [1, .95]],
    dmt: [[0, .2], [.12, .55], [.25, .4], [.38, .9], [.5, .2], [.62, .85], [.72, .4], [.82, .65], [.9, .5], [1, .3]],
    mega: [[0, .5], [.1, .6], [.2, .4], [.35, .75], [.5, .25], [.68, .9], [.85, .1], [1, .5]],
    abw: [[0, .2], [.1, .35], [.2, .25], [.35, .55], [.45, .4], [.65, .8], [.75, .55], [1, .95]],
    chup: [[0, .1], [.15, .4], [.25, .25], [.4, .55], [.5, .4], [.65, .7], [.75, .55], [1, .9]],
    isl: [[0, .3], [.2, .35], [.22, .7], [.3, .78], [.4, .72], [.5, .78], [.52, .35], [.7, .3], [1, .2]],
    vbot: [[0, .8], [.3, .5], [.5, .05], [.7, .5], [1, .85]],
    adam: [[0, .85], [.1, .4], [.15, .05], [.2, .4], [.3, .6], [.45, .3], [.6, .1], [.75, .3], [.9, .65], [1, .8]],
    drv: [[0, .1], [.15, .5], [.25, .3], [.4, .7], [.5, .5], [.65, .9], [.78, .55], [1, .3]],
    gart: [[0, .1], [.25, .9], [.45, .41], [.65, .72], [.85, .27], [1, .45]],
    bat: [[0, .1], [.25, .9], [.45, .54], [.65, .78], [.85, .19], [1, .4]],
    bfly: [[0, .25], [.25, .95], [.45, .4], [.65, .75], [.85, .06], [1, .3]],
    crab: [[0, .35], [.25, .95], [.45, .6], [.65, .85], [.85, 0], [1, .2]]
  };
  var PAT = {
    stairu: { n: 'Ascending staircase', b: 'u', k: 'Trend', y: .85, s: SH.stairu, what: 'Price keeps making higher highs and higher lows, like climbing steps.', read: 'An established uptrend. Traders try to buy the small pullbacks (the dips) instead of chasing the highs.', trig: 'There is no single trigger. The idea fails if price falls below the last higher low.' },
    staird: { n: 'Descending staircase', b: 'd', k: 'Trend', s: mir(SH.stairu), what: 'Price keeps making lower highs and lower lows.', read: 'An established downtrend. Traders sell the small rallies or stay away.', trig: 'There is no single trigger. The idea fails if price rises above the last lower high.' },
    asc: { n: 'Ascending triangle', b: 'u', k: 'Continuation', y: .8, s: SH.asc, what: 'A flat ceiling with rising lows pushing up into it.', read: 'Buyers pay more on every dip while sellers defend one price. Pressure builds, and it usually resolves upward.', trig: 'A close above the flat ceiling, ideally on higher volume.' },
    desc: { n: 'Descending triangle', b: 'd', k: 'Continuation', y: .2, s: mir(SH.asc), what: 'A flat floor with falling highs pushing down onto it.', read: 'Sellers accept less on every bounce while buyers defend one price. It usually resolves downward.', trig: 'A close below the flat floor, ideally on a volume spike.' },
    sym: { n: 'Symmetrical triangle', b: 'e', k: 'Continuation', s: SH.sym, what: 'Highs get lower and lows get higher, so price squeezes toward a point.', read: 'A pause before a move. It can break either way. If there was a trend before, that direction is slightly favored.', trig: 'A close outside either line. Wait a day or two to confirm.' },
    bflag: { n: 'Bull flag', b: 'u', k: 'Continuation', y: .8, s: SH.bflag, what: 'A sharp rise (the pole) followed by a small, tidy drift down or sideways (the flag).', read: 'A short rest in a strong run. The run often continues.', trig: 'A close above the top of the flag. The target adds the pole height to that level.' },
    rflag: { n: 'Bear flag', b: 'd', k: 'Continuation', y: .2, s: mir(SH.bflag), what: 'A sharp drop (the pole) followed by a small, tidy drift up or sideways (the flag).', read: 'A short bounce in a strong fall. The fall often continues.', trig: 'A close below the bottom of the flag. The target subtracts the pole height.' },
    fwedge: { n: 'Falling wedge', b: 'u', k: 'Reversal', y: .85, s: SH.fwedge, what: 'Both lines slope down, but the upper one falls faster, so price squeezes in.', read: 'Selling is losing steam. Often a bullish turn.', trig: 'A close above the upper line. Breaks can fail, so many wait for confirmation.' },
    rwedge: { n: 'Rising wedge', b: 'd', k: 'Reversal', y: .15, s: mir(SH.fwedge).map(function (q) { return [q[0], q[1]]; }), what: 'Both lines slope up, but the lower one rises faster, so price squeezes in.', read: 'Buying is losing steam. Often a bearish turn.', trig: 'A close below the lower line. Breaks can fail, so many wait for confirmation.' },
    dbot: { n: 'Double bottom', b: 'u', k: 'Reversal', y: .65, s: SH.dbot, what: 'Price falls to a low, bounces, falls back to about the same low, then bounces again: a W.', read: 'Sellers failed twice at the same level. A bullish turn.', trig: 'A close above the high of the bounce between the two lows (the neckline).' },
    dtop: { n: 'Double top', b: 'd', k: 'Reversal', y: .35, s: mir(SH.dbot), what: 'Price rises to a high, dips, rises back to about the same high, then falls again: an M.', read: 'Buyers failed twice at the same level. A bearish turn.', trig: 'A close below the low of the dip between the two highs (the neckline).' },
    hns: { n: 'Head and shoulders', b: 'd', k: 'Reversal', y: .35, s: mir(SH.ihns), what: 'Three peaks. The middle one (the head) is the tallest, the outer two (shoulders) are lower. A line under the two dips is the neckline.', read: 'Each push up is weaker than the last. A bearish turn.', trig: 'A close below the neckline.' },
    ihns: { n: 'Inverse head and shoulders', b: 'u', k: 'Reversal', y: .65, s: SH.ihns, what: 'Three dips. The middle one (the head) is the deepest, the outer two (shoulders) are shallower. A line over the two bounces is the neckline.', read: 'Each push down is weaker than the last. A bullish turn.', trig: 'A close above the neckline.' },
    rbot: { n: 'Rounded bottom', b: 'u', k: 'Reversal', y: .8, s: SH.rbot, what: 'A slow, smooth curve down and back up, like a bowl.', read: 'Selling fades gradually and buyers take over. A bullish turn.', trig: 'Price climbing back to the level where the bowl began.' },
    rtop: { n: 'Rounded top', b: 'd', k: 'Reversal', y: .2, s: mir(SH.rbot), what: 'A slow, smooth curve up and back down, like an upside-down bowl.', read: 'Buying fades gradually and sellers take over. A bearish turn.', trig: 'Price falling back to the level where the curve began.' },
    tbot: { n: 'Triple bottom', b: 'u', k: 'Reversal', y: .6, s: SH.tbot, what: 'Price falls to about the same low three times, with two bounces between them: a W with an extra leg.', read: 'Sellers failed three times at the same level. A bullish turn, and a stronger one than a double bottom.', trig: 'A close above the higher of the two bounces between the lows.' },
    ttop: { n: 'Triple top', b: 'd', k: 'Reversal', y: .4, s: mir(SH.tbot), what: 'Price rises to about the same high three times, with two dips between them.', read: 'Buyers failed three times at the same level. A bearish turn.', trig: 'A close below the lower of the two dips between the highs.' },
    rect: { n: 'Rectangle', b: 'e', k: 'Continuation', y: .8, s: SH.rect, what: 'Price bounces between a flat ceiling and a flat floor, touching each at least twice.', read: 'A pause. The break usually follows the trend that came before it.', trig: 'A close above the ceiling or below the floor, ideally on higher volume.' },
    bpen: { n: 'Bull pennant', b: 'u', k: 'Continuation', y: .76, s: SH.bpen, what: 'A sharp rise (the pole) followed by a small, tightening triangle.', read: 'A short rest in a strong run. Like a flag, but the pause narrows to a point.', trig: 'A close above the top of the pennant. The target adds the pole height.' },
    rpen: { n: 'Bear pennant', b: 'd', k: 'Continuation', y: .24, s: mir(SH.bpen), what: 'A sharp drop (the pole) followed by a small, tightening triangle.', read: 'A short pause in a strong fall.', trig: 'A close below the bottom of the pennant. The target subtracts the pole height.' },
    dmt: { n: 'Diamond top', b: 'd', k: 'Reversal', y: .4, s: SH.dmt, what: 'After a rise, price swings get wider, then narrower, so the chart looks like a diamond.', read: 'Buyers and sellers fight harder, then run out of energy. A bearish turn.', trig: 'A close below the lower of the last two dips.' },
    dmb: { n: 'Diamond bottom', b: 'u', k: 'Reversal', y: .6, s: mir(SH.dmt), what: 'After a fall, price swings get wider, then narrower, like a diamond.', read: 'Sellers and buyers fight harder, then run out of energy. A bullish turn.', trig: 'A close above the higher of the last two bounces.' },
    mega: { n: 'Broadening formation', b: 'e', k: 'Reversal', s: SH.mega, what: 'Highs get higher while lows get lower, so swings keep widening (a megaphone).', read: 'Rising volatility and no clear winner. Often marks an unstable top or bottom.', trig: 'A close outside the line the price is leaving, in the direction the site shows.' },
    abw: { n: 'Ascending broadening wedge', b: 'd', k: 'Reversal', s: SH.abw, what: 'Both lines slope up, but the upper line rises faster, so the gap keeps widening.', read: 'Price rises with more and more volatility. Often a bearish turn.', trig: 'A close below the lower line.' },
    dbw: { n: 'Descending broadening wedge', b: 'u', k: 'Reversal', s: mir(SH.abw), what: 'Both lines slope down, but the lower line falls faster, so the gap keeps widening.', read: 'Price falls with more and more volatility. Often a bullish turn.', trig: 'A close above the upper line.' },
    chup: { n: 'Rising channel', b: 'u', k: 'Trend', s: SH.chup, what: 'Price climbs between two parallel rising lines.', read: 'An orderly uptrend. Traders buy near the lower line and take profit near the upper line.', trig: 'A close above the upper line means the trend is speeding up. A close below the lower line means it is over.' },
    chdn: { n: 'Falling channel', b: 'd', k: 'Trend', s: mir(SH.chup), what: 'Price falls between two parallel falling lines.', read: 'An orderly downtrend. Traders sell near the upper line.', trig: 'A close below the lower line means the fall is speeding up. A close above the upper line means it may be over.' },
    isltop: { n: 'Island reversal top', b: 'd', k: 'Reversal', y: .33, s: SH.isl, what: 'Price jumps up, trades in a small island for a few days, then jumps back down to where it started.', read: 'Everyone who bought the jump is now underwater. A bearish turn. (Found from closing prices, so the jumps are 4% or more between closes.)', trig: 'The level the jump started from.' },
    islbot: { n: 'Island reversal bottom', b: 'u', k: 'Reversal', y: .67, s: mir(SH.isl), what: 'Price jumps down, trades in a small island for a few days, then jumps back up to where it started.', read: 'Everyone who sold the drop was wrong-footed. A bullish turn.', trig: 'The level the drop started from.' },
    vbot: { n: 'V-shaped bottom', b: 'u', k: 'Reversal', y: .8, s: SH.vbot, what: 'A sharp fall followed by an equally sharp recovery.', read: 'A panic low that reversed fast. These are hard to catch early and often retest the low.', trig: 'Price getting back to where the fall began.' },
    vtop: { n: 'V-shaped top', b: 'd', k: 'Reversal', y: .2, s: mir(SH.vbot), what: 'A sharp rise followed by an equally sharp drop.', read: 'A blow-off high that reversed fast.', trig: 'Price falling back to where the rise began.' },
    adam: { n: 'Adam and Eve double bottom', b: 'u', k: 'Reversal', y: .6, s: SH.adam, what: 'A double bottom where the first low is a sharp spike (Adam) and the second is a wide, rounded dip (Eve).', read: 'The rounded second low suggests selling has faded gently. Some traders prefer it to the plain double bottom.', trig: 'A close above the bounce between the two lows.' },
    aetop: { n: 'Adam and Eve double top', b: 'd', k: 'Reversal', y: .4, s: mir(SH.adam), what: 'A double top where the first high is a sharp spike and the second is wide and rounded.', read: 'Buying fades gently at the same level twice. A bearish turn.', trig: 'A close below the dip between the two highs.' },
    drvtop: { n: 'Three drives to a top', b: 'd', k: 'Reversal', y: .5, s: SH.drv, what: 'Three pushes up, each ending higher, with dips between them of similar size.', read: 'Buyers are running out of energy on the third push. A bearish turn.', trig: 'A close below the dip before the third push.' },
    drvbot: { n: 'Three drives to a bottom', b: 'u', k: 'Reversal', y: .5, s: mir(SH.drv), what: 'Three pushes down, each ending lower, with bounces between them of similar size.', read: 'Sellers are running out of energy on the third push. A bullish turn.', trig: 'A close above the bounce before the third push.' },
    gart: { n: 'Gartley harmonic', b: 'e', k: 'Harmonic', s: SH.gart, what: 'A five-point X-A-B-C-D zigzag where each leg retraces set Fibonacci fractions. D ends at about 78.6% of the X-A move.', read: 'Traders expect a turn at D. The direction shown on the stock is the way the turn is expected.', trig: 'The first bounce off D, a 38.2% retrace of the C-D leg. The idea fails beyond D.' },
    bat: { n: 'Bat harmonic', b: 'e', k: 'Harmonic', s: SH.bat, what: 'A five-point zigzag like the Gartley, but B is a shallow pullback and D ends near 88.6% of X-A.', read: 'A deeper, tighter version of the Gartley turn.', trig: 'The first bounce off D. The idea fails beyond D.' },
    bfly: { n: 'Butterfly harmonic', b: 'e', k: 'Harmonic', s: SH.bfly, what: 'A five-point zigzag where D extends beyond X, to about 127% of the X-A move.', read: 'A turn after an overshoot of the starting point.', trig: 'The first bounce off D. The idea fails well beyond D.' },
    crab: { n: 'Crab harmonic', b: 'e', k: 'Harmonic', s: SH.crab, what: 'A five-point zigzag where D extends far beyond X, to about 161.8% of the X-A move.', read: 'The most stretched of the four. A turn after a deep overshoot.', trig: 'The first bounce off D. The idea fails well beyond D.' },
    cup: { n: 'Cup and handle', b: 'u', k: 'Continuation', y: .8, s: SH.cup, what: 'A bowl-shaped base followed by a small dip (the handle).', read: 'A recovery that pauses before trying for new highs. Bullish.', trig: 'A close above the rim of the cup.' }
  };
  var PAT_ORDER = ['dbot', 'tbot', 'ihns', 'rbot', 'cup', 'asc', 'bflag', 'bpen', 'fwedge', 'stairu', 'rect', 'sym', 'dtop', 'ttop', 'hns', 'rtop', 'rwedge', 'desc', 'rflag', 'rpen', 'staird', 'dmb', 'dbw', 'chup', 'islbot', 'vbot', 'adam', 'drvbot', 'dmt', 'abw', 'chdn', 'isltop', 'vtop', 'aetop', 'drvtop', 'mega', 'gart', 'bat', 'bfly', 'crab'];
  function patSvg(key, w, hgt) {
    var P = PAT[key], W = w || 150, H = hgt || 70, pad = 6;
    var svg = sv('svg', { viewBox: '0 0 ' + W + ' ' + H, width: W, height: H, role: 'img', 'aria-label': P.n + ' shape' });
    function X(x) { return pad + x * (W - 2 * pad); }
    function Y(y) { return pad + (1 - y) * (H - 2 * pad); }
    if (P.y != null) svg.appendChild(sv('line', { x1: pad, x2: W - pad, y1: Y(P.y), y2: Y(P.y), stroke: '#8a5cd6', 'stroke-width': 1.3, 'stroke-dasharray': '4 3' }));
    svg.appendChild(sv('path', { d: P.s.map(function (q, i) { return (i ? 'L' : 'M') + X(q[0]).toFixed(1) + ' ' + Y(q[1]).toFixed(1); }).join(''), fill: 'none', stroke: P.b === 'd' ? '#bf4f43' : P.b === 'u' ? '#1a7545' : '#587263', 'stroke-width': 2.2, 'stroke-linejoin': 'round', 'stroke-linecap': 'round' }));
    return svg;
  }

  // ------------------------------------------------------------ candlesticks (shapes drawn here; names and text come from bw_trade.py)
  var CB = { D: [[.95, .97, .85, .87], [.87, .89, .77, .79]], U: [[.2, .3, .18, .28], [.28, .4, .26, .38]] };
  var CNS = {
    hammer: CB.D.concat([[.64, .68, .24, .67]]), invham: CB.D.concat([[.64, .96, .62, .68]]), hang: CB.U.concat([[.66, .7, .3, .69]]), shoot: CB.U.concat([[.48, .92, .46, .52]]),
    doji: CB.U.concat([[.58, .8, .36, .585]]), bmaru: [[.3, .62, .29, .61]], rmaru: [[.8, .81, .4, .41]],
    bengulf: CB.D.concat([[.62, .64, .5, .52], [.48, .8, .46, .78]]), rengulf: CB.U.concat([[.5, .62, .48, .6], [.64, .66, .4, .42]]),
    pierce: CB.D.concat([[.8, .82, .52, .54], [.46, .76, .44, .7]]), dcc: CB.U.concat([[.5, .8, .48, .78], [.84, .86, .56, .6]]),
    bharami: CB.D.concat([[.8, .82, .5, .52], [.6, .68, .58, .66]]), rharami: CB.U.concat([[.5, .82, .48, .8], [.7, .72, .6, .62]]),
    tweezb: CB.D.concat([[.7, .72, .5, .52], [.52, .72, .5, .7]]), tweezt: CB.U.concat([[.5, .8, .48, .78], [.78, .8, .55, .57]]),
    mstar: CB.D.concat([[.8, .82, .5, .52], [.46, .5, .4, .44], [.48, .84, .46, .8]]), estar: CB.U.concat([[.5, .82, .48, .8], [.84, .9, .8, .86], [.82, .84, .5, .52]]),
    spin: CB.U.concat([[.5, .85, .15, .56]]), dragon: CB.D.concat([[.66, .67, .2, .665]]), gravest: CB.U.concat([[.5, .95, .49, .505]]),
    inside: [[.3, .9, .25, .8], [.6, .75, .45, .55]], nr4: [[.3, .9, .2, .8], [.7, .95, .5, .55], [.5, .85, .35, .75], [.6, .72, .52, .66]],
    gapup: [[.2, .4, .15, .35], [.55, .75, .5, .7]], gapdn: [[.8, .85, .6, .65], [.4, .45, .2, .25]],
    soldiers: [[.3, .45, .28, .43], [.42, .6, .4, .58], [.57, .75, .55, .73]], crows: [[.8, .82, .65, .67], [.68, .7, .5, .52], [.53, .55, .35, .37]],
    in3u: [[.8, .82, .5, .52], [.6, .68, .58, .66], [.66, .9, .64, .88]], in3d: [[.5, .82, .48, .8], [.7, .72, .6, .62], [.62, .64, .4, .42]],
    out3u: [[.62, .64, .5, .52], [.48, .8, .46, .78], [.78, .95, .76, .92]], out3d: [[.5, .62, .48, .6], [.64, .66, .4, .42], [.42, .44, .28, .3]],
    babyu: [[.9, .92, .6, .62], [.45, .5, .4, .455], [.54, .88, .52, .85]], babyd: [[.3, .62, .28, .6], [.75, .8, .7, .755], [.68, .69, .38, .4]],
    rise3: [[.3, .75, .28, .72], [.68, .7, .58, .6], [.62, .66, .52, .55], [.58, .64, .5, .52], [.55, .95, .53, .92]],
    fall3: [[.8, .82, .35, .38], [.42, .5, .4, .48], [.46, .55, .45, .52], [.5, .55, .42, .46], [.44, .46, .05, .08]],
    beltu: CB.D.concat([[.3, .8, .3, .76]]), beltd: CB.U.concat([[.8, .8, .3, .34]]),
    kickb: [[.7, .71, .35, .36], [.8, .95, .79, .94]], kicks: [[.3, .65, .29, .64], [.25, .26, .05, .06]],
    tristar: [[.5, .62, .4, .505], [.55, .66, .44, .555], [.5, .6, .4, .505]],
    stick: CB.D.concat([[.8, .82, .55, .57], [.5, .85, .48, .82], [.85, .87, .54, .57]]), matlow: CB.D.concat([[.8, .82, .5, .52], [.62, .64, .49, .52]]),
    pigeon: CB.D.concat([[.85, .87, .5, .52], [.78, .8, .6, .62]]), ldoji: [[.5, .95, .05, .505]],
    cntu: CB.D.concat([[.85, .87, .55, .57], [.45, .6, .4, .575]]), cntd: CB.U.concat([[.4, .6, .38, .58], [.65, .67, .42, .585]]),
    advblk: CB.U.concat([[.3, .52, .28, .5], [.45, .68, .43, .62], [.58, .85, .56, .68]]),
    strkb: [[.9, .92, .7, .72], [.75, .77, .5, .52], [.55, .57, .3, .32], [.28, .98, .26, .95]], strks: [[.2, .42, .18, .4], [.38, .62, .36, .6], [.58, .8, .56, .78], [.82, .84, .1, .12]],
    fvgu: [[.3, .4, .28, .38], [.38, .8, .36, .78], [.72, .9, .55, .85]], fvgd: [[.8, .82, .7, .72], [.72, .74, .28, .3], [.3, .5, .1, .15]]
  };
  var CDL = BW.cdl || {};
  var OSC = BW.osc || {};
  function cdlName(k) { return CDL[k] ? CDL[k][0] : k; }
  function cdlSvg(k, w, hgt) {
    var bars0 = CNS[k] || [], W = w || 110, H = hgt || 70, pad = 6, n = bars0.length || 1, step = (W - 2 * pad) / n;
    var lo0 = Math.min.apply(null, bars0.map(function (b) { return b[2]; })), hi0 = Math.max.apply(null, bars0.map(function (b) { return b[1]; })), sp0 = (hi0 - lo0) || 1;
    var bars = bars0.map(function (b) { return b.map(function (v) { return (v - lo0) / sp0; }); });
    var svg = sv('svg', { viewBox: '0 0 ' + W + ' ' + H, width: W, height: H, role: 'img', 'aria-label': cdlName(k) + ' shape' });
    function Y(y) { return pad + (1 - y) * (H - 2 * pad); }
    bars.forEach(function (b, i) {
      var x = pad + step * i + step / 2, up = b[3] >= b[0], col = up ? '#1a7545' : '#bf4f43', bw = Math.min(14, step * 0.6);
      svg.appendChild(sv('line', { x1: x, x2: x, y1: Y(b[1]), y2: Y(b[2]), stroke: col, 'stroke-width': 1.6 }));
      svg.appendChild(sv('rect', { x: x - bw / 2, y: Math.min(Y(b[0]), Y(b[3])), width: bw, height: Math.max(3, Math.abs(Y(b[0]) - Y(b[3]))), fill: up ? '#a8e6c1' : '#f5c2bb', stroke: col, 'stroke-width': 1.4 }));
    });
    return svg;
  }
  function patOf(r) {
    var p = r && r.pat;
    if (!p || !PAT[p[0]]) return null;
    return { key: p[0], name: PAT[p[0]].n, bias: p[1], state: p[2], trig: p[3], tgt: p[4], stop: p[5], conf: p[6], lines: p[7] || [] };
  }
  function patLabel(p) { return p.name + (p.state === 'c' ? ' (just confirmed)' : ' (forming)'); }
  var STG = { B: ['Building a base', 'up', 'Quiet, low in its recent range and not yet through its high: the buy-low zone.'], N: ['Near a breakout', 'watch', 'Within 3% of its 20-day high.'], K: ['Breaking out', 'up', 'Closed above its 20-day high and not yet stretched.'],
    R: ['Running up', 'watch', 'Above its 20-day high and already well above its 20-day average.'], T: ['Tired at the top', 'down', 'Ran up, sits near its highs, and shows signs of tiring: the sell-high zone.'], D: ['Downtrend', 'down', 'Below its 50-day average, which is falling under the 20-day average.'], '-': ['No clear setup', 'none', 'Does not match a buy-low or sell-high setup.'] };

  function pillEl(text, cls, tip) { return h('span', { class: 'pill ' + cls, text: text, title: tip || null }); }
  function scoreCell(s) {
    var i = h('i'); i.style.width = Math.round(s) + '%';
    return h('span', null, h('span', { class: 'bar' }, i), h('b', { text: String(Math.round(s)) }));
  }
  function goSym(sym) { go('#stock-' + sym); }

  // ------------------------------------------------------------ indicators (for charts)
  function sma(a, n) {
    var o = new Array(a.length).fill(null), s = 0;
    for (var i = 0; i < a.length; i++) { s += a[i]; if (i >= n) s -= a[i - n]; if (i >= n - 1) o[i] = s / n; }
    return o;
  }
  function ema(a, n) {
    var k = 2 / (n + 1), o = [], p = a[0];
    for (var i = 0; i < a.length; i++) { p = i === 0 ? a[0] : a[i] * k + p * (1 - k); o.push(p); }
    return o;
  }
  function rsi(a, n) {
    var o = new Array(a.length).fill(null), au = null, ad = null, al = 1 / n;
    for (var i = 1; i < a.length; i++) {
      var d = a[i] - a[i - 1], u = Math.max(d, 0), dn = Math.max(-d, 0);
      if (au === null) { au = u; ad = dn; } else { au = al * u + (1 - al) * au; ad = al * dn + (1 - al) * ad; }
      if (i >= n) o[i] = ad === 0 ? 100 : 100 - 100 / (1 + au / ad);
    }
    return o;
  }
  function bands(a) {
    var m = sma(a, 20), up = [], lo = [];
    for (var i = 0; i < a.length; i++) {
      if (m[i] == null) { up.push(null); lo.push(null); continue; }
      var s = 0; for (var j = i - 19; j <= i; j++) s += (a[j] - m[i]) * (a[j] - m[i]);
      var sd = Math.sqrt(s / 20); up.push(m[i] + 2 * sd); lo.push(m[i] - 2 * sd);
    }
    return { up: up, lo: lo };
  }

  // ------------------------------------------------------------ chart
  var OPT = { days: 126, sma20: true, sma50: true, hi: true, box: true, tgt: true, bb: false, vol: true, rsi: false, macd: false, pat: true };
  var LAYERS = [
    ['sma20', '20-day average', '#e0892f'], ['sma50', '50-day average', '#2f9e63'], ['hi', '20-day high', '#587263'],
    ['box', 'Recent range', '#9bd8b4'], ['tgt', 'Target', '#8a5cd6'], ['bb', 'Bollinger bands', '#8fb09d'],
    ['vol', 'Volume', '#a8d9bd'], ['rsi', 'RSI', '#587263'], ['macd', 'MACD', '#587263'], ['pat', 'Chart pattern', '#c2468a']
  ];

  function drawChart(sym, opt) {
    var d = CH[sym];
    var box = h('div', { class: 'chartbox' });
    if (!d || !d.c || d.c.length < 60) {
      box.appendChild(h('p', { class: 'notice', text: 'A chart is not stored for ' + sym + '. To keep the site fast, charts are kept for the stocks nearest a breakout, the ones that just broke out, and the ones recommended on the Picks tab.' }));
      return box;
    }
    var c = d.c, v = d.v && d.v.length === c.length ? d.v : null, n = c.length;
    var days = Math.min(opt.days, n), st = n - days;
    var s20 = sma(c, 20), s50 = sma(c, 50), bb = bands(c), rs = rsi(c, 14);
    var e12 = ema(c, 12), e26 = ema(c, 26), mac = e12.map(function (x, i) { return x - e26[i]; }), sig = ema(mac, 9), hist = mac.map(function (x, i) { return x - sig[i]; });
    var r = BY[sym];
    var hi = r ? r.hi : null, lo = r ? r.lo : null, tgt = r ? r.tgt : null;
    var pt = opt.pat && r ? patOf(r) : null;
    var W = window.innerWidth < 600 ? 460 : 780, L = 54, Rr = 10, gap = 16, panels = [];
    var hP = 300, hV = 56, hR = 66, hM = 66;
    var H = 12 + hP;
    var yV = 0, yR = 0, yM = 0;
    if (opt.vol && v) { yV = H + gap; H = yV + hV; }
    if (opt.rsi) { yR = H + gap; H = yR + hR; }
    if (opt.macd) { yM = H + gap; H = yM + hM; }
    H += 18;
    var svg = sv('svg', { viewBox: '0 0 ' + W + ' ' + H, role: 'img', 'aria-label': 'Price chart for ' + sym });
    function X(i) { return L + (i - st) / (days - 1) * (W - L - Rr); }
    // price range
    var vals = [];
    for (var i = st; i < n; i++) { vals.push(c[i]); if (opt.sma20 && s20[i] != null) vals.push(s20[i]); if (opt.sma50 && s50[i] != null) vals.push(s50[i]); if (opt.bb && bb.up[i] != null) { vals.push(bb.up[i]); vals.push(bb.lo[i]); } }
    if (opt.hi && hi != null) vals.push(hi);
    if (opt.box && lo != null) vals.push(lo);
    if (opt.tgt && tgt != null) vals.push(tgt);
    if (pt) pt.lines.forEach(function (l) { vals.push(l[1]); vals.push(l[3]); });
    var mn = Math.min.apply(null, vals), mx = Math.max.apply(null, vals), pad = (mx - mn) * 0.06 || 1;
    mn -= pad; mx += pad;
    function Y(x) { return 12 + (1 - (x - mn) / (mx - mn)) * (hP - 12 - 4); }
    function path(arr, f) {
      var p = '', on = false;
      for (var i = st; i < n; i++) { if (arr[i] == null) { on = false; continue; } p += (on ? 'L' : 'M') + X(i).toFixed(1) + ' ' + f(arr[i]).toFixed(1); on = true; }
      return p;
    }
    for (var g = 0; g < 5; g++) {
      var val = mn + (mx - mn) * g / 4, y = Y(val);
      svg.appendChild(sv('line', { x1: L, x2: W - Rr, y1: y, y2: y, stroke: '#e6f3ea' }));
      svg.appendChild(sv('text', { x: L - 6, y: y + 4, 'text-anchor': 'end' }, val.toFixed(val >= 100 ? 0 : 2)));
    }
    var bx0 = Math.max(st, n - 21);
    if (opt.box && hi != null && lo != null) {
      svg.appendChild(sv('rect', { x: X(bx0), y: Y(hi), width: Math.max(2, X(n - 1) - X(bx0)), height: Math.max(2, Y(lo) - Y(hi)), fill: '#9bd8b4', opacity: '.28' }));
      svg.appendChild(sv('text', { x: X(bx0) + 4, y: Y(lo) - 4 }, 'recent range'));
    }
    if (opt.bb) {
      svg.appendChild(sv('path', { d: path(bb.up, Y), fill: 'none', stroke: '#8fb09d', 'stroke-width': 1 }));
      svg.appendChild(sv('path', { d: path(bb.lo, Y), fill: 'none', stroke: '#8fb09d', 'stroke-width': 1 }));
    }
    svg.appendChild(sv('path', { d: path(c, Y) + 'L' + X(n - 1) + ' ' + (hP - 4) + 'L' + X(st) + ' ' + (hP - 4) + 'Z', fill: '#e2f5e9', opacity: '.5' }));
    if (opt.hi && hi != null) {
      svg.appendChild(sv('line', { x1: X(bx0), x2: W - Rr, y1: Y(hi), y2: Y(hi), stroke: '#587263', 'stroke-width': 1.4, 'stroke-dasharray': '5 4' }));
      svg.appendChild(sv('text', { x: W - Rr, y: Y(hi) - 4, 'text-anchor': 'end' }, '20-day high ' + hi.toFixed(2)));
    }
    if (opt.tgt && tgt != null) {
      svg.appendChild(sv('line', { x1: X(bx0), x2: W - Rr, y1: Y(tgt), y2: Y(tgt), stroke: '#8a5cd6', 'stroke-width': 1.6, 'stroke-dasharray': '2 4' }));
      svg.appendChild(sv('text', { x: W - Rr, y: Y(tgt) - 4, 'text-anchor': 'end', fill: '#8a5cd6' }, 'chart target ' + tgt.toFixed(2)));
    }
    if (pt) {
      pt.lines.forEach(function (l) {
        var i0 = n - 1 - l[0], i1 = n - 1 - l[2];
        if (i1 < st) return;
        svg.appendChild(sv('line', { x1: X(Math.max(i0, st)), x2: X(i1), y1: Y(l[1] + (i0 < st ? (l[3] - l[1]) * (st - i0) / (i1 - i0) : 0)), y2: Y(l[3]), stroke: '#c2468a', 'stroke-width': l[4] === 't' ? 1.5 : 2.2, 'stroke-dasharray': l[4] === 't' ? '6 4' : null, opacity: l[4] === 't' ? .9 : .85, 'stroke-linecap': 'round' }));
      });
      svg.appendChild(sv('text', { x: L + 4, y: 24, fill: '#c2468a' }, pt.name + (pt.state === 'c' ? ' (confirmed)' : ' (forming)')));
    }
    if (opt.sma50) svg.appendChild(sv('path', { d: path(s50, Y), fill: 'none', stroke: '#2f9e63', 'stroke-width': 1.9 }));
    if (opt.sma20) svg.appendChild(sv('path', { d: path(s20, Y), fill: 'none', stroke: '#e0892f', 'stroke-width': 1.7 }));
    svg.appendChild(sv('path', { d: path(c, Y), fill: 'none', stroke: '#1c3226', 'stroke-width': 1.7 }));
    svg.appendChild(sv('circle', { cx: X(n - 1), cy: Y(c[n - 1]), r: 4.5, fill: '#fff', stroke: '#1c3226', 'stroke-width': 2 }));
    // volume
    if (yV) {
      var vmx = 0; for (i = st; i < n; i++) vmx = Math.max(vmx, v[i]);
      var bw = Math.max(1, (W - L - Rr) / days * 0.7);
      for (i = st; i < n; i++) {
        var hh = vmx ? v[i] / vmx * (hV - 4) : 0;
        svg.appendChild(sv('rect', { x: X(i) - bw / 2, y: yV + hV - hh, width: bw, height: hh, fill: i > 0 && c[i] >= c[i - 1] ? '#8fd3ac' : '#e3a69e' }));
      }
      svg.appendChild(sv('text', { x: L - 6, y: yV + 10, 'text-anchor': 'end' }, 'volume'));
    }
    function sub(y0, hgt, lo2, hi2, label) {
      svg.appendChild(sv('rect', { x: L, y: y0, width: W - L - Rr, height: hgt, fill: 'none', stroke: '#e6f3ea' }));
      svg.appendChild(sv('text', { x: L - 6, y: y0 + 10, 'text-anchor': 'end' }, label));
      return function (x) { return y0 + (1 - (x - lo2) / (hi2 - lo2)) * (hgt - 4) + 2; };
    }
    if (yR) {
      var YR = sub(yR, hR, 0, 100, 'RSI');
      [30, 70].forEach(function (lv) { svg.appendChild(sv('line', { x1: L, x2: W - Rr, y1: YR(lv), y2: YR(lv), stroke: '#c9d9cf', 'stroke-dasharray': '4 4' })); svg.appendChild(sv('text', { x: W - Rr - 2, y: YR(lv) - 2, 'text-anchor': 'end' }, String(lv))); });
      svg.appendChild(sv('path', { d: path(rs, YR), fill: 'none', stroke: '#587263', 'stroke-width': 1.5 }));
    }
    if (yM) {
      var mm = 0; for (i = st; i < n; i++) { mm = Math.max(mm, Math.abs(mac[i]), Math.abs(sig[i]), Math.abs(hist[i])); }
      mm = mm || 1;
      var YM = sub(yM, hM, -mm, mm, 'MACD');
      svg.appendChild(sv('line', { x1: L, x2: W - Rr, y1: YM(0), y2: YM(0), stroke: '#c9d9cf' }));
      var bw2 = Math.max(1, (W - L - Rr) / days * 0.7);
      for (i = st; i < n; i++) { var y0 = YM(0), y1 = YM(hist[i]); svg.appendChild(sv('rect', { x: X(i) - bw2 / 2, y: Math.min(y0, y1), width: bw2, height: Math.abs(y1 - y0), fill: hist[i] >= 0 ? '#8fd3ac' : '#e3a69e' })); }
      svg.appendChild(sv('path', { d: path(mac, YM), fill: 'none', stroke: '#e0892f', 'stroke-width': 1.3 }));
      svg.appendChild(sv('path', { d: path(sig, YM), fill: 'none', stroke: '#2f9e63', 'stroke-width': 1.3 }));
    }
    svg.appendChild(sv('text', { x: L, y: H - 4 }, days + ' trading days'));
    svg.appendChild(sv('text', { x: W - Rr, y: H - 4, 'text-anchor': 'end' }, 'latest close' + (d.last ? ' ' + d.last : '')));
    // hover
    var cross = sv('line', { x1: 0, x2: 0, y1: 8, y2: H - 18, stroke: '#2f9e63', 'stroke-width': 1, opacity: 0 });
    svg.appendChild(cross);
    var tip = h('div', { class: 'tip' }); tip.style.display = 'none';
    var hit = sv('rect', { x: L, y: 0, width: W - L - Rr, height: H, fill: 'transparent' });
    svg.appendChild(hit);
    function move(ev) {
      var pt = ev.touches ? ev.touches[0] : ev, rect = svg.getBoundingClientRect();
      var sx = (pt.clientX - rect.left) / rect.width * W;
      var i = Math.round(st + (sx - L) / (W - L - Rr) * (days - 1));
      i = Math.max(st, Math.min(n - 1, i));
      cross.setAttribute('x1', X(i)); cross.setAttribute('x2', X(i)); cross.setAttribute('opacity', 1);
      var ago = n - 1 - i;
      var parts = [(ago === 0 ? 'latest' : ago + ' trading days ago'), 'close ' + c[i].toFixed(2)];
      if (s20[i] != null) parts.push('20d avg ' + s20[i].toFixed(2));
      if (s50[i] != null) parts.push('50d avg ' + s50[i].toFixed(2));
      if (v) parts.push('volume ' + Math.round(v[i] / 1000).toLocaleString('en-US') + 'K');
      tip.textContent = parts.join('  |  ');
      tip.style.display = 'block';
      tip.style.left = Math.max(0, Math.min(rect.width - tip.offsetWidth, (X(i) / W * rect.width) - tip.offsetWidth / 2)) + 'px';
      tip.style.top = '0px';
    }
    function leave() { cross.setAttribute('opacity', 0); tip.style.display = 'none'; }
    hit.addEventListener('mousemove', move); hit.addEventListener('touchmove', move, { passive: true });
    hit.addEventListener('mouseleave', leave); hit.addEventListener('touchend', leave);
    box.appendChild(svg); box.appendChild(tip);
    return box;
  }

  function explainList(sym, opt) {
    var r = BY[sym] || {}, ul = h('ul', { class: 'explain' });
    function li(color, dash, title, body) {
      var s = h('span', { class: 'sw' }); s.style.color = color; if (dash) s.style.borderTopStyle = dash;
      ul.appendChild(h('li', null, s, h('span', null, h('b', { text: title + '. ' }), body)));
    }
    li('#1c3226', null, 'Price line', 'Each point is the closing price of one trading day. The white dot is the latest close' + (r.price ? ' (' + money(r.price) + ')' : '') + '. Hover or drag across the chart to read any day.');
    if (opt.sma20) li('#e0892f', null, '20-day average (orange)', 'The average close of the last 20 days. It smooths out daily noise. Price above it means short-term buyers are in charge.');
    if (opt.sma50) li('#2f9e63', null, '50-day average (green)', 'The same idea over 50 days, a slower trend line. When the orange line is above the green line and price is above both, that is an uptrend.' + (r.trend === 20 ? ' That is the case here.' : r.trend === 10 ? ' Here only part of that test passes.' : ' That test does not pass here.'));
    if (opt.hi) li('#587263', 'dashed', '20-day high (grey dashed)', 'The highest close of the previous 20 days' + (r.hi ? ' (' + money(r.hi) + ')' : '') + '. Traders call this resistance, a ceiling sellers have defended. A close above it is a breakout.');
    if (opt.box) li('#9bd8b4', null, 'Recent range (green shading)', 'The band between the lowest and highest close of the previous 20 days. A stock moving sideways inside a band is building a "base". The taller the base, the bigger the measured move.');
    if (opt.tgt) li('#8a5cd6', 'dotted', 'Chart target (purple dotted)', 'The "measured move": the height of the recent range added on top of its high' + (r.tgt ? ' (' + money(r.tgt) + ', ' + pct(r.tpct, 0) + ' from the latest close)' : '') + '. It is a common chart rule of thumb for how far a breakout might run, not a forecast.');
    if (opt.bb) li('#8fb09d', null, 'Bollinger bands (thin lines)', 'Two lines two standard deviations either side of the 20-day average. When they squeeze close together, price has been unusually quiet, and a bigger move often follows (direction unknown).');
    if (opt.vol) li('#8fd3ac', null, 'Volume bars', 'How many shares traded each day. Green bars are days that closed up, red days closed down. A breakout on tall bars is more believable than one on short bars.' + (r.vr5 != null ? ' The last 5 days traded ' + r.vr5.toFixed(1) + 'x their normal amount.' : ''));
    if (opt.pat) { var pp = patOf(r); if (pp) li('#c2468a', null, 'Chart pattern (pink)', 'The site found a ' + pp.name.toLowerCase() + ' in the closing prices. Solid pink lines trace the shape; the dashed pink line is the level that would confirm it' + (pp.trig != null ? ' (' + money(pp.trig) + ')' : '') + '. See the pattern card for what it means.'); }
    if (opt.rsi) li('#587263', null, 'RSI panel', 'Scores recent moves from 0 to 100. Above 70 means stretched upward, below 30 means stretched downward. Breakouts tend to start with RSI between 50 and 70.' + (r.rsi != null ? ' Latest reading: ' + Math.round(r.rsi) + '.' : ''));
    if (opt.macd) li('#e0892f', null, 'MACD panel', 'The orange line is the fast average minus the slow average of price; the green line is its own 9-day average. Bars show the gap: green bars mean upward momentum is building, red bars mean it is fading.');
    return ul;
  }

  function chartBlock(sym) {
    var wrap = h('div'), host = h('div'), exp = h('div');
    function paint() {
      host.textContent = ''; exp.textContent = '';
      host.appendChild(drawChart(sym, OPT));
      if (CH[sym]) exp.appendChild(explainList(sym, OPT));
    }
    var ranges = h('div', { class: 'chips' });
    [['3 months', 63], ['6 months', 126], ['1 year', 260]].forEach(function (x) {
      var b = h('button', { class: 'chip' + (OPT.days === x[1] ? ' on' : ''), type: 'button', text: x[0], onclick: function () { OPT.days = x[1]; Array.prototype.forEach.call(ranges.children, function (cc) { cc.classList.remove('on'); }); b.classList.add('on'); paint(); } });
      ranges.appendChild(b);
    });
    var tg = h('div', { class: 'toggles' });
    LAYERS.forEach(function (l) {
      var cb = h('input', { type: 'checkbox', id: 'ly-' + l[0] }); cb.checked = !!OPT[l[0]];
      cb.addEventListener('change', function () { OPT[l[0]] = cb.checked; paint(); });
      var sw = h('span', { class: 'sw' }); sw.style.color = l[2];
      tg.appendChild(h('label', { for: 'ly-' + l[0] }, cb, sw, l[1]));
    });
    wrap.appendChild(h('div', { class: 'head' }, ranges));
    wrap.appendChild(tg); wrap.appendChild(host);
    wrap.appendChild(h('details', { class: 'q', open: 'open' }, h('summary', { text: 'What am I looking at?' }), exp));
    paint();
    return wrap;
  }

  // ------------------------------------------------------------ shared pieces
  function stockRow(r, extra) {
    var f = flagOf(r);
    return h('li', { tabindex: 0, role: 'link', onclick: function () { goSym(r.sym); }, onkeydown: function (e) { if (e.key === 'Enter') goSym(r.sym); } },
      h('span', { class: 'sym', text: r.sym }), h('span', { class: 'grow muted small', text: r.name }), extra || scoreCell(r.score));
  }
  function symSearch(onPick, placeholder) {
    var inp = h('input', { type: 'search', id: 'symsearch', placeholder: placeholder || 'Type a ticker or company name', autocomplete: 'off', 'aria-label': 'Find a stock' });
    var box = h('div', { class: 'chips', style: 'margin-top:6px' });
    function upd() {
      var q = inp.value.trim().toUpperCase(); box.textContent = '';
      if (!q) return;
      var hits = [];
      for (var i = 0; i < R.length && hits.length < 40; i++) { if (R[i].sym === q) hits.unshift(R[i]); else if (R[i].sym.indexOf(q) === 0 || R[i].name.toUpperCase().indexOf(q) >= 0) hits.push(R[i]); }
      hits.slice(0, 8).forEach(function (r) { box.appendChild(h('button', { class: 'chip', type: 'button', text: r.sym + ' · ' + r.name.slice(0, 22), onclick: function () { onPick(r.sym); } })); });
      if (!hits.length) box.appendChild(h('span', { class: 'muted small', text: q + ' was not scanned today. The scan covers US exchange-listed common stocks with enough price history.' }));
    }
    inp.addEventListener('input', upd);
    inp.addEventListener('keydown', function (e) { if (e.key === 'Enter') { var q = inp.value.trim().toUpperCase().replace('.', '-'); if (BY[q]) onPick(q); else upd(); } });
    return h('div', null, inp, box);
  }

  // ------------------------------------------------------------ time horizons
  var HZS = [
    { k: 'week', label: 'This week', span: 'about the next 5 trading days', ret: 'd5', checks: [
      ['Price vs 20-day average', 'Above its 20-day average', 'Below its 20-day average'],
      ['MACD momentum', 'MACD momentum is up', 'MACD momentum is down'],
      ['RSI zone', 'RSI in the healthy 50 to 70 zone', 'RSI weak (under 40) or stretched (over 80)'],
      ['5-day move', 'Up more than 2% this week', 'Down more than 2% this week'],
      ['Range break', 'Closed above its 20-day high', 'Closed below its 20-day low']] },
    { k: 'month', label: 'This month', span: 'about the next 4 weeks', ret: 'd20', checks: [
      ['Trend', '20-day average above 50-day and price above both', '20-day average below 50-day and price below both'],
      ['20-day move', 'Up more than 5% in a month', 'Down more than 5% in a month'],
      ['Breakout readiness', 'Breakout readiness 65 or more', 'Breakout readiness 25 or less'],
      ['Volume', 'Heavy volume on up days', 'Heavy volume on down days'],
      ['Momentum agrees', 'MACD up and RSI above 50', 'MACD down and RSI below 50']] },
    { k: 'year', label: 'This year', span: 'the next several months to a year', ret: 'd252', checks: [
      ['200-day average', 'Above its 200-day average', 'Below its 200-day average'],
      ['50 vs 200-day', '50-day average above the 200-day', '50-day average below the 200-day'],
      ['12-month move', 'Up more than 10% over 12 months', 'Down more than 10% over 12 months'],
      ['52-week high', 'Within 10% of its 52-week high', 'More than 30% below its 52-week high'],
      ['200-day slope', '200-day average is rising', '200-day average is falling']] },
    { k: 'long', label: '1+ years', span: 'more than a year', ret: 'd480', checks: [
      ['2-year move', 'Up more than 20% over about 2 years', 'Down more than 20% over about 2 years'],
      ['Time above 200-day', 'Above its 200-day average 70% or more of the last year', 'Above its 200-day average 30% or less of the last year'],
      ['Long-run average', 'Above its 400-day average', 'Below its 400-day average'],
      ['Drop from the high', 'Within 15% of its 2-year high', 'More than 40% below its 2-year high'],
      ['6-month slope', '200-day average has risen over 6 months', '200-day average has fallen over 6 months']] }
  ];
  function hzTotal(r, i) {
    var c = (r.hz || [])[i] || [], got = c.filter(function (x) { return x != null; });
    return got.length >= 4 ? got.reduce(function (a, b) { return a + b; }, 0) : null;
  }
  function hzVerdict(t) {
    return t == null ? { t: 'Not enough history', c: 'none' } : t >= 3 ? { t: 'Looks ok to buy', c: 'up' } : t <= -3 ? { t: 'Looks ok to sell', c: 'down' } : { t: 'Neutral', c: 'mixed' };
  }
  var HZ_SEL = 1;

  // ------------------------------------------------------------ size, hold window, article counts
  var SIZES = [['Large', 'Large (over $10B)'], ['Mid', 'Mid ($2B to $10B)'], ['Small', 'Small ($300M to $2B)'], ['Micro', 'Micro (under $300M)']];
  var IXN = { SPX: 'S&P 500', DJI: 'Dow 30', NDX: 'Nasdaq-100' };
  function capText(c) { return c >= 1e12 ? '$' + (c / 1e12).toFixed(1) + 'T' : c >= 1e9 ? '$' + (c / 1e9).toFixed(1) + 'B' : c >= 1e6 ? '$' + (c / 1e6).toFixed(0) + 'M' : '$' + Math.round(c / 1e3) + 'K'; }
  function sizeOf(sym) {
    var c = CAPS[sym];
    return c == null ? null : c >= 1e10 ? 'Large' : c >= 2e9 ? 'Mid' : c >= 3e8 ? 'Small' : 'Micro';
  }
  function holdOf(r) {
    var buys = [], sells = [], t = [0, 1, 2, 3].map(function (i) { return hzTotal(r, i); });
    t.forEach(function (x, i) { if (x != null && x >= 3) buys.push(i); if (x != null && x <= -3) sells.push(i); });
    var texts = ['about 1 to 2 weeks', 'about 1 to 2 months', 'several months, up to a year', 'a year or more'];
    if (buys.length) {
      var k = Math.max.apply(null, buys), note = '';
      if (k >= 1 && t[0] != null && t[0] <= -3) note = 'The short-term chart is weak, so waiting for a better entry may help. ';
      return { t: texts[k], c: 'up', note: note + 'Re-check if it closes below ' + money(r.lo) + ' (the bottom of its recent range) or if its week or month signal turns to sell.' };
    }
    if (sells.length) return { t: 'none: the chart is weak', c: 'down', note: 'If you own it, this is the time to re-check why.' };
    return { t: 'no clear window', c: 'mixed', note: 'The chart checks are mixed.' };
  }
  function stanceCounts(sym) {
    var a = M[sym] || [], o = { n: a.length, buy: 0, hold: 0, sell: 0, up: 0, down: 0 };
    a.forEach(function (x) { if (x.stance) o[x.stance]++; if (x.label === 'Upgrade') o.up++; if (x.label === 'Downgrade') o.down++; });
    return o;
  }
  function countsPill(sym) {
    var c = stanceCounts(sym);
    return c.n ? pillEl(c.buy + ' buy · ' + c.hold + ' hold · ' + c.sell + ' sell', 'none', c.n + ' headline(s) on the Picks tab; buy includes overweight and outperform, hold includes neutral and equal-weight, sell includes underweight and underperform') : null;
  }

  // ------------------------------------------------------------ TODAY
  var BULL = ['dbot', 'tbot', 'ihns', 'rbot', 'fwedge', 'cup', 'asc', 'bflag', 'bpen', 'stairu', 'sym', 'rect'];
  var BEAR = ['dtop', 'ttop', 'hns', 'rwedge', 'rtop'];
  function bullPat(r) { var p = patOf(r); return p && p.bias === 'u' && p.state === 'f' && BULL.indexOf(p.key) >= 0 ? p : null; }
  function chip(r) {
    var p = patOf(r);
    return p ? h('span', { class: 'hide-s' }, pillEl(p.name + (p.state === 'c' ? ' ✓' : ''), p.bias === 'u' ? 'up' : p.bias === 'd' ? 'down' : 'mixed', 'Chart pattern from the closing prices' + (p.state === 'c' ? ' (breakout level just crossed)' : ' (still forming)'))) : null;
  }
  function buyRow(r) {
    var p = bullPat(r), trg = p && p.trig != null ? p.trig : r.hi, fail = p && p.stop != null ? p.stop : r.lo, tg = p && p.tgt != null ? p.tgt : r.tgt, sz = sizeOf(r.sym), hd = holdOf(r);
    var full = r.name + '. ' + (p ? p.name + ' forming. ' : 'Quiet base. ') + 'Breakout level ' + money(trg) + ' (' + pct(trg / r.price - 1, 0) + '). Target ' + money(tg) + ' (' + pct(tg / r.price - 1, 0) + '). Idea fails below ' + money(fail) + '.' + (hd.c === 'up' ? ' Hold window: ' + hd.t + '.' : '');
    return h('li', { tabindex: 0, role: 'link', title: full, onclick: function () { goSym(r.sym); }, onkeydown: function (e) { if (e.key === 'Enter') goSym(r.sym); } },
      h('span', { class: 'sym', text: r.sym }),
      h('span', { class: 'grow small' }, h('b', { class: 't-up', text: 'target ' + pct(tg / r.price - 1, 0) }), h('span', { class: 'muted', text: ' · stop ' + pct(fail / r.price - 1, 0) + ' · break ' + money(trg) + (hd.c === 'up' ? ' · hold ' + hd.t.replace('about ', '') : '') })),
      chip(r),
      sz ? h('span', { class: 'hide-s' }, pillEl(sz, 'none', 'Company size by market value')) : null,
      h('span', { class: 'n small', text: money(r.price) }),
      r.rr != null ? pillEl(r.rr.toFixed(1) + ':1', 'mixed', 'Reward vs risk') : null,
      pillEl(String(Math.round(r.bs)), 'up', 'Buy-low score out of 100'));
  }
  var TIRED = { m: 'momentum fading', d: 'RSI lower than at its last high', h: 'heavy selling this week', l: 'just closed below its 20-day average' };
  function sellReasons(r) {
    var out = [], p = patOf(r);
    if (r.r60 != null && r.r60 >= 0.15) out.push('up ' + Math.round(r.r60 * 100) + '% in 3 months');
    if (r.e20 >= 0.05) out.push(Math.round(r.e20 * 100) + '% above its 20-day average');
    if (r.rsi > 65) out.push('RSI ' + Math.round(r.rsi) + (r.rsi >= 70 ? ' (stretched)' : ''));
    (r.tr || []).forEach(function (k) { out.push(TIRED[k]); });
    if (p && p.bias === 'd' && BEAR.indexOf(p.key) >= 0) out.push(patLabel(p).toLowerCase());
    return out;
  }
  var TSH = { m: 'momentum fading', d: 'RSI divergence', h: 'heavy selling', l: 'lost 20-day avg' };
  function sellShort(r) {
    var o = [];
    if (r.r60 != null && r.r60 >= 0.15) o.push('+' + Math.round(r.r60 * 100) + '% in 3 mo');
    if (r.rsi > 65) o.push('RSI ' + Math.round(r.rsi));
    (r.tr || []).slice(0, 2).forEach(function (k) { o.push(TSH[k]); });
    return o.join(' · ');
  }
  function sellRow(r) {
    var sz = sizeOf(r.sym), why = sellReasons(r), avg = r.price / (1 + r.e20);
    var full = r.name + '. ' + why.join('; ') + '. Re-check on a close below ' + money(avg) + ' (20-day average).';
    return h('li', { tabindex: 0, role: 'link', title: full, onclick: function () { goSym(r.sym); }, onkeydown: function (e) { if (e.key === 'Enter') goSym(r.sym); } },
      h('span', { class: 'sym', text: r.sym }),
      h('span', { class: 'grow small' }, sellShort(r), h('span', { class: 'muted', text: ' · watch ' + money(avg) })),
      chip(r),
      sz ? h('span', { class: 'hide-s' }, pillEl(sz, 'none', 'Company size by market value')) : null,
      h('span', { class: 'n small', text: money(r.price) }),
      h('span', { class: 'n small ' + tone(r.d20), text: pct(r.d20, 0) }),
      pillEl(String(Math.round(r.ss)), 'down', 'Sell-high score out of 100'));
  }
  var celebrated = false, TD = { sort: 'strength', size: '', bp: '', sp: '', tr: 'swing' }, TD_MORE = false, TD_N = 30;
  function viewToday() {
    var liquid = R.filter(function (r) { return r.liq && !r.etf; });
    var inside = liquid.filter(function (r) { return r.st === 'i'; }).sort(function (a, b) { return b.score - a.score; });
    var broke = liquid.filter(function (r) { return r.st === 'a'; }).sort(function (a, b) { return (b.vr5 || 0) - (a.vr5 || 0); });
    var near = inside.filter(function (r) { return r.gap <= 0.03; }).length;
    var BUYS = liquid.filter(function (r) { return r.stg === 'B' && r.bs != null; }).sort(function (a, b) { return b.bs - a.bs; });
    var SELLS = liquid.filter(function (r) { return r.stg === 'T' && r.ss != null; }).sort(function (a, b) { return b.ss - a.ss; });
    var shapes = liquid.filter(function (r) { var p = patOf(r); return p && p.key.indexOf('stair') < 0; }).length;
    var talk = Object.keys(M).filter(function (s) { return BY[s]; }).sort(function (a, b) { return M[b].length - M[a].length || BY[b].score - BY[a].score; });
    var el = h('div', { class: 'stack' });
    function redraw() { var nv = viewToday(); if (el.parentNode) el.parentNode.replaceChild(nv, el); }
    // keep the strongest TD_N, apply the size filter, then the chosen order
    function arrange(items, getR) {
      var xs = items.slice(0, TD_N);
      if (TD.size) xs = xs.filter(function (x) { return sizeOf(getR(x).sym) === TD.size; });
      if (TD.sort === 'low') xs.sort(function (a, b) { return getR(a).price - getR(b).price; });
      if (TD.sort === 'high') xs.sort(function (a, b) { return getR(b).price - getR(a).price; });
      return xs.slice(0, TD_MORE ? TD_N : 6);
    }
    el.appendChild(h('div', { class: 'stats' },
      h('div', { class: 'stat' }, h('b', { text: R.filter(function (r) { return !r.etf; }).length.toLocaleString('en-US') }), h('span', { text: 'US stocks scanned' })),
      h('div', { class: 'stat' }, h('b', { text: R.filter(function (r) { return r.etf; }).length.toLocaleString('en-US') }), h('span', { text: 'ETFs scanned' })),
      h('div', { class: 'stat' }, h('b', { text: String(BUYS.length) }), h('span', { text: 'in the buy-low zone' })),
      h('div', { class: 'stat' }, h('b', { text: String(SELLS.length) }), h('span', { text: 'in the sell-high zone' })),
      h('div', { class: 'stat' }, h('b', { text: String(shapes) }), h('span', { text: 'chart patterns spotted' })),
      h('div', { class: 'stat' }, h('b', { text: String(talk.length) }), h('span', { text: 'stocks named by the sites on Picks' })),
      h('div', { class: 'panel soft', style: 'flex:1;min-width:260px;padding:8px 14px' }, h('label', { class: 'small muted', for: 'symsearch', text: 'Look up any stock' }), symSearch(goSym))));
    if (META.demo) el.appendChild(h('p', { class: 'notice bad', text: 'PRACTICE DATA. These stocks are made up so you can preview the design. The real site only ever uses real prices.' }));

    var sig = h('div', { class: 'plain' });
    function sigRow(r, t, i, side) {
      var why = [];
      (r.hz[i] || []).forEach(function (v, j) { if (v === side) why.push(HZS[i].checks[j][side > 0 ? 1 : 2]); });
      var l = lean(r.sym), ret = r[HZS[i].ret], sz = sizeOf(r.sym), hd = holdOf(r);
      return h('li', { tabindex: 0, role: 'link', title: why.join('. '), onclick: function () { goSym(r.sym); }, onkeydown: function (e) { if (e.key === 'Enter') goSym(r.sym); } },
        h('span', { class: 'sym', text: r.sym }),
        h('span', { class: 'grow' }, h('div', { class: 'small', text: r.name }), h('div', { class: 'muted small', text: (side > 0 ? 'Hold ' + hd.t + ' · ' : '') + why.slice(0, 2).join(' · ') })),
        h('span', { class: 'hide-s' }, countsPill(r.sym)),
        sz ? h('span', { class: 'hide-s' }, pillEl(sz, 'none', 'Company size by market value')) : null,
        h('span', { class: 'n small', text: money(r.price) }),
        h('span', { class: 'n small ' + tone(ret), text: ret == null ? '-' : pct(ret, 0) }),
        pillEl((t > 0 ? '+' : '') + t + ' of 5', side > 0 ? 'up' : 'down'));
    }
    var i = HZ_SEL, hzd = HZS[i], buy = [], sell = [];
    liquid.forEach(function (r) { var t = hzTotal(r, i); if (t == null) return; if (t >= 3) buy.push([r, t]); else if (t <= -3) sell.push([r, t]); });
    buy.sort(function (a, b) { return b[1] - a[1] || b[0].score - a[0].score; });
    sell.sort(function (a, b) { return a[1] - b[1] || a[0].score - b[0].score; });
    var chips = h('div', { class: 'chips' });
    HZS.forEach(function (x, k) { chips.appendChild(h('button', { class: 'chip' + (k === i ? ' on' : ''), type: 'button', text: x.label, onclick: function () { HZ_SEL = k; redraw(); } })); });
    function mkSizes() {
      var sizes = h('div', { class: 'chips' });
      [['', 'All sizes']].concat(SIZES).forEach(function (x) { sizes.appendChild(h('button', { class: 'chip' + (TD.size === x[0] ? ' on' : ''), type: 'button', text: x[1], onclick: function () { TD.size = x[0]; redraw(); } })); });
      return sizes;
    }
    function mkSort() {
      var sortSel = h('select', { 'aria-label': 'Order', style: 'width:auto' });
      [['strength', 'Strongest signal first'], ['low', 'Price: low to high'], ['high', 'Price: high to low']].forEach(function (o) { var op = h('option', { value: o[0], text: o[1] }); if (TD.sort === o[0]) op.selected = true; sortSel.appendChild(op); });
      sortSel.addEventListener('change', function () { TD.sort = sortSel.value; redraw(); });
      return sortSel;
    }
    function col(title, rows, side, empty) {
      var shown = arrange(rows, function (x) { return x[0]; }), ul = h('ul', { class: 'list' });
      shown.forEach(function (x) { ul.appendChild(sigRow(x[0], x[1], i, side)); });
      if (!shown.length) ul.appendChild(h('li', { class: 'muted', style: 'cursor:default', text: TD.size && rows.length ? 'None of the ' + TD_N + ' strongest are ' + TD.size.toLowerCase() + ' companies (or their size is not known).' : empty }));
      var all = h('button', { class: 'btn ghost', type: 'button', style: 'margin-top:8px', text: 'See all ' + rows.length + ' in the screener', onclick: function () { F = Object.assign({}, DEF, { hz: String(i), hzside: side > 0 ? 'buy' : 'sell', sort: 'hz', dir: side > 0 ? -1 : 1 }); go('#screener'); } });
      return h('div', null, h('h3', { text: title + ' (' + rows.length + ')' }), ul, rows.length > 8 ? all : null);
    }
    sig.appendChild(h('h3', { text: 'Buy and sell signals by time span' }));
    sig.appendChild(h('p', { class: 'small muted', style: 'margin:4px 0 8px', text: 'Pick how far ahead you are looking. Each stock gets five chart checks for that time span (+1 good, 0 unclear, -1 bad). Three or more points in one direction makes the list. Liquid stocks only. Showing ' + hzd.label.toLowerCase() + ': ' + hzd.span + '.' + (i >= 2 ? ' Year and 1+ year signals use slow trends and could not be history-checked with 2 years of free data.' : '') }));
    sig.appendChild(chips);
    sig.appendChild(h('div', { class: 'grid2', style: 'margin-top:10px' }, col('Chart looks ok to buy', buy, 1, 'No liquid stock has 3 or more good checks for this time span.'), col('Chart looks ok to sell', sell, -1, 'No liquid stock has 3 or more bad checks for this time span.')));
    sig.appendChild(h('p', { class: 'small muted', style: 'margin-top:6px', text: '"Hold" is a chart-based window: the longest time span on which the stock looks ok to buy. It is a guideline for reviewing, not advice. These signals come from price charts only and know nothing about earnings, news or your own situation. The Track record tab shows how week and month signals did in past data.' }));
    function setupCol(title, sub, list, side, rowFn, key, empty) {
      var f = list;
      if (TD[key]) f = list.filter(function (r) { var p = patOf(r); return p && p.key === TD[key]; });
      var shown = arrange(f, function (x) { return x; }), ul = h('ul', { class: 'list' });
      shown.forEach(function (r) { ul.appendChild(rowFn(r)); });
      if (!shown.length) ul.appendChild(h('li', { class: 'muted', style: 'cursor:default', text: TD.size && f.length ? 'None of the ' + TD_N + ' strongest are ' + TD.size.toLowerCase() + ' companies (or their size is not known).' : empty }));
      var cnt = {};
      list.forEach(function (r) { var p = patOf(r); if (p && ((side > 0 && bullPat(r)) || (side < 0 && p.bias === 'd' && BEAR.indexOf(p.key) >= 0))) cnt[p.key] = (cnt[p.key] || 0) + 1; });
      var keys = Object.keys(cnt).sort(function (a, b) { return cnt[b] - cnt[a]; }), chips = null;
      if (keys.length) {
        chips = h('div', { class: 'chips', style: 'margin:6px 0' });
        [['', 'Any shape']].concat(keys.map(function (k) { return [k, PAT[k].n + ' (' + cnt[k] + ')']; })).forEach(function (x) { chips.appendChild(h('button', { class: 'chip' + (TD[key] === x[0] ? ' on' : ''), type: 'button', text: x[1], onclick: function () { TD[key] = x[0]; redraw(); } })); });
      }
      var all = list.length > 8 ? h('button', { class: 'btn ghost', type: 'button', style: 'margin-top:8px', text: 'See all ' + list.length + ' in the screener', onclick: function () { F = Object.assign({}, DEF, { stg: side > 0 ? 'B' : 'T', sort: side > 0 ? 'bs' : 'ss', dir: -1 }); go('#screener'); } }) : null;
      return h('div', null, h('h3', { text: title + ' (' + list.length + ')' }), h('p', { class: 'muted small', style: 'margin-top:2px', text: sub }), chips, ul, all);
    }

    var ixs = h('div');
    if (IXR.length) {
      var tiles = h('div', { class: 'stats' });
      IXR.forEach(function (r) {
        var up = r.d1 >= 0;
        tiles.appendChild(h('div', { class: 'stat ixt', tabindex: 0, role: 'link', title: 'Open the chart for ' + r.name, onclick: function () { goSym(r.sym); }, onkeydown: function (e) { if (e.key === 'Enter') goSym(r.sym); } },
          h('b', { text: Math.round(r.price).toLocaleString('en-US') }), h('span', { text: r.name }),
          h('span', { class: 'small ' + (up ? 't-up' : 't-down'), text: pct(r.d1, 1) + ' today · ' + pct(r.d20, 1) + ' in 20 days' }), h('span', {}, r.stg && STG[r.stg] ? pillEl(STG[r.stg][0], STG[r.stg][1], STG[r.stg][2]) : null)));
      });
      ixs.appendChild(tiles);
    }
    var SWS = liquid.filter(function (r) { return r.sw; }).sort(function (a, b) { return b.sw[0] - a.sw[0]; });
    var DYS = liquid.filter(function (r) { return r.dy; }).sort(function (a, b) { return b.dy[0] - a.dy[0]; });
    var RL = { pat: 'Chart pattern', brk: 'Breakout on volume', pull: 'Pullback to 20-day average', macd: 'MACD turned up', cdl: 'Candlestick', vol: 'Heavy volume', move: 'Big move today', lvl: 'At a key level' };
    function trigText(why) {
      return why.filter(function (w) { return ['trend', 'adm', 'liq'].indexOf(w[0]) < 0; }).map(function (w) { return w[0] === 'pat' ? w[1].split(',')[0] : w[0] === 'cdl' ? w[1].replace('candlestick: ', '') : RL[w[0]] || w[1]; }).join(' + ');
    }
    function tradeRow(r, kind) {
      var o = kind === 'swing' ? r.sw : r.dy, why = o[kind === 'swing' ? 4 : 5], sz = sizeOf(r.sym);
      var tip = r.name + '. Why: ' + why.map(function (w) { return w[1]; }).join('; ') + '.' + (kind === 'swing' ? ' Stop ' + money(o[1]) + ', target ' + money(o[2]) + '.' : '');
      return h('li', { tabindex: 0, role: 'link', title: tip, onclick: function () { goSym(r.sym); }, onkeydown: function (e) { if (e.key === 'Enter') goSym(r.sym); } },
        h('span', { class: 'sym', text: r.sym }),
        h('span', { class: 'grow small' }, trigText(why), kind === 'swing' ? h('span', { class: 'muted', text: ' · stop ' + money(o[1]) + ' · target ' + money(o[2]) }) : h('span', { class: 'muted', text: ' · ' + (o[1] === 'up' ? 'leans up' : o[1] === 'down' ? 'leans down' : 'no lean') + ' · moves ' + (o[4] * 100).toFixed(1) + '% a day' })),
        sz ? h('span', { class: 'hide-s' }, pillEl(sz, 'none', 'Company size by market value')) : null,
        h('span', { class: 'n small', text: money(r.price) }),
        kind === 'swing' ? pillEl(o[3].toFixed(1) + ':1', 'mixed', 'Reward vs risk') : pillEl(o[3].toFixed(1) + 'x vol', o[3] >= 2 ? 'up' : 'watch', 'Today\'s volume against its 20-day average'),
        pillEl(String(Math.round(o[0])), kind === 'swing' ? 'up' : 'watch', 'Score out of 100'));
    }
    function tcol(title, sub, list, kind, empty) {
      var xs = arrange(list, function (x) { return x; }), ul = h('ul', { class: 'list cmp' });
      xs.forEach(function (r) { ul.appendChild(tradeRow(r, kind)); });
      if (!xs.length) ul.appendChild(h('li', { class: 'muted', style: 'cursor:default', text: TD.size && list.length ? 'None of the strongest are ' + TD.size.toLowerCase() + ' companies.' : empty }));
      return h('div', null, h('h3', { text: title + ' (' + list.length + ')' }), h('p', { class: 'muted small', style: 'margin-top:2px', text: sub }), ul);
    }
    var tp = h('div', { class: 'panel' }, h('h2', { text: 'Trade ideas: swing and day' }),
      h('p', { class: 'small muted', style: 'margin:4px 0 8px', text: 'Each row says which pattern or indicator put it on the list. Hover (or press and hold) a row for every reason. Both lists use end-of-day prices and volume, so they are watch lists for the next session, not live signals.' }),
      h('div', { class: 'grid2' },
        tcol('Swing trades: a few days to a few weeks', 'Needs an uptrend plus a trigger: a bullish chart pattern near its breakout level, a pullback to the rising 20-day average, a volume breakout, a MACD turn or a bullish candlestick. Shows a stop and a target.', SWS, 'swing', 'No liquid stock has a swing setup today.'),
        tcol('Day trades: busy stocks to watch tomorrow', 'Heavy volume, big daily range and a decision level. This site has no intraday prices, so it cannot tell you when to enter. It only says which stocks are active enough to be worth watching.', DYS, 'day', 'No liquid stock is unusually active today.')),
      h('p', { class: 'small muted', style: 'margin-top:8px', text: 'Day trading is risky and most people who try it lose money. Swing trades can gap past a stop overnight. Neither list is advice.' }));
    var AIR = liquid.filter(function (r) { return r.ai && r.etf !== 2; });
    var AIB = AIR.filter(function (r) { return r.ai[0] != null && r.st === 'i'; }).sort(function (a, b) { return b.ai[0] - a.ai[0]; });
    var AIS = AIR.filter(function (r) { return r.ai[2] != null; }).sort(function (a, b) { return b.ai[2] - a.ai[2]; });
    var AID = AIR.filter(function (r) { return r.ai[4] != null && r.dv >= 10e6; }).sort(function (a, b) { return b.ai[4] - a.ai[4]; });
    function aiRow(r, k) {
      var a = r.ai, p = k === 'b' ? a[0] : k === 's' ? a[2] : a[4], why = k === 'd' ? [] : (k === 'b' ? a[10] : a[11]) || [], sz = sizeOf(r.sym);
      var human = k === 'b' ? (r.score >= 60) : k === 's' ? !!r.sw : !!r.dy;
      var tip = r.name + '. The AI methods put this on the list because of ' + (why.length ? why.join(' and ') : 'its overall mix of chart measurements') + '. Estimated price in 10 trading days: ' + money(a[6]) + ' to ' + money(a[8]) + ' (middle ' + money(a[7]) + ').';
      return h('li', { tabindex: 0, role: 'link', title: tip, onclick: function () { goSym(r.sym); }, onkeydown: function (e) { if (e.key === 'Enter') goSym(r.sym); } },
        h('span', { class: 'sym', text: r.sym }),
        h('span', { class: 'grow small' }, why.length ? why.join(' + ') : 'overall mix of chart measurements', h('span', { class: 'muted', text: ' · likely range ' + money(a[6]) + ' to ' + money(a[8]) })),
        sz ? h('span', { class: 'hide-s' }, pillEl(sz, 'none', 'Company size by market value')) : null,
        h('span', { class: 'n small', text: money(r.price) }),
        human ? pillEl('human list too', 'mixed', 'The site\'s rule-based methods also like this stock') : null,
        pillEl(Math.round(p * 100) + '%', 'up', k === 'b' ? 'Estimated chance of closing above its 20-day high within 10 trading days' : k === 's' ? 'Estimated chance of rising 2.5 typical daily moves before falling 1.5, within 10 trading days' : 'Estimated chance tomorrow closes up at least one typical daily move'));
    }
    function aicol(title, sub, list, k, empty) {
      var xs = arrange(list, function (x) { return x; }), ul = h('ul', { class: 'list cmp' });
      xs.forEach(function (r) { ul.appendChild(aiRow(r, k)); });
      if (!xs.length) ul.appendChild(h('li', { class: 'muted', style: 'cursor:default', text: empty }));
      return h('div', null, h('h3', { text: title }), h('p', { class: 'muted small', style: 'margin-top:2px', text: sub }), ul);
    }
    var aip = null;
    if (AIR.length) {
      aip = h('div', { class: 'panel' }, h('h2', { text: 'Based on AI methods' }),
        h('p', { class: 'small muted', style: 'margin:4px 0 8px', text: 'These lists come from models this site trains on its own real price history every run (no outside AI service). Each percentage is the model\'s estimated chance, not a promise. Hover a row for the reasons and the estimated price range for the next 10 trading days. "Human list too" means the site\'s rule-based methods also like the stock. The Track record tab shows whether the AI picks beat the human methods on days the models never saw.' }),
        h('div', { class: 'grid2' },
          aicol('These stocks are near a breakout', 'Still under their 20-day high. The percentage is the estimated chance of closing above it within 10 trading days.', AIB, 'b', 'No stock stands out today.'),
          aicol('AI swing trades', 'The percentage is the estimated chance of rising 2.5 typical daily moves before falling 1.5, within 10 trading days.', AIS, 's', 'No stock stands out today.')),
        h('div', { style: 'margin-top:12px' }, aicol('AI day trades: busy stocks to watch tomorrow', 'Needs $10 million or more traded a day. The percentage is the estimated chance tomorrow closes up at least one typical daily move. This site has no intraday prices, so it cannot time an entry.', AID, 'd', 'No stock stands out today.')),
        h('p', { class: 'small muted', style: 'margin-top:8px', text: 'Models learn from the past, and markets change. Treat these as ideas to study, not instructions to trade.' }));
    }
    var PENS = R.filter(function (r) { return !r.etf && r.price < 5 && r.dv >= 250000 && r.st === 'i'; }).sort(function (a, b) { return b.score - a.score; }).slice(0, 12);
    var pen = h('details', { class: 'panel soft' }, h('summary', { class: 'sym', style: 'cursor:pointer', text: 'Penny stocks under $5 (high risk): ' + R.filter(function (r) { return !r.etf && r.price < 5; }).length + ' scanned' }));
    var pul = h('ul', { class: 'list cmp' });
    PENS.forEach(function (r) { pul.appendChild(h('li', { tabindex: 0, role: 'link', onclick: function () { goSym(r.sym); } }, h('span', { class: 'sym', text: r.sym }), h('span', { class: 'grow small', text: r.name + ' · ' + r.ex }), chip(r), h('span', { class: 'n small', text: money(r.price) }), scoreCell(r.score))); });
    pen.appendChild(h('div', { style: 'margin-top:10px' }, h('p', { class: 'notice bad', text: 'Penny stocks swing wildly, trade thinly and are often targeted by pump-and-dump schemes. Most of the stocks on lists like stocksunder1.org trade over the counter (OTC), which this site cannot list automatically. To scan specific ones, put their tickers in pennies.txt. All listed stocks under $5 are scanned: use the Screener filter "Price: under $5".' }),
      h('p', { class: 'small muted', style: 'margin:6px 0', text: 'Highest readiness among stocks under $5 that trade at least $250,000 a day and have not broken out:' }), pul));
    var bsp = h('div', { class: 'panel' });
    bsp.appendChild(h('h2', { text: 'Buy low before the breakout. Sell high after it.' }));
    bsp.appendChild(h('p', { class: 'small muted', style: 'margin:4px 0 8px', text: 'Left: liquid stocks that sit low and quiet in their recent range, still under the level they need to break, with room to run and a clear place where the idea fails. Right: stocks that already ran up, sit near their highs, and show signs of tiring. Closing prices only. Tap a stock to see its chart and the reasons.' }));
    bsp.appendChild(h('div', { style: 'display:flex;flex-wrap:wrap;gap:8px;align-items:center' }, h('label', { class: 'small muted', text: 'Order ' }, mkSort()), mkSizes()));
    bsp.appendChild(h('p', { class: 'small muted', style: 'margin-top:6px', text: 'Order and size apply to the ' + TD_N + ' strongest stocks in each list. Company size comes from Yahoo and is known for the strongest names, not every stock.' }));
    bsp.appendChild(h('div', { class: 'grid2', style: 'margin-top:10px' },
      setupCol('Low and quiet: buy zone', 'Score 0 to 100. The pill with a colon is reward vs risk: how far up to the target compared with how far down to where the idea fails.', BUYS, 1, buyRow, 'bp', 'No liquid stock is in the buy-low zone today. That is normal on some days.'),
      setupCol('High and tired: sell zone', 'Score 0 to 100. If you own one, these are the stocks whose charts say take a closer look.', SELLS, -1, sellRow, 'sp', 'No liquid stock looks tired at the top today.')));
    bsp.appendChild(h('p', { style: 'margin-top:8px;display:flex;gap:8px;flex-wrap:wrap' }, h('button', { class: 'btn ghost', type: 'button', text: TD_MORE ? 'Show fewer' : 'Show more (up to ' + TD_N + ' each)', onclick: function () { TD_MORE = !TD_MORE; redraw(); } }),
      h('button', { class: 'btn', type: 'button', text: 'Spread my money across these', onclick: function () { go('#spread'); } })));
    bsp.appendChild(h('p', { class: 'small muted', style: 'margin-top:8px', text: 'These are chart setups for learning, not advice. A setup can fail: that is why every buy-low row shows where the idea fails. The Track record tab shows how these scores did in past data.' }));
    if ((BW.ixnotes || []).length) el.appendChild(h('p', { class: 'notice', text: 'Data notes from the last update: ' + BW.ixnotes.join('. ') + '.' }));
    el.appendChild(ixs);
    el.appendChild(bsp);
    if (aip) el.appendChild(aip);
    el.appendChild(tp);
    var ETFS = R.filter(function (r) { return r.etf === 1 && r.liq; });
    var ELIST = {
      low: ETFS.filter(function (r) { return r.stg === 'B' && r.bs != null; }).sort(function (a, b) { return b.bs - a.bs; }),
      hold: ETFS.filter(function (r) { var a = hzTotal(r, 2), b = hzTotal(r, 3), p = patOf(r); return a != null && b != null && a >= 3 && b >= 3 && r.stg !== 'D' && r.stg !== 'T' && r.d252 != null && r.d252 >= 0.05 && r.d252 <= 1.5 && !(p && p.bias === 'd'); }).sort(function (a, b) { return (hzTotal(b, 2) + hzTotal(b, 3)) - (hzTotal(a, 2) + hzTotal(a, 3)) || b.score - a.score; }),
      sell: ETFS.filter(function (r) { return r.stg === 'T' && r.ss != null; }).sort(function (a, b) { return b.ss - a.ss; })
    };
    function etfRow(r, k) {
      var hd = holdOf(r), p = patOf(r), tg = bullPat(r) && bullPat(r).tgt != null ? bullPat(r).tgt : r.tgt;
      var info = k === 'low' ? h('span', { class: 'grow small' }, h('b', { class: 't-up', text: 'target ' + pct(tg / r.price - 1, 0) }), h('span', { class: 'muted', text: ' · stop ' + pct(r.lo / r.price - 1, 0) + (hd.c === 'up' ? ' · hold ' + hd.t.replace('about ', '') : '') }))
        : k === 'hold' ? h('span', { class: 'grow small' }, h('span', { class: tone(r.d252), text: (r.d252 != null ? pct(r.d252, 0) : '-') + ' in a year' }), h('span', { class: 'muted', text: ' · hold ' + hd.t.replace('about ', '') + ' · re-check under ' + pct(r.lo / r.price - 1, 0) }))
        : h('span', { class: 'grow small', text: sellShort(r) });
      return h('li', { tabindex: 0, role: 'link', title: r.name, onclick: function () { goSym(r.sym); }, onkeydown: function (e) { if (e.key === 'Enter') goSym(r.sym); } },
        h('span', { class: 'sym', text: r.sym }), info, chip(r), h('span', { class: 'n small', text: money(r.price) }), pillEl(String(Math.round(k === 'sell' ? r.ss : k === 'low' ? r.bs : r.score)), k === 'sell' ? 'down' : 'up', 'Score out of 100'));
    }
    function ecol(title, sub, k, empty) {
      var xs = ELIST[k].slice(), ul = h('ul', { class: 'list cmp' });
      if (TD.sort === 'low') xs.sort(function (a, b) { return a.price - b.price; });
      if (TD.sort === 'high') xs.sort(function (a, b) { return b.price - a.price; });
      xs.slice(0, TD_MORE ? 15 : 6).forEach(function (r) { ul.appendChild(etfRow(r, k)); });
      if (!xs.length) ul.appendChild(h('li', { class: 'muted', style: 'cursor:default', text: empty }));
      return h('div', null, h('h3', { text: title + ' (' + ELIST[k].length + ')' }), h('p', { class: 'muted small', style: 'margin-top:2px', text: sub }), ul,
        ELIST[k].length > 6 ? h('button', { class: 'btn ghost', type: 'button', style: 'margin-top:8px', text: 'See all ' + ELIST[k].length + ' in the screener', onclick: function () { F = Object.assign({}, DEF, { kind: 'etf' }, k === 'low' ? { stg: 'B', sort: 'bs', dir: -1 } : k === 'sell' ? { stg: 'T', sort: 'ss', dir: -1 } : { hz: '2', hzside: 'buy', sort: 'hz', dir: -1 }); go('#screener'); } }) : null);
    }
    var etp = h('div', { class: 'panel' }, h('h2', { text: 'ETF ideas' }),
      h('p', { class: 'small muted', style: 'margin:4px 0 8px', text: 'An ETF holds many stocks or bonds in one purchase, so one bad company hurts less. These lists use the same chart rules as stocks. Leveraged, inverse, volatility, covered-call and similar ETFs are scanned but left out of these lists because they can lose value quickly or erode over time. Order follows the price control above.' }),
      h('div', { class: 'grid3' },
        ecol('Low and quiet', 'Sitting low in a quiet range, under their breakout level.', 'low', 'No liquid ETF is in the buy-low zone today.'),
        ecol('Steady uptrend, long hold', 'Chart looks ok to buy for a year and for 1+ years, up 5% to 150% over the year, no bearish shape. Strongest checks first. A gain above 150% is left out because it usually means a narrow or volatile fund.', 'hold', 'No liquid ETF passes both long-term checks today.'),
        ecol('High and tired', 'Ran up, near highs, with signs of tiring.', 'sell', 'No liquid ETF looks tired at the top today.')),
      h('p', { class: 'small muted', style: 'margin-top:8px', text: 'Charts do not show an ETF\'s fees, what it holds or how it is built. Check those before buying. Not advice.' }));
    el.appendChild(etp);
    el.appendChild(pen);
    el.appendChild(h('details', { class: 'panel soft' }, h('summary', { class: 'sym', style: 'cursor:pointer', text: 'Chart signals by time span (this week, month, year, 1+ years)' }), h('div', { style: 'margin-top:10px' }, sig)));

    function listPanel(title, sub, rows, fn, empty) {
      var ul = h('ul', { class: 'list' }), shown = arrange(rows, function (x) { return x; });
      shown.forEach(function (r) { ul.appendChild(stockRow(r, fn(r))); });
      if (!shown.length) ul.appendChild(h('li', { class: 'muted', text: TD.size && rows.length ? 'None match the size filter.' : empty }));
      return h('div', { class: 'panel' }, h('h3', { text: title }), h('p', { class: 'muted small', text: sub }), ul);
    }
    var bo = h('div', { class: 'grid3' },
      listPanel('Closest to a breakout', 'Highest breakout readiness (0 to 100) among liquid stocks that have not broken out yet.', inside,
        function (r) { return h('span', { class: 'small' }, h('span', { class: 'n', text: money(r.price) + ' ' }), scoreCell(r.score), h('span', { class: 't-up', text: ' up to ' + pct(r.tpct, 0) })); }, 'No liquid stocks to show.'),
      listPanel('Just broke out', 'Closed above their 20-day high. Sorted by how heavy the volume was.', broke,
        function (r) { return h('span', { class: 'small' }, h('span', { class: 'n', text: money(r.price) + ' ' }), pillEl(r.vr5 != null && r.vr5 >= 1.4 ? 'strong volume' : 'light volume', r.vr5 != null && r.vr5 >= 1.4 ? 'up' : 'watch'), ' ', h('b', { class: 'n', text: r.vr5 != null ? r.vr5.toFixed(1) + 'x' : '-' })); }, 'No liquid stock closed above its 20-day high today.'),
      listPanel('Sites are talking about', 'Stocks named in the latest headlines on the Picks tab.', talk.map(function (s) { return BY[s]; }),
        function (r) { var c = stanceCounts(r.sym); return h('span', { class: 'small' }, h('span', { class: 'n', text: money(r.price) + ' ' }), countsPill(r.sym) || pillEl(c.n + ' x', 'mixed')); }, 'No headlines named a scanned stock today.'));
    el.appendChild(h('details', { class: 'panel soft', open: window.innerWidth > 700 ? 'open' : null }, h('summary', { class: 'sym', style: 'cursor:pointer', text: 'Breakout watch and site mentions' }), h('div', { style: 'margin-top:10px' }, bo)));
    if (!celebrated && !reduce && broke.some(function (r) { return r.vr5 != null && r.vr5 >= 1.4; })) { celebrated = true; confetti(); }
    return el;
  }

  // ------------------------------------------------------------ SPREAD (diversification)
  var SP = { amount: 10000, n: 8, per: 2, src: 'buy', mid: false };
  var SP_SRC = [['buy', 'Low and quiet (buy zone)'], ['break', 'Just broke out'], ['month', 'Chart looks ok to buy this month']];
  function spreadCands() {
    var liquid = R.filter(function (r) { return r.liq; });
    if (SP.src === 'buy') return liquid.filter(function (r) { return r.stg === 'B' && r.bs != null; }).sort(function (a, b) { return b.bs - a.bs; });
    if (SP.src === 'break') return liquid.filter(function (r) { return r.stg === 'K'; }).sort(function (a, b) { return (b.vr5 || 0) - (a.vr5 || 0); });
    return liquid.filter(function (r) { var t = hzTotal(r, 1); return t != null && t >= 3; }).sort(function (a, b) { return hzTotal(b, 1) - hzTotal(a, 1) || b.score - a.score; });
  }
  function viewSpread() {
    var el = h('div', { class: 'stack' });
    function redraw() { var nv = viewSpread(); if (el.parentNode) el.parentNode.replaceChild(nv, el); }
    function selBox(label, key, opts, num) {
      var s1 = h('select', { 'aria-label': label });
      opts.forEach(function (o) { var op = h('option', { value: o[0], text: o[1] }); if (String(SP[key]) === String(o[0])) op.selected = true; s1.appendChild(op); });
      s1.addEventListener('change', function () { SP[key] = num ? +s1.value : s1.value; redraw(); });
      return h('label', null, label, s1);
    }
    var amt = h('input', { type: 'number', min: 100, step: 100, value: SP.amount, inputmode: 'decimal', 'aria-label': 'Amount to invest' });
    amt.addEventListener('change', function () { var v = +amt.value; SP.amount = v >= 100 ? v : SP.amount; redraw(); });
    var midc = h('input', { type: 'checkbox' }); midc.checked = SP.mid; midc.addEventListener('change', function () { SP.mid = midc.checked; redraw(); });
    var ns = []; for (var q = 3; q <= 20; q++) ns.push([q, q + ' stocks']);
    el.appendChild(h('div', { class: 'panel' }, h('h2', { text: 'Spread your money' }),
      h('p', { class: 'small muted', style: 'margin:4px 0 8px', text: 'Putting a large amount into one or two stocks means one bad story can hurt a lot. This planner takes the strongest stocks from a list and spreads them across different sectors, so that no sector holds more than your limit. It then splits your amount evenly and counts whole shares.' }),
      h('div', { class: 'filters' }, h('label', null, 'Amount to invest ($)', amt), selBox('How many stocks', 'n', ns, true), selBox('Most from one sector', 'per', [[1, '1'], [2, '2'], [3, '3'], [4, '4']], true), selBox('Choose from', 'src', SP_SRC)),
      h('div', { class: 'checks' }, h('label', null, midc, 'Mid and large companies only (size is known for the strongest names only)'))));
    var cands = spreadCands(), alloc = SP.amount / SP.n, chosen = [], bySec = {}, skip = { price: 0, sector: 0, size: 0 };
    cands.forEach(function (r) {
      if (chosen.length >= SP.n) return;
      if (r.price > alloc) { skip.price++; return; }
      if (SP.mid) { var z = sizeOf(r.sym); if (z !== 'Large' && z !== 'Mid') { skip.size++; return; } }
      var sec = r.sec || 'Sector unknown';
      if ((bySec[sec] || 0) >= SP.per) { skip.sector++; return; }
      bySec[sec] = (bySec[sec] || 0) + 1; chosen.push(r);
    });
    if (!chosen.length) { el.appendChild(h('p', { class: 'notice', text: 'No stock fits these settings today. Try a different list, a higher limit per sector, or fewer stocks.' })); return el; }
    var per = SP.amount / chosen.length, rows = [], invested = 0, loss = 0, secs = {}, sizes = {}, unk = 0;
    chosen.forEach(function (r) {
      var p = patOf(r), fail = (SP.src === 'buy' && p && p.stop != null && bullPat(r)) ? p.stop : r.lo, sh = Math.floor(per / r.price), cost = sh * r.price, lo = sh * Math.max(0, r.price - fail);
      invested += cost; loss += lo;
      var sec = r.sec || 'Sector unknown'; secs[sec] = (secs[sec] || 0) + cost; if (!r.sec) unk++;
      var z = sizeOf(r.sym) || 'Size unknown'; sizes[z] = (sizes[z] || 0) + cost;
      rows.push({ r: r, sh: sh, cost: cost, fail: fail, loss: lo, sec: sec });
    });
    el.appendChild(h('div', { class: 'stats' },
      h('div', { class: 'stat' }, h('b', { text: String(chosen.length) }), h('span', { text: 'stocks chosen' })),
      h('div', { class: 'stat' }, h('b', { text: String(Object.keys(secs).length) }), h('span', { text: 'sectors covered' })),
      h('div', { class: 'stat' }, h('b', { text: money(invested) }), h('span', { text: 'invested (' + money(SP.amount - invested) + ' left as cash)' })),
      h('div', { class: 'stat' }, h('b', { class: 't-down', text: '-' + money(loss) }), h('span', { text: 'lost if every stock hit its fail level (' + (invested ? (loss / invested * 100).toFixed(1) : '0') + '%)' }))));
    if (chosen.length < SP.n) el.appendChild(h('p', { class: 'notice', text: 'Only ' + chosen.length + ' of ' + SP.n + ' stocks fit. Skipped: ' + skip.sector + ' because their sector was full, ' + skip.price + ' because one share costs more than the amount per stock' + (SP.mid ? ', ' + skip.size + ' because they are not known to be mid or large' : '') + '.' }));
    if (unk) el.appendChild(h('p', { class: 'notice', text: unk + ' of these have no sector information yet, so they count as one group ("Sector unknown") and their real mix may be different. Sectors are looked up for the strongest names each update.' }));
    var tb = h('tbody');
    rows.forEach(function (x) {
      var r = x.r;
      tb.appendChild(h('tr', { class: 'go', tabindex: 0, onclick: function () { goSym(r.sym); }, onkeydown: function (e) { if (e.key === 'Enter') goSym(r.sym); } },
        h('td', null, h('span', { class: 'sym', text: r.sym }), h('div', { class: 'muted small nm', text: r.name })), h('td', { class: 'small', text: x.sec }), h('td', null, sizeOf(r.sym) ? pillEl(sizeOf(r.sym), 'none') : h('span', { class: 'muted', text: '?' })),
        h('td', { class: 'n', text: money(r.price) }), h('td', { class: 'n', text: String(x.sh) }), h('td', { class: 'n', text: money(x.cost) }), h('td', { class: 'n hide-s', text: (x.cost / invested * 100).toFixed(0) + '%' }),
        h('td', { class: 'n hide-s', text: money(x.fail) }), h('td', { class: 'n t-down hide-s', text: '-' + money(x.loss) })));
    });
    el.appendChild(h('div', { class: 'panel' }, h('h3', { text: 'Your spread' }), h('div', { class: 'tw' }, h('table', null, h('thead', null, h('tr', null, [['Stock'], ['Sector'], ['Size'], ['Price', 1], ['Shares', 1], ['Cost', 1], ['Share', 1, 1], ['Idea fails below', 1, 1], ['Loss if it does', 1, 1]].map(function (t) { return h('th', { class: (t[1] ? 'r' : '') + (t[2] ? ' hide-s' : ''), text: t[0] }); }))), tb)),
      h('p', { class: 'small muted', style: 'margin-top:8px', text: 'Each stock gets an equal share of your amount, rounded down to whole shares. "Idea fails below" is the bottom of the stock\'s recent range (or the chart pattern\'s own fail level). "Loss if it does" is only the paper loss down to that price. Prices can gap past it, and fees are ignored.' })));
    function bars(title, map) {
      var box = h('div', null, h('h3', { text: title }));
      Object.keys(map).sort(function (a, b) { return map[b] - map[a]; }).forEach(function (k) {
        var i = h('i'); i.style.width = (map[k] / invested * 100) + '%';
        box.appendChild(h('div', { class: 'sbar', style: 'margin-top:6px' }, h('span', { class: 'nm2', text: k }), h('span', { class: 'bar' }, i), h('b', { class: 'n', text: (map[k] / invested * 100).toFixed(0) + '%' })));
      });
      return box;
    }
    el.appendChild(h('div', { class: 'panel grid2' }, bars('Where the money sits, by sector', secs), bars('By company size', sizes)));
    el.appendChild(h('div', { class: 'panel' }, h('h3', { text: 'What this does and does not do' }),
      h('ul', { class: 'ck' },
        h('li', null, h('b', { text: '•' }), h('span', { text: 'It limits how much any one sector can hold. It does not measure how closely stocks move together. Two stocks in different sectors can still fall on the same day, and a theme such as artificial intelligence cuts across sectors.' })),
        h('li', null, h('b', { text: '•' }), h('span', { text: 'It looks only at these stocks. It does not know what else you own, your goals, taxes or how long you can wait. A fund that holds many stocks is another way people spread out.' })),
        h('li', null, h('b', { text: '•' }), h('span', { text: 'Spreading out lowers the damage from one bad stock. It does not remove the chance of losing money, and it does not make a weak setup stronger.' })),
        h('li', null, h('b', { text: '•' }), h('span', { text: 'This is a learning tool, not advice. Never invest money you cannot afford to lose.' })))));
    return el;
  }

  // ------------------------------------------------------------ SCREENER
  var DEF = { aim: '', mo: '', cdf: '', kind: '', prange: '', ix: '', pen: '', stg: '', pat: '', sec: '', q: '', liquid: true, ex: '', sp: false, scoreMin: 0, state: '', up: false, rsi: '', tpctMin: '', vr: '', rec: false, outlook: '', pmin: '', pmax: '', hz: '', hzside: '', preset: '', sort: 'score', dir: -1, page: 0 };
  var F = Object.assign({}, DEF);
  var PRESETS = [
    ['near', 'Near a breakout', { state: 'i', scoreMin: 55 }, function (r) { return r.gap <= 0.03; }, 'Not broken out yet, within 3% of the 20-day high, readiness 55+.'],
    ['broke', 'Just broke out', { state: 'a' }, function (r) { return r.vr5 != null && r.vr5 >= 1.2; }, 'Closed above the 20-day high with volume at least 1.2x normal.'],
    ['coil', 'Coiling (squeeze)', { state: 'i' }, function (r) { return r.rank <= 0.2 && r.gap <= 0.06; }, 'Unusually quiet price, within 6% of the 20-day high.'],
    ['trend', 'Strong uptrend', { up: true, outlook: 'up' }, null, '20-day average above 50-day average, price above both, and the six-indicator outlook is leaning up.'],
    ['dip', 'Beaten down (RSI under 30)', { rsi: 'low' }, null, 'Sold hard recently. A bounce is possible but so is more falling. Higher risk.'],
    ['rec', 'Named by the sites', { rec: true }, null, 'Mentioned in the headlines on the Picks tab.'],
    ['buylow', 'Buy low (before breakout)', { stg: 'B', sort: 'bs' }, null, 'Quiet, low in its recent range, under its breakout level, with room to the target.'],
    ['sellhigh', 'Sell high (tired)', { stg: 'T', sort: 'ss' }, null, 'Ran up, near its highs, with signs of tiring.'],
    ['swingp', 'Swing-trade ideas', { sort: 'swg' }, function (r) { return !!r.sw; }, 'Uptrend plus a trigger such as a pattern, pullback, volume breakout, MACD turn or candlestick.'],
    ['dayp', 'Day-trade watch', { sort: 'dyl' }, function (r) { return !!r.dy; }, 'Heavy volume and a big daily range. Daily data only, no intraday prices.'],
    ['shape', 'Bullish shape forming', { sort: 'bs' }, function (r) { return !!bullPat(r); }, 'A bullish chart pattern from the guide is forming and has not confirmed yet.']
  ];
  var SORTS = {
    bs: function (r) { return r.bs == null ? -1 : r.bs; }, ss: function (r) { return r.ss == null ? -1 : r.ss; }, stg: function (r) { return r.stg; }, pat: function (r) { var p = patOf(r); return p ? p.name : ''; },
    hz: function (r) { var t = hzTotal(r, +F.hz); return t == null ? -9 : t; }, sym: function (r) { return r.sym; }, price: function (r) { return r.price; }, d1: function (r) { return r.d1; }, d20: function (r) { return r.d20; },
    score: function (r) { return r.score; }, sig: function (r) { return r.st === 'a' ? 100 : 100 - r.gap * 100; }, vs: function (r) { return r.price / r.hi - 1; },
    sq: function (r) { return 1 - r.rank; }, vr: function (r) { return r.vr5 == null ? -1 : r.vr5; }, rsi: function (r) { return r.rsi; },
    tpct: function (r) { return r.tpct; }, swing: function (r) { return r.swing == null ? -1 : r.swing; }, rec: function (r) { return (M[r.sym] || []).length; },
    cap: function (r) { return CAPS[r.sym] == null ? null : CAPS[r.sym]; }, dvol: function (r) { return r.dv == null ? null : r.dv; }, swg: function (r) { return r.sw ? r.sw[0] : null; }, dyl: function (r) { return r.dy ? r.dy[0] : null; }, aib: function (r) { return r.ai && r.ai[0] != null ? r.ai[0] : null; }, ais: function (r) { return r.ai && r.ai[2] != null ? r.ai[2] : null; }, aid: function (r) { return r.ai && r.ai[4] != null ? r.ai[4] : null; }, aip: function (r) { return r.ai && r.price ? r.ai[7] / r.price - 1 : null; }
  };
  function applyFilter() {
    var q = F.q.trim().toUpperCase(), pr = PRESETS.filter(function (p) { return p[0] === F.preset; })[0];
    var out = R.filter(function (r) {
      if (F.liquid && !r.liq && !F.pen) return false;
      if (F.kind === 'stock' && r.etf) return false;
      if (F.kind === 'etf' && r.etf !== 1 && r.etf !== 2) return false;
      if (F.kind === 'etfplain' && r.etf !== 1) return false;
      if (F.prange) { var pr_ = F.prange.split('-'); if (r.price < +pr_[0] || r.price >= +pr_[1]) return false; }
      if (F.pen === 'pen' && !(r.price < 5 && r.dv >= 100000)) return false;
      if (F.pen === 'sub1' && !(r.price < 1 && r.dv >= 100000)) return false;
      if (F.pen === 'sub01' && !(r.price < 0.1 && r.dv >= 25000)) return false;
      if (F.ix) { var xs_ = r.ix || []; if (F.ix === 'none') { if (xs_.length) return false; } else if (F.ix === 'any') { if (!xs_.length) return false; } else if (xs_.indexOf(F.ix) < 0) return false; }
      if (q && r.sym.indexOf(q) !== 0 && r.name.toUpperCase().indexOf(q) < 0) return false;
      if (F.ex && r.ex !== F.ex) return false;
      if (F.sp && !r.sp) return false;
      if (F.stg && r.stg !== F.stg) return false;
      if (F.sec && r.sec !== F.sec) return false;
      if (F.pat) { var pp = patOf(r); if (!pp || pp.key !== F.pat) return false; }
      if (F.aim) {
        var A = r.ai;
        if (!A) return false;
        if (F.aim === 'brk') { if (!(A[1] != null && A[1] >= 90 && r.st === 'i')) return false; }
        else if (F.aim === 'sw') { if (!(A[3] != null && A[3] >= 90)) return false; }
        else if (F.aim === 'day') { if (!(A[5] != null && A[5] >= 90 && r.dv >= 10e6)) return false; }
        else if (F.aim === 'up') { if (!(A[9] === 'k' && A[7] >= r.price * 1.01)) return false; }
        else if (F.aim === 'down') { if (!(A[9] === 'k' && A[7] <= r.price * 0.99)) return false; }
        else if (F.aim === 'agree') { if (!(A[1] != null && A[1] >= 90 && r.st === 'i' && r.score >= 60)) return false; }
        else if (F.aim === 'differ') { if (!(A[1] != null && A[1] >= 90 && r.st === 'i' && r.score < 40)) return false; }
      }
      if (F.mo) {
        var mk = r.mo || [];
        if (F.mo === 'bull2') { if (mk.filter(function (k) { return OSC[k] && OSC[k][2] === 'turn'; }).length < 2) return false; }
        else if (F.mo === 'bear2') { if (mk.filter(function (k) { return OSC[k] && OSC[k][1] === 'd'; }).length < 2) return false; }
        else if (F.mo === 'any') { if (!mk.length) return false; }
        else if (mk.indexOf(F.mo) < 0) return false;
      }
      if (F.cdf) {
        var ck = r.cd || [];
        if (F.cdf === 'bull') { if (!ck.some(function (k) { return CDL[k] && CDL[k][1] === 'u'; })) return false; }
        else if (F.cdf === 'bear') { if (!ck.some(function (k) { return CDL[k] && CDL[k][1] === 'd'; })) return false; }
        else if (F.cdf === 'any') { if (!ck.length) return false; }
        else if (ck.indexOf(F.cdf) < 0) return false;
      }
      if (r.score < F.scoreMin) return false;
      if (F.state && r.st !== F.state) return false;
      if (F.up && r.trend !== 20) return false;
      if (F.rsi === 'mid' && !(r.rsi >= 50 && r.rsi <= 70)) return false;
      if (F.rsi === 'low' && !(r.rsi < 30)) return false;
      if (F.rsi === 'high' && !(r.rsi > 70)) return false;
      if (F.tpctMin !== '' && r.tpct * 100 < +F.tpctMin) return false;
      if (F.vr !== '' && !(r.vr5 != null && r.vr5 >= +F.vr)) return false;
      if (F.rec && !(M[r.sym] || []).length) return false;
      if (F.outlook === 'up' && r.out < 3) return false;
      if (F.outlook === 'down' && r.out > -3) return false;
      if (F.pmin !== '' && r.price < +F.pmin) return false;
      if (F.pmax !== '' && r.price > +F.pmax) return false;
      if (F.hz !== '' && F.hzside !== '') { var ht = hzTotal(r, +F.hz); if (ht == null || (F.hzside === 'buy' && ht < 3) || (F.hzside === 'sell' && ht > -3)) return false; }
      if (pr && pr[3] && !pr[3](r)) return false;
      return true;
    });
    var f = SORTS[F.sort] || SORTS.score;
    out.sort(function (a, b) { var x = f(a), y = f(b); if (x == null || y == null) return x == null && y == null ? b.score - a.score : x == null ? 1 : -1; return (x < y ? -1 : x > y ? 1 : 0) * F.dir || b.score - a.score; });
    return out;
  }
  function viewScreener() {
    var el = h('div', { class: 'stack' }), results = h('div'), presetNote = h('p', { class: 'muted small' });
    var presetBox = h('div', { class: 'chips' });
    function paintPresets() {
      presetBox.textContent = '';
      PRESETS.forEach(function (p) {
        presetBox.appendChild(h('button', { class: 'chip' + (F.preset === p[0] ? ' on' : ''), type: 'button', text: p[1], onclick: function () {
          var keep = { liquid: F.liquid, q: F.q, ex: F.ex, sp: F.sp };
          var was = F.preset === p[0]; F = Object.assign({}, DEF, keep);
          if (!was) { F = Object.assign(F, p[2], { preset: p[0] }); }
          render(true);
        } }));
      });
      var cur = PRESETS.filter(function (p) { return p[0] === F.preset; })[0];
      presetNote.textContent = cur ? cur[1] + ': ' + cur[4] : 'Pick a preset, or set your own filters below.';
    }
    function ctl(label, node) { return h('label', null, label, node); }
    function ordSel() {
      var O = [['score|-1', 'Readiness, highest first'], ['cap|1', 'Company size: smallest to largest'], ['cap|-1', 'Company size: largest to smallest'], ['price|1', 'Price: low to high'], ['price|-1', 'Price: high to low'],
        ['bs|-1', 'Buy-low score'], ['ss|-1', 'Sell-high score'], ['swg|-1', 'Swing-trade score'], ['dyl|-1', 'Day-trade score'], ['aib|-1', 'AI breakout chance'], ['ais|-1', 'AI swing chance'], ['aid|-1', 'AI day-trade chance'], ['aip|-1', 'AI estimated 10-day change'], ['dvol|-1', 'Dollars traded a day']];
      var s2 = h('select', { 'aria-label': 'Order by' }), cur = F.sort + '|' + F.dir;
      O.forEach(function (o) { var op = h('option', { value: o[0], text: o[1] }); if (o[0] === cur) op.selected = true; s2.appendChild(op); });
      s2.addEventListener('change', function () { var p = s2.value.split('|'); F.sort = p[0]; F.dir = +p[1]; F.page = 0; paintResults(); });
      return s2;
    }
    function sel(key, opts) {
      var s = h('select', { 'aria-label': key });
      opts.forEach(function (o) { var op = h('option', { value: o[0], text: o[1] }); if (String(F[key]) === String(o[0])) op.selected = true; s.appendChild(op); });
      s.addEventListener('change', function () { F[key] = s.value; F.preset = F.preset; F.page = 0; paintResults(); });
      return s;
    }
    function num(key, ph) {
      var i = h('input', { type: 'number', placeholder: ph || '', value: F[key], inputmode: 'decimal', min: 0 });
      i.addEventListener('input', function () { F[key] = i.value; F.page = 0; paintResults(); });
      return i;
    }
    function check(key, text) {
      var cb = h('input', { type: 'checkbox' }); cb.checked = !!F[key];
      cb.addEventListener('change', function () { F[key] = cb.checked; F.page = 0; paintResults(); });
      return h('label', null, cb, text);
    }
    var q = h('input', { type: 'search', value: F.q, placeholder: 'Ticker or company', 'aria-label': 'Search' });
    q.addEventListener('input', function () { F.q = q.value; F.page = 0; paintResults(); });
    var exs = {}, secs = {}; R.forEach(function (r) { exs[r.ex] = 1; if (r.sec) secs[r.sec] = 1; });
    var exOpts = [['', 'All exchanges']].concat(Object.keys(exs).sort().map(function (x) { return [x, x]; }));
    var panel = h('details', { class: 'panel', open: window.innerWidth > 700 ? 'open' : null }, h('summary', { class: 'sym', style: 'cursor:pointer', text: 'Filters and presets' }), presetBox, presetNote,
      h('div', { class: 'filters' },
        ctl('Search', q), ctl('Exchange', sel('ex', exOpts)),
        ctl('Setup', sel('stg', [['', 'Any']].concat(Object.keys(STG).map(function (k) { return [k, STG[k][0]]; })))),
        ctl('Chart pattern', sel('pat', [['', 'Any']].concat(PAT_ORDER.map(function (k) { return [k, PAT[k].n]; })))),
        ctl('AI methods', sel('aim', [['', 'Any'], ['brk', 'AI: near a breakout (top 10%)'], ['sw', 'AI: swing-trade pick (top 10%)'], ['day', 'AI: day-trade watch (top 10%)'], ['up', 'AI price estimate is up 1%+ in 10 days'], ['down', 'AI price estimate is down 1%+ in 10 days'], ['agree', 'AI and human breakout methods agree'], ['differ', 'AI likes it, human score does not']])),
        ctl('Momentum oscillator', sel('mo', [['', 'Any'], ['any', 'Any oscillator signal'], ['bull2', '2 or more buying-turn signals'], ['bear2', '2 or more cooling or overbought signals']]
          .concat(Object.keys(OSC).filter(function (k) { return OSC[k][2] === 'turn'; }).map(function (k) { return [k, 'Turning up: ' + OSC[k][0]]; }))
          .concat(Object.keys(OSC).filter(function (k) { return OSC[k][2] === 'zone'; }).map(function (k) { return [k, 'Zone: ' + OSC[k][0]]; }))
          .concat(Object.keys(OSC).filter(function (k) { return OSC[k][2] === 'cool'; }).map(function (k) { return [k, 'Cooling: ' + OSC[k][0]]; })))),
        ctl('Candlestick pattern', sel('cdf', [['', 'Any'], ['any', 'Any candlestick today'], ['bull', 'Any bullish candlestick'], ['bear', 'Any bearish candlestick']]
          .concat(Object.keys(CDL).map(function (k) { return [k, CDL[k][0] + (CDL[k][1] === 'u' ? ' (bullish)' : CDL[k][1] === 'd' ? ' (bearish)' : '')]; })))),
        ctl('Type', sel('kind', [['', 'Stocks and ETFs'], ['stock', 'Stocks only'], ['etf', 'ETFs only (all)'], ['etfplain', 'ETFs, no leveraged or inverse']])),
        ctl('Price range', sel('prange', [['', 'Any'], ['0-1', 'Under $1'], ['1-5', '$1 to $5'], ['5-20', '$5 to $20'], ['20-50', '$20 to $50'], ['50-100', '$50 to $100'], ['100-500', '$100 to $500'], ['500-1000000', 'Over $500']])),
        ctl('Order by', ordSel()),
        ctl('Index', sel('ix', [['', 'Any'], ['SPX', 'S&P 500'], ['DJI', 'Dow Jones 30'], ['NDX', 'Nasdaq-100'], ['any', 'In any of these'], ['none', 'Not in these indexes']])),
        ctl('Price', sel('pen', [['', 'Any'], ['pen', 'Under $5 (penny stocks)'], ['sub1', 'Under $1'], ['sub01', 'Under 10 cents']])),
        ctl('Sector', sel('sec', [['', 'Any']].concat(Object.keys(secs).sort().map(function (k) { return [k, k]; })))),
        ctl('Min readiness score', sel('scoreMin', [[0, 'Any'], [40, '40+'], [55, '55+'], [65, '65+'], [75, '75+']])),
        ctl('Breakout status', sel('state', [['', 'Any'], ['i', 'Not broken out yet'], ['a', 'Above 20-day high']])),
        ctl('Six-indicator outlook', sel('outlook', [['', 'Any'], ['up', 'Leaning up'], ['down', 'Leaning down']])),
        ctl('RSI', sel('rsi', [['', 'Any'], ['mid', '50 to 70 (healthy)'], ['low', 'Under 30 (oversold)'], ['high', 'Over 70 (stretched)']])),
        ctl('Volume vs normal', sel('vr', [['', 'Any'], [1.2, '1.2x or more'], [1.4, '1.4x or more'], [2, '2x or more']])),
        ctl('Time span', sel('hz', [['', 'Any'], ['0', 'This week'], ['1', 'This month'], ['2', 'This year'], ['3', '1+ years']])),
        ctl('Chart signal for that span', sel('hzside', [['', 'Any'], ['buy', 'Looks ok to buy'], ['sell', 'Looks ok to sell']])),
        ctl('Min chart-target upside %', num('tpctMin', 'e.g. 10')), ctl('Price from $', num('pmin', 'min')), ctl('Price up to $', num('pmax', 'max'))),
      h('div', { class: 'checks' }, check('liquid', 'Liquid stocks only (price $5+, trades $2M+ a day)'), check('sp', 'S&P 500 only'), check('up', 'Uptrend only'), check('rec', 'Named by the sites'),
        h('button', { class: 'btn ghost', type: 'button', text: 'Reset', onclick: function () { F = Object.assign({}, DEF); render(true); } })));
    function paintResults() {
      var rows = applyFilter(), per = 25, pages = Math.max(1, Math.ceil(rows.length / per));
      F.page = Math.min(F.page, pages - 1);
      results.textContent = '';
      var heads = [['sym', 'Stock'], ['price', 'Price', 1], ['cap', 'Size', 1], ['d1', '1 day', 1, 1], ['d20', '20 days', 1, 1], ['score', 'Readiness'], ['sig', 'Signal'], ['stg', 'Setup'], ['pat', 'Pattern', 0, 1], ['vs', 'vs 20d high', 1], ['sq', 'Squeeze', 1, 1], ['vr', 'Volume', 1, 1], ['rsi', 'RSI', 1, 1], ['tpct', 'Chart target', 1], ['swing', '2wk swing', 1, 1], ['rec', 'Sites', 1, 1]];
      var tr = h('tr');
      heads.forEach(function (x) {
        var th = h('th', { class: 's' + (x[2] ? ' r' : '') + (x[3] ? ' hide-s' : '') + (F.sort === x[0] ? ' on' : ''), tabindex: 0, role: 'button', title: 'Sort by ' + x[1], text: x[1] + (F.sort === x[0] ? (F.dir < 0 ? ' ▼' : ' ▲') : '') });
        function sort() { if (F.sort === x[0]) F.dir = -F.dir; else { F.sort = x[0]; F.dir = x[0] === 'sym' || x[0] === 'cap' ? 1 : -1; } paintResults(); }
        th.addEventListener('click', sort); th.addEventListener('keydown', function (e) { if (e.key === 'Enter') sort(); });
        tr.appendChild(th);
      });
      var tb = h('tbody');
      rows.slice(F.page * per, F.page * per + per).forEach(function (r) {
        var f = flagOf(r), mm = (M[r.sym] || []).length, vs = r.price / r.hi - 1;
        tb.appendChild(h('tr', { class: 'go', tabindex: 0, onclick: function () { goSym(r.sym); }, onkeydown: function (e) { if (e.key === 'Enter') goSym(r.sym); } },
          h('td', null, h('span', { class: 'sym', text: r.sym }), h('div', { class: 'muted small nm', text: r.name + (r.ix && r.ix.length ? ' · ' + r.ix.map(function (k) { return IXN[k] || k; }).join(', ') : '') + (r.etf ? ' · ETF' + (r.etf === 2 ? ' (leveraged, inverse or special)' : '') : r.price < 5 ? ' · penny stock' : '') })),
          h('td', { class: 'n', text: money(r.price) }),
          h('td', { class: 'n small', title: CAPS[r.sym] != null ? 'Market value ' + capText(CAPS[r.sym]) : 'Market value not known for this stock', text: CAPS[r.sym] != null ? capText(CAPS[r.sym]) : '-' }),
          h('td', { class: 'n hide-s ' + tone(r.d1), text: pct(r.d1) }), h('td', { class: 'n hide-s ' + tone(r.d20), text: pct(r.d20) }),
          h('td', null, scoreCell(r.score)),
          h('td', null, f ? pillEl(f.t, f.c, f.tip) : h('span', { class: 'muted', text: '-' })),
          h('td', null, r.stg && r.stg !== '-' ? pillEl(STG[r.stg][0], STG[r.stg][1], STG[r.stg][2]) : h('span', { class: 'muted', text: '-' })),
          h('td', { class: 'small hide-s nm', text: (function () { var p = patOf(r); return p ? p.name + (p.state === 'c' ? ' ✓' : '') : '-'; })() }),
          h('td', { class: 'n ' + tone(vs), text: pct(vs) }),
          h('td', { class: 'n hide-s', text: pc0(1 - r.rank) }),
          h('td', { class: 'n hide-s', text: r.vr5 != null ? r.vr5.toFixed(1) + 'x' : '-' }),
          h('td', { class: 'n hide-s', text: Math.round(r.rsi) }),
          h('td', { class: 'n t-up', text: pct(r.tpct, 0) }),
          h('td', { class: 'n hide-s', text: r.swing != null ? '±' + (r.swing * 100).toFixed(0) + '%' : '-' }),
          h('td', { class: 'n hide-s', text: mm ? String(mm) : '-' })));
      });
      if (!rows.length) tb.appendChild(h('tr', null, h('td', { colspan: heads.length, class: 'muted', text: 'No stocks match these filters. Try Reset, or turn off a filter.' })));
      var prev = h('button', { class: 'btn ghost', type: 'button', text: 'Previous', onclick: function () { F.page--; paintResults(); } }); prev.disabled = F.page === 0;
      var next = h('button', { class: 'btn ghost', type: 'button', text: 'Next', onclick: function () { F.page++; paintResults(); } }); next.disabled = F.page >= pages - 1;
      results.appendChild(h('div', { class: 'pager' }, h('span', null, h('b', { text: rows.length.toLocaleString('en-US') }), ' stocks match. Click a row to open its chart. Click a column heading to sort.'), h('span', null, prev, ' Page ' + (F.page + 1) + ' of ' + pages + ' ', next)));
      results.appendChild(h('div', { class: 'tw panel', style: 'padding:6px 8px' }, h('table', null, h('thead', null, tr), tb)));
    }
    function render(full) { if (full) { var par = el.parentNode; var nv = viewScreener(); if (par) par.replaceChild(nv, el); return; } paintPresets(); paintResults(); }
    el.appendChild(panel); el.appendChild(results);
    paintPresets(); paintResults();
    return el;
  }

  function fold(title, sub, content, open) {
    return h('details', { class: 'panel', open: open ? 'open' : null }, h('summary', { class: 'sym', style: 'cursor:pointer', text: title }), sub ? h('p', { class: 'muted small', style: 'margin:4px 0 8px', text: sub }) : null, content);
  }
  // ------------------------------------------------------------ STOCK
  var BASE_EXPLAIN = {
    0: 'Closeness to the 20-day high. At or above the high earns all 30 points; the points shrink as the gap grows and reach zero at 8% below.',
    1: 'Quiet price squeeze. The quieter price has been compared with the last 100 days, the more of the 20 points it earns.',
    2: 'Trend. 20-day average above the 50-day average and price above both earns 20; one of the two tests earns 10.',
    3: 'Volume building. The last 5 days against the 20 days before them. Normal or lower earns 0, 1.4x or more earns all 10.',
    4: 'RSI between 50 and 70 earns 10; 40 to 50 or 70 to 80 earns 5.',
    5: 'MACD histogram above zero earns 10: upward momentum is growing.'
  };
  var PART_NAMES = ['Closeness to the 20-day high', 'Quiet price squeeze', 'Trend', 'Volume building', 'Momentum: RSI', 'Momentum: MACD'];
  var PART_MAX = [30, 20, 20, 10, 10, 10];
  function reading(r, k) {
    if (k === 0) return r.gap <= 0 ? (-r.gap * 100).toFixed(1) + '% above the 20-day high' : (r.gap * 100).toFixed(1) + '% below the 20-day high';
    if (k === 1) return 'Tighter than ' + Math.round((1 - r.rank) * 100) + '% of the last 100 days';
    if (k === 2) return r.trend === 20 ? 'Uptrend' : r.trend === 10 ? 'Mixed trend' : 'No uptrend';
    if (k === 3) return r.vr5 == null ? 'No volume data' : r.vr5.toFixed(1) + 'x normal volume';
    if (k === 4) return 'RSI ' + Math.round(r.rsi);
    return 'Histogram ' + (r.hist >= 0 ? '+' : '') + r.hist.toFixed(2);
  }
  function ckItem(ok, text, unknown) { return h('li', null, h('b', { class: unknown ? 'muted' : ok ? 't-up' : 't-down', text: unknown ? '?' : ok ? '✓' : '✗' }), h('span', { text: text })); }
  function setupPanel(r) {
    var st = STG[r.stg] || STG['-'];
    var pn = h('div', { class: 'panel' }, h('div', { class: 'head' }, h('h3', { text: 'Today\'s setup' }), pillEl(st[0], st[1], st[2])), h('p', { class: 'small muted', style: 'margin-top:4px', text: st[2] }));
    var yr = (r.hz && r.hz[2]) ? r.hz[2][0] : null, bul = bullPat(r);
    var b = h('ul', { class: 'ck' });
    b.appendChild(ckItem(r.st === 'i', 'Has not closed above its 20-day high yet'));
    b.appendChild(ckItem(r.gap >= 0 && r.gap <= 0.15, 'Within 15% below that high (' + pct(-r.gap, 1) + ' from it)'));
    b.appendChild(ckItem(r.pos != null && r.pos > 0 && r.pos <= 0.65, 'Lower part of its recent range' + (r.pos != null ? ' (' + Math.round(r.pos * 100) + '% of the way up)' : '')));
    b.appendChild(ckItem(r.rank <= 0.6, 'Price has been quiet (tighter than ' + Math.round((1 - r.rank) * 100) + '% of recent days)'));
    b.appendChild(ckItem((r.hi - r.lo) / r.lo <= 0.25, 'Recent range is 25% tall or less (' + Math.round((r.hi - r.lo) / r.lo * 100) + '%)'));
    b.appendChild(ckItem(yr == null || yr >= 0 || !!bul, 'Not far below its 200-day average', yr == null));
    b.appendChild(ckItem(r.rsi >= 35 && r.rsi <= 65, 'RSI between 35 and 65 (now ' + Math.round(r.rsi) + ')'));
    b.appendChild(ckItem(r.d20 <= 0.15, 'Has not already risen more than 15% in 20 days (' + pct(r.d20, 0) + ')'));
    var sl = h('ul', { class: 'ck' }), why = sellReasons(r);
    sl.appendChild(ckItem(r.r60 != null && r.r60 >= 0.15, 'Ran up 15% or more in 3 months' + (r.r60 != null ? ' (' + pct(r.r60, 0) + ')' : ''), r.r60 == null));
    sl.appendChild(ckItem(r.h52 >= -0.15, 'Within 15% of its 52-week high (' + pct(r.h52, 0) + ')'));
    sl.appendChild(ckItem(r.trend > 0, 'Still in an uptrend against its 50-day average'));
    sl.appendChild(ckItem(r.e20 >= 0.05 || r.rsi > 65, 'Stretched: ' + Math.round(r.e20 * 100) + '% above its 20-day average, RSI ' + Math.round(r.rsi)));
    sl.appendChild(ckItem((r.tr || []).length > 0, 'Signs of tiring: ' + ((r.tr || []).length ? (r.tr || []).map(function (k) { return TIRED[k]; }).join(', ') : 'none right now')));
    pn.appendChild(h('div', { class: 'grid2', style: 'margin-top:8px' },
      h('div', null, h('b', { text: 'Buy-low checks' }), h('p', { class: 'small', style: 'margin-top:2px', text: r.bs != null ? 'Qualifies. Score ' + Math.round(r.bs) + ' of 100' + (r.rr != null ? ', reward vs risk ' + r.rr.toFixed(1) + ' : 1.' : '.') : 'Does not qualify for the buy-low list today.' }), b),
      h('div', null, h('b', { text: 'Sell-high checks' }), h('p', { class: 'small', style: 'margin-top:2px', text: r.ss != null ? 'Qualifies. Score ' + Math.round(r.ss) + ' of 100.' : 'Does not qualify for the sell-high list today (it needs the first three to pass).' }), sl)));
    pn.appendChild(h('p', { class: 'small muted', style: 'margin-top:8px', text: 'A stock is on the buy-low list when all the buy-low checks pass (a bullish chart shape that is still forming can stand in for the range and 200-day checks). It is on the sell-high list when the first three sell-high checks pass and the score reaches 45. The Learn tab explains each check.' }));
    return pn;
  }
  function patPanel(r) {
    var p = patOf(r);
    if (!p) return h('p', { class: 'muted small', text: 'No chart pattern from the guide was found in the last 6 months of closing prices.' });
    var P = PAT[p.key], bias = p.bias === 'u' ? ['Bullish', 'up'] : p.bias === 'd' ? ['Bearish', 'down'] : ['Either way', 'mixed'];
    var pn = h('div', { class: 'panel' }, h('div', { class: 'head' }, h('h3', { text: 'Chart pattern: ' + p.name }), h('div', { class: 'chips' }, pillEl(bias[0], bias[1]), pillEl(p.state === 'c' ? 'just confirmed' : 'still forming', p.state === 'c' ? 'watch' : 'mixed'), pillEl(P.k, 'none'))));
    pn.appendChild(h('div', { style: 'display:flex;gap:12px;flex-wrap:wrap;align-items:flex-start;margin-top:8px' }, patSvg(p.key, 160, 80),
      h('div', { style: 'flex:1;min-width:220px' }, h('p', { class: 'small', text: P.what }), h('p', { class: 'small', style: 'margin-top:4px', text: P.read }), h('p', { class: 'small muted', style: 'margin-top:4px', text: 'Trigger: ' + P.trig }))));
    var lv = h('div', { class: 'levels' });
    function l(v, t, c) { lv.appendChild(h('div', { class: 'lv' }, h('b', { class: c || '', text: v }), h('span', { text: t }))); }
    if (p.trig != null) l(money(p.trig) + ' (' + pct(p.trig / r.price - 1, 0) + ')', p.state === 'c' ? 'Level it just crossed' : 'Level that would confirm it');
    l(money(p.tgt) + ' (' + pct(p.tgt / r.price - 1, 0) + ')', 'Pattern target: its height projected from the trigger', p.bias === 'd' ? 't-down' : 't-up');
    l(money(p.stop) + ' (' + pct(p.stop / r.price - 1, 0) + ')', 'Where the idea fails');
    pn.appendChild(lv);
    pn.appendChild(h('p', { class: 'small muted', style: 'margin-top:8px', text: 'The guide\'s general rules: wait one or two sessions after the break to confirm it, put the stop beyond the pattern\'s last high (bearish shapes) or last low (bullish shapes), and measure the target by projecting the pattern\'s height from the break. The site finds shapes in closing prices only, so lines are approximate. Shapes appear in random price moves too, so check the Track record tab to see how they did.' }));
    return pn;
  }

  function orderIdeas(r) {
    var p = r.price, bp_ = bullPat(r), trig = bp_ && bp_.trig != null ? bp_.trig : r.hi, fail = bp_ && bp_.stop != null && bp_.stop < p ? bp_.stop : r.lo, tg = bp_ && bp_.tgt != null ? bp_.tgt : r.tgt;
    var v = r.dy && r.dy[4] ? r.dy[4] : 0.02;
    var trail = Math.min(0.15, Math.max(0.03, v * 2.5));
    var above = r.st === 'a' || (trig != null && p > trig);
    var pull = Math.max(fail != null ? fail * 1.01 : 0, p * (1 - Math.max(0.02, v * 1.5)));
    var rows = [];
    function row(k, price, why) { rows.push([k, price, why]); }
    var tp = tg != null && tg > p ? tg : p * (1 + v * 5);
    row('Limit buy', money(pull), 'Waits for a dip. Fills at this price or lower. Set just above the recent low so a deeper fall is not chased.');
    if (trig != null && !above) {
      row('Stop order buy', 'stop ' + money(trig * 1.002), 'Becomes a market buy if price trades up to the breakout level. You buy strength.');
      row('Stop limit order buy', 'stop ' + money(trig * 1.002) + ', limit ' + money(trig * 1.012), 'Same trigger, but never pays more than the limit. It may not fill if price jumps past it.');
    } else {
      row('Stop order buy', 'not needed', 'It is already above its breakout level (' + (trig != null ? money(trig) : 'n/a') + '). Chasing here means a larger loss if it falls back.');
    }
    row('Trailing stop order buy', Math.round(trail * 100) + '%' + ' above its lowest price', 'For a stock still falling. The buy fires when price bounces ' + Math.round(trail * 100) + '%' + ' off its low, so you do not catch the bottom.');
    row('Limit sell (take profit)', money(tp), tg != null && tg > p ? 'The measured-move target. Fills at this price or higher.' : 'No target above the price, so this is about 5 typical daily moves up.');
    row('Stop order sell (stop loss)', 'stop ' + money(fail), 'Becomes a market sell if price falls to the failure level (' + pct(fail / p - 1, 0) + '). Can fill lower in a gap.');
    row('Stop limit order sell', 'stop ' + money(fail), 'Limit ' + money(fail * 0.99) + '. Sells no lower than the limit, but may not sell at all if price gaps through it.');
    row('Trailing stop order sell', Math.round(trail * 100) + '%' + ' below its highest price', 'The stop rises with the price and never falls. Wider for jumpier stocks (this one: about ' + (v * 100).toFixed(1) + '% a day).');
    var t = h('table', { class: 'tbl' }, h('thead', null, h('tr', null, h('th', { text: 'Order' }), h('th', { text: 'Idea' }), h('th', { text: 'What it does' }))), h('tbody'));
    rows.forEach(function (x) { t.lastChild.appendChild(h('tr', null, h('td', { text: x[0] }), h('td', { text: x[1] }), h('td', { class: 'small muted', text: x[2] }))); });
    return h('div', null, h('h3', { style: 'margin-top:10px', text: 'Order ideas' }), h('div', { style: 'overflow-x:auto' }, t), h('p', { class: 'small muted', text: 'Levels come from the chart (breakout level, recent low, target) and the stock\'s usual daily move. They are starting points for learning, not advice. Place orders at your own broker and check each fill rule there.' }));
  }
  function stockExtras(r, hd) {
    var pn = h('div', { class: 'panel' }, h('h3', { text: 'Trade and hold plan' }));
    var bp_ = patOf(r), bull = bp_ && bp_.bias === 'u', stop = bull && bp_.stop != null && bp_.stop < r.price ? bp_.stop : r.lo, avg = r.price / (1 + r.e20);
    var days = CAL && CAL.target_days ? CAL.target_days : 20;
    var u = h('ul', { class: 'plain' });
    function li(t) { u.appendChild(h('li', { class: 'small', text: t })); }
    li('Hold window from the chart: ' + hd.t + '.');
    li('Exit level: if you bought near today\'s price (' + money(r.price) + '), a close below ' + money(stop) + ' (' + pct(stop / r.price - 1, 0) + ') means the idea failed. This site cannot know what you paid, so every level is measured from today\'s price.');
    li('As price rises, raise your re-check level toward the 20-day average (about ' + money(avg) + '). A close under it is how most chart readers spot a rise that is tiring.');
    li('Time check: if it has not moved toward its target within about ' + days + ' trading days, re-check why you own it.');
    if (hd.c === 'up' && /year|months/.test(hd.t) && hzTotal(r, 2) != null) li('Windows of 6 months or more need a monthly review: re-check if its year signal turns from buy to neutral or sell.');
    pn.appendChild(u);
    pn.appendChild(orderIdeas(r));
    if (r.sw) pn.appendChild(h('p', { class: 'small', style: 'margin-top:6px' }, h('b', { text: 'Swing-trade reading: ' }), r.sw[4].map(function (w) { return w[1]; }).join('; ') + '. Stop ' + money(r.sw[1]) + ', target ' + money(r.sw[2]) + '.'));
    if (r.dy) pn.appendChild(h('p', { class: 'small', style: 'margin-top:6px' }, h('b', { text: 'Day-trade watch: ' }), r.dy[5].map(function (w) { return w[1]; }).join('; ') + '. Daily data only, so no entry timing.'));
    if (!r.sw && !r.dy) pn.appendChild(h('p', { class: 'small muted', style: 'margin-top:6px', text: 'It is not on the swing-trade or day-trade list today.' }));
    var tags = h('div', { class: 'chips', style: 'margin-top:8px' });
    (r.ix || []).forEach(function (k) { tags.appendChild(pillEl(IXN[k] || k, 'none', 'Member of this index')); });
    if (!(r.ix || []).length && r.ex !== 'Index') tags.appendChild(pillEl('Not in the S&P 500, Dow 30 or Nasdaq-100', 'none', 'Russell index membership is not tagged because no free list exists'));
    if (r.price < 5) tags.appendChild(pillEl('Penny stock: high risk', 'down', 'Priced under $5'));
    pn.appendChild(tags);
    pn.appendChild(h('p', { style: 'margin-top:8px' }, h('a', { href: 'https://www.tradingview.com/chart/?symbol=' + encodeURIComponent(r.ex === 'Index' ? ({ _SPX: 'SP:SPX', _DJI: 'DJ:DJI', _RUT: 'TVC:RUT', _IXIC: 'NASDAQ:IXIC', _NDX: 'NASDAQ:NDX' }[r.sym] || r.sym) : r.sym), target: '_blank', rel: 'noopener noreferrer', class: 'btn ghost', text: 'Open in TradingView (free)' })));
    if (r.ai) {
      var ai_ = r.ai, ap = function (x) { return x == null ? '-' : Math.round(x * 100) + '%'; };
      pn.appendChild(h('h3', { style: 'margin-top:10px', text: 'AI methods' }));
      pn.appendChild(h('div', { class: 'stack small' },
        h('div', null, h('b', { text: 'Estimated chance of closing above its 20-day high within 10 trading days: ' }), h('span', { text: r.st === 'a' ? 'already above it' : ap(ai_[0]) }), ai_[1] != null && r.st !== 'a' ? h('span', { class: 'muted', text: ' (better than ' + Math.round(ai_[1]) + '% of stocks)' }) : null, (ai_[10] || []).length && r.st !== 'a' ? h('div', { class: 'muted', text: 'Main reasons: ' + ai_[10].join(' and ') + '.' }) : null),
        h('div', null, h('b', { text: 'Swing-trade chance: ' }), h('span', { text: ap(ai_[2]) }), h('span', { class: 'muted', text: ' (rise 2.5 typical daily moves before falling 1.5, within 10 days)' }), (ai_[11] || []).length ? h('div', { class: 'muted', text: 'Main reasons: ' + ai_[11].join(' and ') + '.' }) : null),
        h('div', null, h('b', { text: 'Next-day chance of closing up at least one typical daily move: ' }), h('span', { text: ap(ai_[4]) })),
        h('div', null, h('b', { text: 'Estimated price in 10 trading days: ' }), h('span', { text: money(ai_[6]) + ' to ' + money(ai_[8]) + ' (middle ' + money(ai_[7]) + ')' }), h('span', { class: 'muted', text: ai_[9] === 'k' ? ' · from the most similar past days' : ' · from this stock\'s usual daily swings' })),
        h('p', { class: 'muted', text: 'These come from models the site trains on its own price history. They are estimates, not promises. The Track record tab compares them with the human methods.' })));
    }
    if ((r.mo || []).length) {
      var ow = h('div', { class: 'stack', style: 'margin-top:8px' });
      r.mo.forEach(function (k) { var d = OSC[k]; if (d) ow.appendChild(h('div', { class: 'small' }, h('b', { text: d[0] + ' ' }), pillEl(d[1] === 'u' ? 'Bullish lean' : 'Bearish lean', d[1] === 'u' ? 'up' : 'down'), h('div', { class: 'muted', text: d[3] }))); });
      pn.appendChild(h('h3', { style: 'margin-top:10px', text: 'Momentum oscillator signals today' })); pn.appendChild(ow);
      pn.appendChild(h('p', { class: 'small muted', text: 'Oscillators measure how fast price is moving. They are calculated from closing prices. Signals that agree are worth more than one alone, and none of them predicts the future.' }));
    }
    if ((r.cd || []).length) {
      var cw = h('div', { class: 'stack', style: 'margin-top:8px' });
      r.cd.forEach(function (k) { var d = CDL[k] || []; cw.appendChild(h('div', { style: 'display:flex;gap:10px;align-items:center' }, cdlSvg(k, 90, 56), h('div', { class: 'small' }, h('b', { text: cdlName(k) + ' ' }), pillEl(d[1] === 'u' ? 'Bullish' : d[1] === 'd' ? 'Bearish' : 'Either way', d[1] === 'u' ? 'up' : d[1] === 'd' ? 'down' : 'mixed'), h('div', { class: 'muted', text: (d[3] || '') + ' ' + (d[4] || '') })))); });
      pn.appendChild(h('h3', { style: 'margin-top:10px', text: 'Candlestick shape on the latest days' })); pn.appendChild(cw);
    }
    return pn;
  }
  function viewStock(sym) {
    var el = h('div', { class: 'stack' });
    el.appendChild(h('div', { class: 'panel soft' }, h('label', { class: 'small muted', for: 'symsearch', text: 'Find a stock' }), symSearch(goSym)));
    var r = BY[sym];
    if (!sym) { el.appendChild(h('p', { class: 'muted', text: 'Type a ticker above, or pick one from Today or the Screener.' })); return el; }
    if (!r) { el.appendChild(h('p', { class: 'notice', text: sym + ' is not one of the ' + R.length.toLocaleString('en-US') + ' stocks scanned today. The scan covers US exchange-listed common stocks that have enough price history.' })); return el; }
    var f = flagOf(r), o = outlookOf(r), b = bucketFor(r.score), an = (BW.analyst || {})[sym], l = lean(sym);
    var badges = h('div', { class: 'chips' }, r.stg && r.stg !== '-' ? pillEl(STG[r.stg][0], STG[r.stg][1], STG[r.stg][2]) : null, pillEl(o.t, o.c, 'Six-indicator outlook score ' + (r.out > 0 ? '+' : '') + r.out), f && pillEl(f.t, f.c, f.tip), pillEl(r.ex, 'none'), sizeOf(sym) ? pillEl(sizeOf(sym) + ' company', 'none', 'Market value ' + big$(CAPS[sym])) : null, r.sp ? pillEl('S&P 500', 'none') : null, !r.liq && pillEl('thinly traded', 'watch', 'Price under $5 or under $2M traded a day. Signals are less reliable.'));
    el.appendChild(h('div', { class: 'panel' }, h('div', { class: 'head' },
      h('div', null, h('span', { class: 'hsym', text: r.sym }), h('span', { class: 'muted', text: '  ' + r.name }), h('div', null, h('b', { class: 'n', style: 'font-size:1.3rem', text: money(r.price) }), ' ', h('span', { class: tone(r.d1), text: pct(r.d1) + ' today' }), h('span', { class: 'muted small', text: '  ·  ' + pct(r.d20) + ' over 20 days' + (r.sec ? '  ·  ' + r.sec : '') }))),
      badges)));
    // how high
    var hh = h('div', { class: 'panel' }, h('h3', { text: 'How high could it go?' }));
    var lv = h('div', { class: 'levels' });
    function lvl(k, v, s, cls) { lv.appendChild(h('div', { class: 'lv' }, h('b', { class: cls || '', text: v }), h('span', { text: s }))); }
    lvl(0, money(r.tgt) + ' (' + pct(r.tpct, 0) + ')', 'Chart target: the recent range added above its high', 't-up');
    if (r.swing != null) lvl(1, '±' + (r.swing * 100).toFixed(0) + '%', 'Typical 2-week swing for this stock');
    if (an && an.target && (an.target.mean || an.target.median)) { var wt = an.target.mean || an.target.median; lvl(2, money(wt) + ' (' + pct(wt / r.price - 1, 0) + ')', 'Wall Street average price target' + (an.target.low && an.target.high ? ' (range ' + money(an.target.low) + ' to ' + money(an.target.high) + ')' : '')); }
    lvl(3, money(r.lo) + ' (' + pct(r.lo / r.price - 1, 0) + ')', 'Where the breakout idea fails: the bottom of the recent range', 't-down');
    hh.appendChild(lv);
    var txt = r.price >= r.tgt ? 'Price is already past its measured-move level, so the chart gives no further target. Treat that as a stretched stock.' : 'The chart target is the "measured move": the height of the last 20 days\' range, added on top of its high. It is a rule of thumb used by chart readers, not a prediction.';
    hh.appendChild(h('p', { class: 'small muted', style: 'margin-top:8px', text: txt }));
    if (b && b.thit != null) hh.appendChild(h('p', { class: 'small', style: 'margin-top:6px', text: 'In past data, stocks with a score like this (' + b.name + ') reached their own chart target within ' + CAL.target_days + ' trading days ' + pc0(b.thit) + ' of the time. That means most did not.' }));
    else hh.appendChild(h('p', { class: 'small muted', style: 'margin-top:6px', text: 'There is not enough past data to say how often stocks with this score reach their target.' }));
    // score
    var sc = h('div', { class: 'panel' }, h('h3', { text: 'Breakout readiness' }),
      h('p', null, h('span', { class: 'big', text: String(Math.round(r.score)) }), h('span', { class: 'muted', text: ' out of 100' })));
    if (b) sc.appendChild(h('p', { class: 'small', style: 'margin-top:6px', text: 'In past data, stocks scoring ' + b.name + ' closed above their 20-day high within ' + CAL.horizon + ' trading days ' + pc0(b.event) + ' of the time (a typical stock: ' + pc0(CAL.base.event) + '). Their average ' + CAL.horizon + '-day move was ' + pct(b.mean) + ' (typical: ' + pct(CAL.base.mean) + '). Higher scores mean "closer to the line", which is not the same as "will rise".' }));
    else sc.appendChild(h('p', { class: 'small muted', text: 'Not enough past data to describe what usually follows this score.' }));
    if (l.n) sc.appendChild(h('p', { class: 'small', style: 'margin-top:6px', text: 'Named in ' + l.n + ' headline' + (l.n === 1 ? '' : 's') + ' by ' + l.sites + ' site' + (l.sites === 1 ? '' : 's') + ' (' + l.up + ' positive, ' + l.down + ' cautious). See Picks.' }));
    var hd = holdOf(r), cn = stanceCounts(sym), bankN = (M[sym] || []).filter(function (a) { return a.banks && a.banks.length; }).length;
    var hp = h('div', { class: 'panel' }, h('h3', { text: 'How long to hold, and what the articles say' }),
      h('p', { style: 'margin-top:6px' }, h('span', { class: 'small muted', text: 'Chart-based hold window: ' }), pillEl(hd.t, hd.c)),
      h('p', { class: 'small muted', style: 'margin-top:4px', text: hd.note }),
      h('div', { class: 'levels' },
        h('div', { class: 'lv' }, h('b', { class: 't-up', text: String(cn.buy) }), h('span', { text: 'articles say buy (overweight, outperform)' })),
        h('div', { class: 'lv' }, h('b', { text: String(cn.hold) }), h('span', { text: 'say hold (neutral, equal-weight)' })),
        h('div', { class: 'lv' }, h('b', { class: 't-down', text: String(cn.sell) }), h('span', { text: 'say sell (underweight, underperform)' }))),
      h('p', { class: 'small muted', style: 'margin-top:8px', text: cn.n ? cn.n + ' headline' + (cn.n === 1 ? '' : 's') + ' named it: ' + cn.up + ' upgrade' + (cn.up === 1 ? '' : 's') + ', ' + cn.down + ' downgrade' + (cn.down === 1 ? '' : 's') + (bankN ? ', ' + bankN + ' naming an investment bank' : '') + '. Headlines that give no rating are not counted as buy, hold or sell.' : 'No headline on the Picks tab named this stock.' }),
      h('p', { class: 'small muted', style: 'margin-top:6px', text: 'The hold window is the longest time span on which the chart looks ok to buy. It is a guideline for when to re-check, not advice.' }));
    el.appendChild(h('div', { class: 'cols' }, h('div', { class: 'stack' }, h('div', { class: 'panel' }, chartBlock(sym)), patPanel(r)), h('div', { class: 'stack' }, setupPanel(r), stockExtras(r, hd), hh, hp, sc)));
    // time horizons
    var hzc = h('div', { class: 'cards' });
    HZS.forEach(function (hd, i) {
      var t = hzTotal(r, i), v = hzVerdict(t), ul = h('ul', { class: 'explain', style: 'margin-top:6px' });
      (r.hz[i] || []).forEach(function (x, j) {
        var ck = hd.checks[j];
        ul.appendChild(h('li', null, h('b', { class: x > 0 ? 't-up' : x < 0 ? 't-down' : 'muted', style: 'flex:none;width:14px', text: x == null ? '?' : x > 0 ? '+' : x < 0 ? '-' : '0' }),
          h('span', { class: 'small', text: x == null ? ck[0] + ': not enough price history' : x > 0 ? ck[1] : x < 0 ? ck[2] : ck[0] + ': no clear signal' })));
      });
      hzc.appendChild(h('div', { class: 'card' }, h('div', { class: 'top2' }, h('b', { text: hd.label }), pillEl(v.t, v.c, t == null ? '' : 'Total ' + (t > 0 ? '+' : '') + t + ' of 5')), ul));
    });
    el.appendChild(fold('Buy and sell signals by time span', 'Five chart checks for each span. +1 good, 0 unclear, -1 bad. Three or more in one direction is a signal. Chart-only: nothing here knows about news or earnings.', hzc, true));
    // breakdown
    var tb = h('tbody');
    for (var k = 0; k < 6; k++) {
      var i = h('i'); i.style.width = (r.p[k] / PART_MAX[k] * 100) + '%';
      tb.appendChild(h('tr', null, h('td', null, h('b', { text: PART_NAMES[k] }), h('div', { class: 'muted small', text: BASE_EXPLAIN[k] })), h('td', { text: reading(r, k) }),
        h('td', null, h('span', { class: 'bar' }, i), h('span', { class: 'n', text: Math.round(r.p[k]) + ' of ' + PART_MAX[k] }))));
    }
    tb.appendChild(h('tr', null, h('td', null, h('b', { text: 'Total' })), h('td'), h('td', { class: 'n' }, h('b', { text: Math.round(r.score) + ' of 100' }))));
    el.appendChild(fold('Show how the 0 to 100 score is built', null, h('div', { class: 'tw' }, h('table', null, h('thead', null, h('tr', null, h('th', { text: 'Rule' }), h('th', { text: 'Reading' }), h('th', { text: 'Points' }))), tb))));
    // six indicators
    var names = ['Trend', 'Momentum: RSI', 'Momentum: MACD', 'Breakout', 'Volume'];
    var says = [
      ['Down: 20-day average and price are both below the 50-day line.', 'No clear trend: the averages and price disagree.', 'Up: 20-day above 50-day and price above both.'],
      ['Leans down: RSI 30 to 50.', 'Neutral: RSI above 70 (stretched) or below 30 (oversold).', 'Leans up: RSI 50 to 70.'],
      ['Leans down: MACD below its signal line.', 'Level.', 'Leans up: MACD above its signal line.'],
      ['Breakdown: closed below the 20-day low.', 'Inside the 20-day range.', 'Breakout: closed above the 20-day high.'],
      ['Heavy volume on a down move.', 'Volume is not unusual, so it neither confirms nor questions the move.', 'Heavy volume on an up move.']];
    var cards = h('div', { class: 'cards' });
    (r.o || []).forEach(function (v, i) {
      var cls = v > 0 ? 'up' : v < 0 ? 'down' : 'mixed';
      cards.appendChild(h('div', { class: 'card' }, h('div', { class: 'top2' }, h('b', { text: names[i] }), pillEl(v > 0 ? 'up +1' : v < 0 ? 'down -1' : 'neutral 0', cls)), h('p', { class: 'small muted', text: says[i][v + 1] })));
    });
    el.appendChild(fold('Show the up or down outlook: ' + o.t + ' (score ' + (r.out > 0 ? '+' : '') + r.out + ')', 'Five checks, each worth +1, 0 or -1. A total of +3 or more is "Leaning up", -3 or less is "Leaning down". It describes what price is doing now. It is not a prediction.', cards));
    // analysts
    if (an) {
      var ul = h('ul', { class: 'list' });
      (an.rows || []).forEach(function (a) {
        ul.appendChild(h('li', { style: 'cursor:default;flex-wrap:wrap' }, h('b', { text: a.firm }), a.bank ? pillEl('investment bank', 'mixed') : null, h('span', { class: 'muted small', text: a.date }), pillEl(a.action, a.action === 'Upgrade' ? 'up' : a.action === 'Downgrade' ? 'down' : 'none'), a.bucket ? pillEl(a.bucket, a.bucket === 'Buy' ? 'up' : a.bucket === 'Sell' ? 'down' : 'mixed', 'Their rating, in buy/hold/sell terms') : null,
          h('span', { class: 'small', text: a.frm && a.to ? a.frm + ' → ' + a.to : (a.to || a.frm) })));
      });
      el.appendChild(fold('Show what Wall Street analysts are saying', 'Source: Yahoo Finance, last 60 days. Overweight, outperform and buy count as Buy; neutral, equal-weight, market perform and hold count as Hold; underweight, underperform and sell count as Sell.', (an.rows || []).length ? ul : h('p', { class: 'muted small', text: an.note || 'No rating changes found.' })));
    }
    if (M[sym]) el.appendChild(h('div', { class: 'panel' }, h('h3', { text: 'In the news' }), h('div', { class: 'stack', style: 'margin-top:8px' }, M[sym].slice(0, 6).map(artCard))));
    el.appendChild(h('p', { class: 'muted small', text: 'For learning only. This is not financial advice, and every number above comes from real prices as of ' + (META.updated || 'the last update') + '.' }));
    return el;
  }

  // ------------------------------------------------------------ PICKS
  function artCard(a) {
    var cls = a.tone === 'up' ? 'up' : a.tone === 'down' ? 'down' : 'mixed';
    return h('div', { class: 'art' },
      h('div', { class: 'meta' }, h('b', { text: a.source }), h('span', { text: a.date }), a.via ? h('span', { text: 'via ' + a.via }) : null, pillEl(a.label, cls, 'How this site labeled the headline')),
      h('div', null, link(a.url, a.title)),
      a.summary && h('p', { class: 'small muted', text: a.summary }),
      h('div', { class: 'meta' }, a.matched && a.matched.length ? h('span', { text: 'Label based on the words: ' + a.matched.join(', ') }) : h('span', { text: 'No rating words found, so it is only a mention.' }),
        (a.tickers || []).map(function (t) { return BY[t] ? h('button', { class: 'chip', type: 'button', text: t + ' · ' + Math.round(BY[t].score), title: 'Open ' + t, onclick: function () { goSym(t); } }) : null; })));
  }
  var PK = { view: 'stock', label: '', source: '', banksOnly: false, mv: 'bank', mvAct: '' };
  function viewPicks() {
    var el = h('div', { class: 'stack' }), body = h('div');
    var seg = h('div', { class: 'chips' });
    function paint() {
      seg.textContent = ''; body.textContent = '';
      [['stock', 'By stock'], ['arts', 'Headlines'], ['banks', 'Bank moves'], ['status', 'Sources']].forEach(function (x) { seg.appendChild(h('button', { class: 'chip' + (PK.view === x[0] ? ' on' : ''), type: 'button', text: x[1], onclick: function () { PK.view = x[0]; paint(); } })); });
      var arts = (BW.arts || []);
      if (PK.view === 'stock') {
        var syms = Object.keys(M).filter(function (s) { return BY[s]; }).sort(function (a, b) { return M[b].length - M[a].length || BY[b].score - BY[a].score; });
        var tb = h('tbody');
        syms.slice(0, 40).forEach(function (s) {
          var r = BY[s], l = lean(s), c = stanceCounts(s), hd = holdOf(r);
          tb.appendChild(h('tr', { class: 'go', tabindex: 0, onclick: function () { goSym(s); }, onkeydown: function (e) { if (e.key === 'Enter') goSym(s); } },
            h('td', null, h('span', { class: 'sym', text: s }), h('div', { class: 'muted small nm', text: r.name })),
            h('td', null, h('b', { class: 'n', text: String(l.n) }), h('div', { class: 'muted small nm', text: l.names.join(', ') })),
            h('td', { class: 'n t-up', text: String(c.buy) }), h('td', { class: 'n', text: String(c.hold) }), h('td', { class: 'n t-down', text: String(c.sell) }),
            h('td', { class: 'n small', text: c.up + ' / ' + c.down }),
            h('td', null, scoreCell(r.score)), h('td', null, pillEl(hd.t, hd.c))));
        });
        body.appendChild(h('div', { class: 'panel' }, h('p', { class: 'muted small', text: 'Stocks named in the latest headlines, most-mentioned first. Buy, hold and sell count the headlines that give a rating: overweight, outperform and buy count as buy; neutral, equal-weight, market perform and hold count as hold; underweight, underperform and sell count as sell. Headlines with no rating are only mentions. The sites\' opinion and this site\'s chart score are separate signals. When they agree it is worth a closer look.' }),
          syms.length ? h('div', { class: 'tw' }, h('table', null, h('thead', null, h('tr', null, [['Stock'], ['Headlines'], ['Buy', 1], ['Hold', 1], ['Sell', 1], ['Up / down', 1], ['Our score'], ['Chart hold window']].map(function (t) { return h('th', { class: t[1] ? 'r' : '', text: t[0] }); }))), tb)) : h('p', { class: 'notice', text: 'No headline named a scanned stock this time. Check the Sources view to see whether the sites loaded.' })));
      } else if (PK.view === 'arts') {
        var labels = ['', 'Upgrade', 'Downgrade', 'Buy-leaning', 'Hold-leaning', 'Caution-leaning', 'Mentioned', 'Coverage'], sources = [''].concat(Array.from(new Set(arts.map(function (a) { return a.source; }))));
        var ls = h('select', { 'aria-label': 'Label' }), ss = h('select', { 'aria-label': 'Site' }), list = h('div', { class: 'grid2', style: 'margin-top:10px' });
        labels.forEach(function (x) { var op = h('option', { value: x, text: x || 'All labels' }); if (PK.label === x) op.selected = true; ls.appendChild(op); });
        sources.forEach(function (x) { var op = h('option', { value: x, text: x || 'All sites' }); if (PK.source === x) op.selected = true; ss.appendChild(op); });
        var bkc = h('input', { type: 'checkbox' }); bkc.checked = PK.banksOnly;
        var bk = h('label', null, bkc, 'Only headlines that name an investment bank');
        bkc.addEventListener('change', function () { PK.banksOnly = bkc.checked; lp(); });
        function lp() {
          list.textContent = '';
          var rows = arts.filter(function (a) { return (!PK.label || a.label === PK.label) && (!PK.source || a.source === PK.source) && (!PK.banksOnly || (a.banks && a.banks.length)); });
          rows.slice(0, 60).forEach(function (a) { list.appendChild(artCard(a)); });
          if (!rows.length) list.appendChild(h('p', { class: 'muted', text: 'No headlines match.' }));
        }
        ls.addEventListener('change', function () { PK.label = ls.value; lp(); }); ss.addEventListener('change', function () { PK.source = ss.value; lp(); });
        body.appendChild(h('div', { class: 'panel' }, h('div', { class: 'filters', style: 'margin:0' }, h('label', null, 'Label', ls), h('label', null, 'Site', ss)), h('div', { class: 'checks' }, bk),
          h('p', { class: 'muted small', style: 'margin-top:8px', text: 'Only headlines that name a listed stock are shown. Labels come from the words in the headline and summary (for example "upgrade", "downgrade", "buy", "overvalued"), and the matched words are shown on every card so you can check the label yourself. Click a headline to read the original on its own site.' }), list));
        lp();
      } else if (PK.view === 'banks') {
        var bsel = h('select', { 'aria-label': 'Who' }), asel = h('select', { 'aria-label': 'Action' }), tbm = h('tbody'), cnt = h('p', { class: 'small', style: 'margin-top:8px' });
        [['bank', 'Investment banks and big brokers'], ['all', 'All analyst firms']].forEach(function (o) { var op = h('option', { value: o[0], text: o[1] }); if (PK.mv === o[0]) op.selected = true; bsel.appendChild(op); });
        [['', 'Upgrades, downgrades and new coverage'], ['Upgrade', 'Upgrades'], ['Downgrade', 'Downgrades'], ['Initiated', 'New coverage']].forEach(function (o) { var op = h('option', { value: o[0], text: o[1] }); if (PK.mvAct === o[0]) op.selected = true; asel.appendChild(op); });
        function mp() {
          tbm.textContent = '';
          var rows = MOVES.filter(function (m) { return BY[m.sym] && (PK.mv === 'all' || m.bank) && (!PK.mvAct || m.action === PK.mvAct); });
          cnt.textContent = rows.length + ' rating change' + (rows.length === 1 ? '' : 's') + ' in the last 30 days' + (rows.length > 60 ? ' (showing the newest 60)' : '') + '.';
          rows.slice(0, 60).forEach(function (m) {
            var r = BY[m.sym], hd = holdOf(r);
            tbm.appendChild(h('tr', { class: 'go', tabindex: 0, onclick: function () { goSym(m.sym); }, onkeydown: function (e) { if (e.key === 'Enter') goSym(m.sym); } },
              h('td', { text: m.date }), h('td', null, h('span', { class: 'sym', text: m.sym }), h('div', { class: 'muted small nm', text: r.name })),
              h('td', null, h('b', { text: m.bank || m.firm }), m.bank && m.firm !== m.bank ? h('div', { class: 'muted small', text: m.firm }) : null),
              h('td', null, pillEl(m.action, m.action === 'Upgrade' ? 'up' : m.action === 'Downgrade' ? 'down' : 'mixed')),
              h('td', { class: 'small', text: (m.frm ? m.frm + ' → ' : '') + m.to }), h('td', null, m.bucket ? pillEl(m.bucket, m.bucket === 'Buy' ? 'up' : m.bucket === 'Sell' ? 'down' : 'mixed') : '-'),
              h('td', null, pillEl(hd.t, hd.c))));
          });
          if (!rows.length) tbm.appendChild(h('tr', null, h('td', { colspan: 7, class: 'muted', text: MOVES.length ? 'No rating changes match.' : 'No rating changes were loaded this time (Yahoo may have been busy). The next update will try again.' })));
        }
        bsel.addEventListener('change', function () { PK.mv = bsel.value; mp(); }); asel.addEventListener('change', function () { PK.mvAct = asel.value; mp(); });
        body.appendChild(h('div', { class: 'panel' }, h('h3', { text: 'Which stocks did Wall Street firms just change their view on?' }),
          h('p', { class: 'small muted', style: 'margin:4px 0 8px', text: 'Rating changes reported to Yahoo Finance by analyst firms, newest first. Ratings are shown in buy, hold and sell terms: overweight, outperform and buy count as Buy; neutral, equal-weight and market perform count as Hold; underweight and underperform count as Sell. Banks are matched by firm name (Goldman Sachs, Morgan Stanley, JPMorgan, Bank of America, Citi, Wells Fargo, Barclays, UBS, Jefferies, and others).' }),
          h('div', { class: 'filters', style: 'margin:0' }, h('label', null, 'Firms', bsel), h('label', null, 'Type of change', asel)), cnt,
          h('div', { class: 'tw' }, h('table', null, h('thead', null, h('tr', null, ['Date', 'Stock', 'Firm', 'Change', 'Rating', 'In our terms', 'Chart hold window'].map(function (t) { return h('th', { text: t }); }))), tbm)),
          h('p', { class: 'notice', style: 'margin-top:10px', text: 'Coverage: Yahoo has no single list of all rating changes, so the site looks up the stocks with the strongest chart signals and the most headlines (about 380 each update), not every US stock. A stock missing here may still have had a change. Yahoo\'s feed also can lag or miss a firm.' })));
        mp();
      } else {
        var t2 = h('tbody');
        (BW.feeds || []).forEach(function (s) { t2.appendChild(h('tr', null, h('td', null, s.url ? link(s.url, s.name) : h('span', { text: s.name })), h('td', null, pillEl(s.ok ? 'loaded' : 'failed', s.ok ? 'up' : 'down')), h('td', { class: 'n', text: s.ok ? s.read + ' read, ' + s.used + ' new' : '' }), h('td', { class: 'small muted', text: s.error || (s.kind === 'search' ? 'news search: each story names its own publisher' : '') }))); });
        var pubs = {};
        (BW.arts || []).forEach(function (a) { var o = pubs[a.source] = pubs[a.source] || { n: 0, buy: 0, hold: 0, sell: 0 }; o.n++; if (a.stance) o[a.stance]++; });
        var pk = Object.keys(pubs).sort(function (a, b) { return pubs[b].n - pubs[a].n; }), t3 = h('tbody');
        pk.slice(0, 60).forEach(function (k) { t3.appendChild(h('tr', null, h('td', { text: k }), h('td', { class: 'n', text: String(pubs[k].n) }), h('td', { class: 'n t-up', text: String(pubs[k].buy) }), h('td', { class: 'n', text: String(pubs[k].hold) }), h('td', { class: 'n t-down', text: String(pubs[k].sell) }))); });
        body.appendChild(h('div', { class: 'panel' }, h('p', { class: 'muted small', text: 'Each site\'s own public headline feed, read at the last update. Only headline, a short summary, a link and the date are used. If a site is marked failed, it was down or blocked the request, and nothing was made up in its place. Paid or members-only picks (such as Motley Fool Stock Advisor) are not in any public feed, so they cannot appear here.' }),
          h('div', { class: 'tw' }, h('table', null, h('thead', null, h('tr', null, ['Where it was read', 'Status', 'Headlines', 'Note'].map(function (t) { return h('th', { text: t }); }))), t2))));
        body.appendChild(h('div', { class: 'panel', style: 'margin-top:14px' }, h('h3', { text: pk.length + ' publishers appear in today\'s headlines' }),
          h('p', { class: 'muted small', style: 'margin:4px 0 8px', text: 'The publisher named on each headline, counted across every source above. Headlines that give a rating are counted as buy, hold or sell.' }),
          h('div', { class: 'tw' }, h('table', null, h('thead', null, h('tr', null, [['Publisher'], ['Headlines', 1], ['Buy', 1], ['Hold', 1], ['Sell', 1]].map(function (t) { return h('th', { class: t[1] ? 'r' : '', text: t[0] }); }))), t3))));
      }
    }
    el.appendChild(h('div', { class: 'panel soft' }, h('h3', { text: 'What other sites are saying' }), seg));
    el.appendChild(body); paint();
    return el;
  }

  // ------------------------------------------------------------ LEARN
  var KEY = [
    ['20-day high and low (breakout)', 'The highest and lowest close of the previous 20 trading days.', 'A close above the high is a breakout; below the low is a breakdown. Closeness to the high is worth up to 30 of the 100 points.', 'Price'],
    ['Bollinger band width (squeeze)', 'How wide the bands around the 20-day average are, compared with the last 100 days.', 'Narrower than usual earns up to 20 points. Quiet price tends to be followed by bigger moves, direction unknown.', 'Volatility'],
    ['20-day and 50-day moving averages', 'The average close over the last 20 and 50 days.', 'Short above long, and price above both, earns 20 points (10 if only one test passes).', 'Trend'],
    ['Volume', 'Shares traded in the last 5 days compared with the 20 days before.', '0.9x or less earns 0; 1.4x or more earns the full 10 points.', 'Confirmation'],
    ['RSI (14 days)', 'A 0 to 100 score of how strong recent up days were against down days.', '50 to 70 earns 10 points; 40 to 50 or 70 to 80 earns 5.', 'Momentum'],
    ['MACD (12, 26, 9)', 'The gap between a fast and a slow average of price, compared with its own 9-day average.', 'Histogram above zero earns 10 points.', 'Momentum'],
    ['Measured move target', 'The height of the 20-day range, added on top of its high.', 'Gives the chart target shown as "how high". A rule of thumb used by chart readers.', 'How high'],
    ['Typical 2-week swing', 'The size of this stock\'s usual daily moves over 60 days, scaled to 10 trading days.', 'Shows how much it normally wiggles, so a target can be judged in context.', 'How high'],
    ['Wall Street price target', 'The average price target published by analysts, from Yahoo Finance.', 'Shown only for stocks featured today. It is the analysts\' opinion, not this site\'s calculation.', 'How high']
  ];
  var GLOSS = [
    ['Breakout', 'Price closing above a level it had not been able to get past (such as its 20-day high). Traders watch it because it can mean buyers have taken control.'],
    ['Resistance and support', 'Resistance is a price area where sellers keep stopping a rise (a ceiling). Support is where buyers keep stopping a fall (a floor).'],
    ['Base', 'A stretch where price moves sideways inside a range. Breakouts often start from a base.'],
    ['Moving average', 'The average closing price over the last N days, recalculated each day. It smooths noise so the trend is visible.'],
    ['Volume', 'How many shares traded. A move on heavy volume has more traders behind it.'],
    ['RSI', 'Relative Strength Index. Scores recent moves from 0 to 100. Above 70 is often called overbought, below 30 oversold.'],
    ['MACD', 'Moving Average Convergence Divergence. Fast average minus slow average of price. When it rises above its own average, momentum is turning up.'],
    ['Bollinger squeeze', 'Bands two standard deviations either side of the 20-day average. When they narrow, price has been calm, and calm often ends with a bigger move.'],
    ['Measured move', 'A chart rule: after a stock leaves a range, it may travel about as far as the range was tall.'],
    ['Liquid', 'Easy to buy and sell without moving the price. This site calls a stock liquid if it costs $5 or more and trades at least $2 million a day.'],
    ['Where the idea fails', 'The price at which the breakout story is broken (here, the bottom of the recent range). Many traders decide it before buying.']
  ];
  var LN = { sec: 'chart' };
  function viewLearn() {
    var el = h('div', { class: 'stack' }), body = h('div');
    var seg = h('div', { class: 'chips' });
    function paint() {
      seg.textContent = ''; body.textContent = '';
      [['chart', 'Read a chart'], ['key', 'Key indicators'], ['score', 'How the score works'], ['bsl', 'Buy low, sell high'], ['pats', 'Chart patterns'], ['cdl', 'Candlesticks'], ['osc', 'Oscillators'], ['trd', 'Swing and day trades'], ['spr', 'Spreading money'], ['hz', 'Buy and sell signals'], ['words', 'Rating words'], ['high', 'How high?'], ['gloss', 'Glossary']].forEach(function (x) { seg.appendChild(h('button', { class: 'chip' + (LN.sec === x[0] ? ' on' : ''), type: 'button', text: x[1], onclick: function () { LN.sec = x[0]; paint(); } })); });
      if (LN.sec === 'chart') {
        var ex = R.filter(function (r) { return CH[r.sym] && r.liq && r.st === 'i'; }).sort(function (a, b) { return b.score - a.score; })[0] || R.filter(function (r) { return CH[r.sym]; })[0];
        body.appendChild(h('div', { class: 'panel' }, h('h3', { text: 'A real chart, step by step' }),
          h('p', { class: 'small muted', text: 'Start with the thick dark line: price. Then look for the dashed grey line (the ceiling) and the shaded box (the recent range). A stock about to break out usually sits just under the ceiling, having moved sideways and quietly. The orange and green lines tell you the trend, and the bars at the bottom tell you whether many traders are taking part.' }),
          ex ? h('div', { style: 'margin-top:8px' }, h('p', { class: 'small' }, 'Example: ', h('b', { text: ex.sym + ' (' + ex.name + ')' }), ', today\'s highest-scoring liquid stock that has not broken out yet. '), chartBlock(ex.sym)) : h('p', { class: 'notice', text: 'No chart is stored yet. Charts appear after the next update.' })));
      } else if (LN.sec === 'key') {
        var tb = h('tbody');
        KEY.forEach(function (k) { tb.appendChild(h('tr', null, h('td', null, h('b', { text: k[0] })), h('td', { text: k[1] }), h('td', { text: k[2] }), h('td', null, pillEl(k[3], 'mixed')))); });
        body.appendChild(h('div', { class: 'panel' }, h('h3', { text: 'The indicators this site bases everything on' }), h('p', { class: 'small muted', style: 'margin:4px 0 8px', text: 'Nothing else goes into a score. No news, no opinions, no hidden inputs. Prices and volume come from Yahoo Finance via the free yfinance tool; the list of stocks comes from Nasdaq Trader.' }),
          h('div', { class: 'tw' }, h('table', null, h('thead', null, h('tr', null, ['Indicator', 'What it measures', 'How it is used here', 'Type'].map(function (t) { return h('th', { text: t }); }))), tb))));
      } else if (LN.sec === 'score') {
        body.appendChild(h('div', { class: 'panel' }, h('h3', { text: 'The breakout readiness score (0 to 100)' }),
          h('p', { class: 'small', style: 'margin:6px 0', text: 'Six rules, each worth a fixed number of points. Add them up and you get the score. The score measures how closely a stock matches the setup chart readers look for before a breakout: sitting just under its high, quiet, in an uptrend, with volume and momentum building.' }),
          h('div', { class: 'tw' }, h('table', null, h('thead', null, h('tr', null, [h('th', { text: 'Rule' }), h('th', { text: 'Max' }), h('th', { text: 'How points are earned' })])),
            h('tbody', null, PART_NAMES.map(function (nm, i) { return h('tr', null, h('td', { text: nm }), h('td', { class: 'n', text: String(PART_MAX[i]) }), h('td', { class: 'small', text: BASE_EXPLAIN[i] })); })))),
          h('p', { class: 'small', style: 'margin-top:10px', text: 'The separate "up or down outlook" adds five checks (trend, RSI, MACD, breakout, volume) worth +1, 0 or -1 each. +3 or more is Leaning up and -3 or less is Leaning down.' }),
          h('p', { class: 'notice', style: 'margin-top:10px', text: 'A high score does not mean a stock will rise. It means the chart looks like the pattern. The Track record tab shows what actually happened after each score in past data, so you can judge how much weight to give it.' })));
      } else if (LN.sec === 'bsl') {
        function lst(a) { var u = h('ul', { class: 'plain' }); a.forEach(function (t) { u.appendChild(h('li', { text: t })); }); return u; }
        body.appendChild(h('div', { class: 'panel stack' }, h('h3', { text: 'Buy low before the breakout, sell high after it' }),
          h('p', { class: 'small', text: 'The idea: the best time to buy is while a stock is quiet and cheap for its recent range, before it pushes through its high. The best time to sell is after it has run, while it is still near its top but starting to tire. The Today tab lists stocks that look like each moment. The Setup label on every stock shows where it is in that cycle.' }),
          h('div', { class: 'tw' }, h('table', null, h('tbody', null, Object.keys(STG).map(function (k) { return h('tr', null, h('td', null, pillEl(STG[k][0], STG[k][1])), h('td', { class: 'small', text: STG[k][2] })); })))),
          h('h3', { text: 'Buy-low list: all of these must be true' }),
          lst(['Has not closed above its 20-day high', 'No more than 15% below that high', 'Recent range 25% tall or less, and price in the lower 65% of it', 'Quieter than usual (price swings in the calmer 60% of recent days)', 'RSI between 35 and 65, so not already stretched or collapsing', 'Up no more than 15% in 20 days', 'Not more than 3% under its 200-day average (a long-term downtrend is skipped)']),
          h('p', { class: 'small', text: 'Points (out of 100): tight range 25, reward compared with risk 25 (target distance divided by distance to the bottom of the range), trend 20, quiet volume 10, RSI 10, plus up to 10 when a bullish chart shape is forming. A forming bullish shape can also qualify a stock whose range is looser.' }),
          h('h3', { text: 'Sell-high list' }),
          lst(['Rose 15% or more in 3 months (or sits within 8% of its 52-week high after a strong month)', 'Within 15% of its 52-week high', 'Still above its 50-day average']),
          h('p', { class: 'small', text: 'Points: stretched above its averages 30, size of the run 15, signs of tiring 35 (momentum fading, RSI lower than at the last high, heavy selling, just closed under the 20-day average), distance above the 50-day average 10, plus up to 10 for a bearish top shape such as a double top or head and shoulders. It needs 45 to be listed.' }),
          h('p', { class: 'notice', text: 'A stock can look low and keep falling, or look high and keep rising. These lists describe chart conditions. The Track record tab replays them on past data so you can see whether they helped. Reward vs risk uses the chart target and the bottom of the range, so it is only as good as those lines.' })));
      } else if (LN.sec === 'pats') {
        var gd = h('div', { class: 'patgrid' });
        PAT_ORDER.forEach(function (k) {
          var P = PAT[k];
          gd.appendChild(h('div', { class: 'patcard' }, patSvg(k, 150, 70), h('div', { class: 'head' }, h('b', { text: P.n }), pillEl(P.b === 'u' ? 'Bullish' : P.b === 'd' ? 'Bearish' : 'Either way', P.b === 'u' ? 'up' : P.b === 'd' ? 'down' : 'mixed')),
            h('p', { class: 'small', text: P.what }), h('p', { class: 'small', text: P.read }), h('p', { class: 'small muted', text: 'Trigger: ' + P.trig })));
        });
        body.appendChild(h('div', { class: 'panel stack' }, h('h3', { text: 'Chart patterns this site looks for' }),
          h('p', { class: 'small', text: 'The site looks for ' + PAT_ORDER.length + ' chart shapes. The first set follows the guide "11 chart patterns you should know" on forex.com: staircase, ascending, descending and symmetrical triangles, flag, wedge, double top, double bottom, head and shoulders, rounded top and bottom, and cup and handle. Added later: triple top and bottom, rectangle, and bull and bear pennants. The site checks each stock\'s last 6 months of closing prices and shows the best match. Purple dashed line = the trigger level.' }), gd,
          h('p', { class: 'small', text: 'General rules from the guide: wait one or two sessions after a break to see that it holds; for bullish shapes put the stop under the previous significant low, for bearish ones above the previous high; the usual target is the height of the pattern measured from the break.' }),
          h('p', { class: 'notice', text: 'Finding patterns by computer is rough. It uses closing prices only, so the shapes are approximate, and similar shapes also appear in random price moves. The Track record tab shows what followed each kind of pattern in past data. Analysts catalog roughly 75 classical patterns, but many are near-duplicates, and a few (such as flags with unusual angles, Elliott waves and trendline-only setups) are not detected here. With the candlestick formations the site uses ' + (PAT_ORDER.length + Object.keys(CNS).length) + ' shapes.' })));
      } else if (LN.sec === 'cdl') {
        var cg = h('div', { class: 'patgrid' });
        Object.keys(CNS).forEach(function (k) {
          var d = CDL[k] || [k, 'e', 1, '', ''];
          cg.appendChild(h('div', { class: 'patcard' }, cdlSvg(k, 130, 70), h('div', { class: 'head' }, h('b', { text: d[0] }), pillEl(d[1] === 'u' ? 'Bullish' : d[1] === 'd' ? 'Bearish' : 'Either way', d[1] === 'u' ? 'up' : d[1] === 'd' ? 'down' : 'mixed')), h('p', { class: 'small', text: d[3] }), h('p', { class: 'small muted', text: d[4] })));
        });
        body.appendChild(h('div', { class: 'panel stack' }, h('h3', { text: 'Candlestick formations this site looks for' }),
          h('p', { class: 'small', text: 'Each candle shows one day: the thick body runs from the open to the close (green = closed higher, red = closed lower) and the thin lines show the day\'s high and low. A formation is a short pattern of one to five candles that ends on the latest day. The site checks all ' + Object.keys(CNS).length + ' of these on every stock.' }), cg,
          h('p', { class: 'notice', text: 'Analysts catalog 40 or more candlestick formations. These are the common ones, defined by rules on open, high, low and close and on the five days before. A single candle is a weak signal on its own. It counts for more at a level the chart already shows (a breakout line, a pullback to a moving average).' })));
      } else if (LN.sec === 'osc') {
        var og = h('div', { class: 'stack' });
        [['turn', 'Turning up: momentum is changing direction'], ['zone', 'Zones: price is stretched far down or far up'], ['cool', 'Cooling: momentum is fading']].forEach(function (g) {
          og.appendChild(h('h3', { style: 'margin-top:8px', text: g[1] }));
          Object.keys(OSC).filter(function (k) { return OSC[k][2] === g[0]; }).forEach(function (k) {
            og.appendChild(h('div', { class: 'small' }, h('b', { text: OSC[k][0] + ' ' }), pillEl(OSC[k][1] === 'u' ? 'Bullish lean' : 'Bearish lean', OSC[k][1] === 'u' ? 'up' : 'down'), h('div', { class: 'muted', text: OSC[k][3] })));
          });
        });
        body.appendChild(h('div', { class: 'panel stack' }, h('h3', { text: 'Momentum oscillators this site checks' }),
          h('p', { class: 'small', text: 'An oscillator turns price movement into a number that swings up and down, so you can see when a move is speeding up, slowing down or stretched. The site checks ' + Object.keys(OSC).length + ' signals built from 28 oscillators: RSI (with divergence), MACD, Stochastic, CCI, rate of change, StochRSI, TRIX, True Strength Index, Know Sure Thing, Awesome Oscillator, Coppock Curve, Aroon, Connors RSI, Money Flow Index, On-Balance Volume, Chaikin Money Flow, ADX/DMI, Ultimate Oscillator, Williams %R, Stochastic Momentum Index, Intraday Momentum Index, Detrended Price Oscillator, Elder-Ray, Elder Force Index, Ease of Movement, Fisher Transform, Disparity Index and the Vortex Indicator. Left out on purpose: PPO, Momentum and the Chande Momentum Oscillator, because they are the same signal as MACD, rate of change and RSI on a different scale, and would be counted twice. You can filter the Screener by any of them.' }), og,
          h('p', { class: 'notice', text: 'Oscillators are calculated from daily prices (and volume where noted). Several of them agree with each other most of the time, so two signals from the same family count as one opinion. The Track record tab shows which signals reached a target in past data.' })));
      } else if (LN.sec === 'trd') {
        body.appendChild(h('div', { class: 'panel stack' }, h('h3', { text: 'How the swing and day-trade lists are chosen' }),
          h('p', { text: 'Swing trades last a few days to a few weeks. A stock needs an uptrend (20-day average above the 50-day, price above both, not overbought) and at least one trigger: a bullish chart pattern within 4% of its breakout level, a pullback to the rising 20-day average with RSI between 40 and 62, a close above the 20-day high on 1.5 times normal volume, a MACD turn up, or a bullish candlestick. Points: pattern up to 30, uptrend 15, pullback 20, volume breakout 25, MACD 10, candlestick 10, RSI 5. It needs 45 and a trigger. The stop is about 2.5 average daily moves below the price (3% to 12%), or the pattern\'s own fail level. The target is the pattern target, or twice the risk.' }),
          h('p', { text: 'Day-trade watch means busy stocks: at least $10M traded a day, an average daily move of 2.5% or more, and volume at least 1.2 times normal. Points: volume surge 30, big move today 20, room to trade 20, at a decision level 15, candlestick 10, very liquid 5. This site only has end-of-day prices, so it cannot see what happens inside the day or say when to enter.' }),
          h('p', { class: 'notice', text: 'Day trading is hard. Studies of retail day traders have found that most lose money after costs. Treat the day list as a list of stocks to watch with a live chart open, not a list to buy.' })));
      } else if (LN.sec === 'spr') {
        body.appendChild(h('div', { class: 'panel stack' }, h('h3', { text: 'Why spread your money' }),
          h('p', { text: 'If all your money sits in one stock or one industry, one bad surprise can hurt a lot. Spreading it over several stocks in different sectors means no single failure sinks you. It does not remove risk, and when the whole market falls most stocks fall together.' }),
          h('p', { text: 'The Spread tab takes the buy-low list, picks the strongest ones while limiting how many come from one sector, and splits your amount into equal dollars. It rounds to whole shares and shows what you would lose in each position if the idea fails (price falling to the bottom of its range) and in total.' }),
          h('p', { text: 'Rules of thumb people use: many holders keep no more than 5% to 10% of their money in one stock, and avoid putting more than about a quarter in one sector. Small and micro companies swing more than large ones, so people often hold fewer dollars in them. Funds that hold hundreds of stocks (index funds) are another common way to spread out.' }),
          h('p', { class: 'notice', text: 'The Spread tab is a teaching tool and a calculator, not a recommendation of how to invest. It does not know your income, goals or taxes. For a large amount, consider talking to a licensed adviser.' })));
      } else if (LN.sec === 'hz') {
        var hb = h('div', { class: 'stack' });
        HZS.forEach(function (hd) {
          var tb4 = h('tbody');
          hd.checks.forEach(function (c) { tb4.appendChild(h('tr', null, h('td', { text: c[0] }), h('td', { class: 'small', text: '+1: ' + c[1] }), h('td', { class: 'small', text: '-1: ' + c[2] }))); });
          hb.appendChild(h('div', null, h('h3', { text: hd.label + ' (' + hd.span + ')' }), h('div', { class: 'tw' }, h('table', null, tb4))));
        });
        body.appendChild(h('div', { class: 'panel stack' }, h('h3', { text: 'How "ok to buy" and "ok to sell" are decided' }),
          h('p', { class: 'small', text: 'For each time span, five chart checks score +1, 0 or -1. Add them up. +3 or more shows as "Chart looks ok to buy". -3 or less shows as "Chart looks ok to sell". A check that needs more price history than a stock has is left out, and a span with fewer than four usable checks shows "Not enough history". Short spans use fast indicators. Long spans use slow averages and long-run moves.' }), hb,
          h('p', { class: 'notice', text: 'These describe what the chart is doing. They do not know about company news, earnings or your own goals, and they are not advice. If you own a stock, "ok to sell" means its chart looks weak, not that you must sell.' })));
      } else if (LN.sec === 'words') {
        var W = [['Buy', 'Buy, strong buy, outperform, market outperform, sector outperform, overweight, accumulate, top pick', 'up'],
          ['Hold', 'Hold, neutral, equal-weight, market perform, sector perform, peer perform, in-line', 'mixed'],
          ['Sell', 'Sell, strong sell, underperform, underweight, market underperform, sector underperform', 'down']];
        var tw = h('tbody');
        W.forEach(function (w) { tw.appendChild(h('tr', null, h('td', null, pillEl(w[0], w[2])), h('td', { text: w[1] }))); });
        body.appendChild(h('div', { class: 'panel stack' }, h('h3', { text: 'Different firms, different words' }),
          h('p', { class: 'small', text: 'Firms use their own terms for the same idea. Some say Buy / Hold / Sell. Others say Overweight / Equal-weight / Underweight (compared with a benchmark index), or Outperform / Market perform / Underperform (compared with similar stocks). The site translates all of them into Buy, Hold or Sell so you can count them.' }),
          h('div', { class: 'tw' }, h('table', null, tw)),
          h('p', { class: 'small', text: 'Upgrade means the firm moved to a better rating (for example Neutral to Overweight). Downgrade means a worse one. Initiated means the firm started covering the stock. For headlines, the rating a firm gives ("to Overweight", "rated Neutral") counts first. If there is none, the site counts rating words. If the words disagree, the headline is left as a mention rather than guessed.' }),
          h('p', { class: 'notice', text: 'A firm\'s rating is an opinion, often with its own interests. Many ratings are Buy, so a "Sell" is rarer and often more telling. Treat the counts as one input next to the charts.' })));
      } else if (LN.sec === 'high') {
        body.appendChild(h('div', { class: 'panel stack' }, h('h3', { text: 'How the site estimates "how high"' }),
          h('p', { text: '1. Chart target (measured move). Take the highest and lowest closes of the previous 20 days. Their difference is the height of the range. Add that height on top of the high. For example, a stock ranging between $90 and $100 gets a target of $110. This is how many chart readers size a breakout.' }),
          h('p', { text: '2. Typical 2-week swing. How much the stock usually moves, from its last 60 days of daily changes, scaled to 10 trading days. A target far outside this swing is a big ask.' }),
          h('p', { text: '3. Wall Street average target. What professional analysts publish, loaded from Yahoo Finance for featured stocks. It is their opinion, not this site\'s.' }),
          h('p', { text: '4. Where the idea fails. The bottom of the recent range. If price falls back below it, the breakout setup is broken.' }),
          h('p', { text: '5. History check. For every past day, the site checks whether the stock actually reached its own chart target within ' + (CAL ? CAL.target_days : 20) + ' trading days, grouped by score. That is the "reached target" rate on the Track record tab.' }),
          h('p', { class: 'notice', text: 'These are possible upside levels, not forecasts. Many stocks never reach them. Nobody can know how high a stock will go.' })));
      } else {
        var g = h('div', { class: 'stack' });
        GLOSS.forEach(function (x) { g.appendChild(h('details', { class: 'q' }, h('summary', { text: x[0] }), h('p', { text: x[1] }))); });
        body.appendChild(h('div', { class: 'panel' }, h('h3', { text: 'Words you will see' }), h('div', { style: 'margin-top:8px' }, g)));
      }
    }
    el.appendChild(h('div', { class: 'panel soft' }, h('h3', { text: 'Learn to read the charts' }), seg)); el.appendChild(body); paint();
    return el;
  }

  // ------------------------------------------------------------ TRACK
  var TK = { sec: 'log' };
  function viewTrack() {
    var el = h('div', { class: 'stack' }), body = h('div'), seg = h('div', { class: 'chips' });
    function paint() {
      seg.textContent = ''; body.textContent = '';
      [['log', 'Past top picks'], ['hist', 'History check'], ['bsh', 'Buy low / sell high check'], ['pth', 'Pattern check'], ['tgt', 'Target check'], ['aic', 'AI vs human']].forEach(function (x) { seg.appendChild(h('button', { class: 'chip' + (TK.sec === x[0] ? ' on' : ''), type: 'button', text: x[1], onclick: function () { TK.sec = x[0]; paint(); } })); });
      if (TK.sec === 'log') {
        var log = (BW.log || []);
        if (!log.length) { body.appendChild(h('p', { class: 'notice', text: 'The log starts today. Each daily update saves that day\'s top picks with their price. Later updates show how each one did, using real prices. Come back in a week or two.' })); return; }
        var tb = h('tbody'), wins = 0, done = 0, KL = { ready: ['Breakout-ready', 'watch'], buy: ['Buy-low', 'up'], sell: ['Sell-high', 'down'], swing: ['Swing', 'up'], day: ['Day watch', 'mixed'], aib: ['AI near-breakout', 'up'], ais: ['AI swing', 'up'], aid: ['AI day watch', 'mixed'] };
        log.forEach(function (e) {
          var kd = e.kind || 'ready', ret = e.now != null ? e.now / e.price - 1 : null;
          var good = ret == null || kd === 'day' ? null : kd === 'sell' ? ret < 0 : ret > 0;
          if (ret != null && e.days >= 5) { done++; if (good) wins++; }
          tb.appendChild(h('tr', { class: 'go', tabindex: 0, onclick: function () { goSym(e.sym); } }, h('td', { text: e.date }), h('td', null, pillEl(KL[kd][0], KL[kd][1])), h('td', null, h('span', { class: 'sym', text: e.sym })), h('td', { class: 'n', text: String(Math.round(e.score)) }), h('td', { class: 'n', text: money(e.price) }),
            h('td', { class: 'n', text: money(e.now) }), h('td', { class: 'n ' + (good == null ? '' : good ? 't-up' : 't-down'), text: pct(ret) }), h('td', { class: 'n', text: kd === 'sell' ? (e.low != null ? pct(e.low / e.price - 1) : '-') : (e.best != null ? pct(e.best / e.price - 1) : '-') }), h('td', { class: 'n', text: e.tgt ? money(e.tgt) : '-' }),
            h('td', null, kd === 'sell' ? (ret == null ? pillEl('not yet', 'none') : good ? pillEl('fell', 'up') : pillEl('kept rising', 'down')) : (e.best != null && e.tgt && e.best >= e.tgt ? pillEl('reached', 'up') : pillEl('not yet', 'none')))));
        });
        body.appendChild(h('div', { class: 'panel' }, h('h3', { text: 'How our past top picks did' }), h('p', { class: 'small muted', style: 'margin:4px 0 8px', text: 'Every day the site saves its highest-scoring liquid stocks and their price that day. This table follows them with real prices afterward. ' + (done ? 'Of ' + done + ' picks older than 5 trading days, ' + wins + ' went the way the list said (up for breakout-ready, buy-low and swing, down for sell-high; day-watch rows are not scored because the site cannot see the day). ' : '') + 'Small numbers here mean little; the History check has far more data.' }),
          h('div', { class: 'tw' }, h('table', null, h('thead', null, h('tr', null, ['Date', 'List', 'Stock', 'Score', 'Price then', 'Price now', 'Change', 'Best (sell: lowest) since', 'Target', 'Result'].map(function (t) { return h('th', { text: t }); }))), tb))));
      } else if (TK.sec === 'aic') {
        var AE = (BW.cal || {}).ai;
        if (!AE) {
          body.appendChild(h('div', { class: 'panel' }, h('h3', { text: 'AI methods against the human methods' }), h('p', { class: 'notice', text: 'There was not enough past data to test the AI methods this time.' })));
        } else {
          var M_ = AE.meta, pc1 = function (x) { return x == null ? '-' : (x * 100).toFixed(0) + '%'; };
          body.appendChild(h('div', { class: 'panel' }, h('h3', { text: 'AI methods against the human methods' }),
            h('p', { class: 'small', text: 'The AI methods are models this site trains on its own price history. To test them fairly, they learned only from older days and were then scored on the newest ' + M_.test_days + ' trading days they had never seen (' + M_.stocks.toLocaleString('en-US') + ' liquid stocks, ' + M_.n_train.toLocaleString('en-US') + ' practice days, ' + M_.n_test.toLocaleString('en-US') + ' test days). "Human methods" are the site\'s own rule-based scores. Each method picks its top 10% of test days, and we check what happened in the next ' + M_.horizon + ' trading days.' }),
            h('p', { class: 'small muted', text: 'Hit rate is the share of picks where the thing happened. "vs everyone" divides that by the hit rate of all test days, so 1.0x means no better than picking at random. "Weeks it beat everyone" is the share of test weeks where the picks beat all stocks that same week: a method that wins most weeks is more consistent than one that wins a few big ones.' })));
          (AE.tasks || []).forEach(function (tk) {
            var trs = [h('tr', { class: 'soft' }, h('td', { text: 'Everyone (all test days)' }), h('td', { class: 'n', text: tk.base.n.toLocaleString('en-US') }), h('td', { class: 'n', text: pc1(tk.base.hit) }), h('td', { class: 'n', text: '1.0x' }), h('td', { class: 'n', text: pct(tk.base.ret, 1) }), h('td', { class: 'n', text: '-' }))];
            tk.rows.forEach(function (rw) {
              trs.push(h('tr', null, h('td', { style: 'white-space:nowrap' }, rw.kind === 'ai' ? h('b', { text: rw.name }) : h('span', { text: rw.name }), rw.used ? h('span', { class: 'muted small', text: '  (used for today\'s lists)' }) : null), h('td', { class: 'n', text: rw.n.toLocaleString('en-US') }), h('td', { class: 'n', text: pc1(rw.hit) }),
                h('td', { class: 'n', text: rw.lift != null ? rw.lift.toFixed(2) + 'x' : '-' }), h('td', { class: 'n', text: pct(rw.ret, 1) }), h('td', { class: 'n', text: rw.weeks != null ? pc1(rw.weeks) : '-' })));
            });
            var hum = tk.rows.filter(function (x) { return x.kind === 'human'; }), aii = tk.rows.filter(function (x) { return x.kind === 'ai'; });
            var bh = hum.length ? hum.reduce(function (a, b) { return b.hit > a.hit ? b : a; }) : null, ba = aii.length ? aii.reduce(function (a, b) { return b.hit > a.hit ? b : a; }) : null;
            var verdict = bh && ba ? (ba.hit - bh.hit > 0.02 ? 'The best AI method beat the best human method by ' + ((ba.hit - bh.hit) * 100).toFixed(0) + ' points.' : bh.hit - ba.hit > 0.02 ? 'The best human method beat the best AI method by ' + ((bh.hit - ba.hit) * 100).toFixed(0) + ' points.' : 'The best AI method and the best human method finished within 2 points of each other, which is a tie.') : '';
            body.appendChild(h('div', { class: 'panel', style: 'margin-top:14px' }, h('h3', { text: tk.title }),
              h('div', { class: 'tw' }, h('table', null, h('thead', null, h('tr', null, h('th', { text: 'Method' }), h('th', { class: 'r', text: 'Picks' }), h('th', { class: 'r', text: 'Hit rate' }), h('th', { class: 'r', text: 'vs everyone' }), h('th', { class: 'r', text: 'Avg change in 10 days' }), h('th', { class: 'r', text: 'Weeks it beat everyone' }))), h('tbody', null, trs))),
              verdict ? h('p', { class: 'small', style: 'margin-top:8px', text: verdict }) : null));
          });
          var PE = AE.price;
          if (PE) {
            body.appendChild(h('div', { class: 'panel', style: 'margin-top:14px' }, h('h3', { text: 'Price estimates: how good were they?' }),
              h('p', { class: 'small muted', style: 'margin:4px 0 8px', text: 'The AI gives a likely range for the price 10 trading days ahead: the middle is the typical result of the 150 most similar past days, and the range is the 25th to 75th percentile of those days. A well-built range should hold the real price about half the time.' }),
              h('div', { class: 'tw' }, h('table', null, h('thead', null, h('tr', null, h('th', { text: 'Check' }), h('th', { class: 'r', text: 'Result' }))), h('tbody', null,
                h('tr', null, h('td', { text: 'Real price landed inside the AI range (ideal: about 50%)' }), h('td', { class: 'n', text: pc1(PE.coverage) })),
                h('tr', null, h('td', { text: 'Average miss of the AI middle estimate' }), h('td', { class: 'n', text: pct(PE.mae_ai, 2) })),
                h('tr', null, h('td', { text: 'Average miss if you simply assume the price stays the same' }), h('td', { class: 'n', text: pct(PE.mae_zero, 2) })),
                h('tr', null, h('td', { text: 'Average miss if you assume the usual drift' }), h('td', { class: 'n', text: pct(PE.mae_drift, 2) }))))),
              h('p', { class: 'small', style: 'margin-top:8px', text: PE.mae_ai < PE.mae_zero * 0.98 ? 'The AI middle estimate missed by less than "price stays the same", but the gap is small. Next-10-day prices are mostly unpredictable.' : 'The AI middle estimate did not clearly beat "price stays the same". That is common: short-term prices are mostly unpredictable, so treat the range as a guide to how far a stock might move, not where it will land.' })));
          }
          body.appendChild(h('p', { class: 'notice', style: 'margin-top:14px', text: 'Read this carefully. Average change is not adjusted for risk: a method that picks wilder stocks shows bigger moves in both directions. Breakout questions are partly easy: a stock closer to its high is more likely to cross it, and every method knows that. The swing and day questions are much harder, and gaps of a few points can be noise. This test uses about 2 years of data, which is one market mood. The Past top picks tab keeps a log of each day\'s AI and human picks and checks them as real days pass, which is the fairest test of all.' }));
        }
      } else if (TK.sec === 'tgt') {
        var CT = BW.cal || {}, nm = 20;
        function trow(name, n, reach, near, up, tg, tone_) {
          var both = reach != null && near != null ? reach + near : null;
          return h('tr', null, h('td', { style: 'white-space:nowrap' }, tone_ ? h('b', { text: name }) : h('span', { text: name })), h('td', { class: 'n', text: n != null ? n.toLocaleString('en-US') : '-' }),
            h('td', { class: 'n', text: reach != null ? pc0(reach) : '-' }), h('td', { class: 'n', text: near != null ? pc0(near) : '-' }),
            h('td', { class: 'n', text: both != null ? pc0(both) : '-' }), h('td', { class: 'n', text: up != null ? pc0(up) : '-' }), h('td', { class: 'n', text: tg != null ? pct(tg, 1) : '-' }));
        }
        function ttable(rowsEl) {
          return h('div', { class: 'tw' }, h('table', null, h('thead', null, h('tr', null, [h('th', { text: 'Group' }), h('th', { class: 'r', text: 'Days seen' }), h('th', { class: 'r', text: 'Reached the target' }), h('th', { class: 'r', text: 'Came close (80%+ of the way)' }), h('th', { class: 'r', text: 'Reached or came close' }), h('th', { class: 'r', text: 'Ended above the price then' }), h('th', { class: 'r', text: 'Typical target distance' })].map(function (x) { return x; }))), h('tbody', null, rowsEl)));
        }
        // patterns
        var PK = CT.pat && CT.pat._keys, prow = [], best = [];
        if (PK) {
          Object.keys(PK).filter(function (k) { return PK[k].n >= nm && PAT[k.split('.')[0]]; }).sort(function (a, b) { return (PK[b].reach + PK[b].near) - (PK[a].reach + PK[a].near); }).forEach(function (k) {
            var d = PK[k]; prow.push(trow(PAT[k.split('.')[0]].n + (d.bias === 'u' ? ' (bullish)' : ' (bearish: counts a fall)'), d.n, d.reach, d.near, d.moved, d.tg)); if (d.n >= 40) best.push([PAT[k.split('.')[0]].n + (d.bias === 'u' ? ' (bullish)' : ' (bearish)'), d.reach + d.near]);
          });
        }
        body.appendChild(h('div', { class: 'panel' }, h('h3', { text: 'Which chart patterns reach their target?' }),
          h('p', { class: 'small muted', style: 'margin:4px 0 8px', text: 'For every pattern the finder found on past days of ' + (CT.pat_n || 'many') + ' stocks, the site checked the next 21 trading days: did price reach the pattern\'s own target, come at least 80% of the way, and end higher (or lower, for bearish shapes) than the price on the day the pattern was seen? Sorted by reached-or-close. Patterns seen fewer than ' + nm + ' times are left out because a small count proves nothing.' }),
          PK && prow.length ? ttable(prow) : h('p', { class: 'notice', text: 'There was not enough past data to build this table this time.' }),
          best.length ? h('p', { class: 'small', style: 'margin-top:8px', text: 'Best so far among patterns seen 40+ times: ' + best.slice(0, 3).map(function (x) { return x[0] + ' (' + pc0(x[1]) + ' reached or close)'; }).join(', ') + '.' }) : null));
        // breakout score
        var brow = [];
        (CT.buckets || []).forEach(function (b) { if (b.n) brow.push(trow('Breakout score ' + b.name, b.n, b.thit, b.tnear, b.up, b.tpct)); });
        if (CT.base) brow.push(trow('All stocks not yet above their high', CT.base.n, CT.base.thit, CT.base.tnear, CT.base.up, CT.base.tpct, true));
        body.appendChild(h('div', { class: 'panel', style: 'margin-top:14px' }, h('h3', { text: 'Do higher breakout scores reach their target more often?' }),
          h('p', { class: 'small muted', style: 'margin:4px 0 8px', text: 'The target is the chart\'s measured move (range height added on top of the 20-day high). Each row is past days with that score, measured over the next ' + (CT.target_days || 20) + ' trading days. "Ended above" uses a ' + (CT.horizon || 10) + '-day look.' }),
          brow.length ? ttable(brow) : h('p', { class: 'notice', text: 'There was not enough past data to build this table this time.' })));
        // buy-low score
        var S2 = CT.setup, srow = [];
        if (S2) {
          S2.buy.forEach(function (b) { srow.push(trow(b.name, b.n, b.reach, b.near, b.up21 != null ? b.up21 : null, b.tg)); });
          srow.push(trow('Every day of every stock scanned', S2.all.n, S2.all.reach, S2.all.near, S2.all.up21, S2.all.tg, true));
        }
        body.appendChild(h('div', { class: 'panel', style: 'margin-top:14px' }, h('h3', { text: 'Does a higher buy-low score reach the target more often?' }),
          h('p', { class: 'small muted', style: 'margin:4px 0 8px', text: 'Same test for the buy-low score, using the chart target above the 20-day high, within 20 trading days. "Ended above" compares the price 21 days later with the price on the day.' }),
          S2 ? ttable(srow) : h('p', { class: 'notice', text: 'There was not enough past data to build this table this time.' }),
          h('p', { class: 'notice', style: 'margin-top:10px', text: 'How to read this honestly: a target that is close is reached more often than a far one, so compare the "Typical target distance" column too. A group is only worth trusting if it beats the "every day" or "all stocks" row by a clear margin and has many days behind it. About 2 years of free history is one market mood, and neighbouring days overlap, so treat gaps of a few points as noise.' })));
        // oscillators and candlesticks
        var SG = CT.sig;
        function sigRows(grp, names) {
          var rowsx = [], G = SG && SG[grp] || {};
          Object.keys(G).filter(function (k) { return G[k].n >= nm && names[k]; }).sort(function (a, b) { return (G[b].reach + G[b].near) - (G[a].reach + G[a].near); }).forEach(function (k) {
            var d = G[k]; rowsx.push(trow(names[k][0] + (names[k][1] === 'e' ? ' (either way: counts a rise)' : d.bias === 'u' ? ' (bullish)' : ' (bearish: counts a fall)'), d.n, d.reach, d.near, d.moved, d.tg));
          });
          if (rowsx.length && SG.all_u) { rowsx.push(trow('Every day (target above)', SG.all_u.n, SG.all_u.reach, SG.all_u.near, SG.all_u.moved, SG.all_u.tg, true)); }
          if (rowsx.length && SG.all_d) { rowsx.push(trow('Every day (target below)', SG.all_d.n, SG.all_d.reach, SG.all_d.near, SG.all_d.moved, SG.all_d.tg, true)); }
          return rowsx;
        }
        [['osc', 'Which momentum oscillator signals reach a target?', OSC, 'oscillator'], ['cdl', 'Which candlestick patterns reach a target?', CDL, 'candlestick']].forEach(function (x) {
          var rx = sigRows(x[0], x[2]);
          body.appendChild(h('div', { class: 'panel', style: 'margin-top:14px' }, h('h3', { text: x[1] }),
            h('p', { class: 'small muted', style: 'margin:4px 0 8px', text: 'These ' + x[3] + ' signals have no target of their own, so the site uses the same measured move as the breakout score: one recent range height above the 20-day high (below the 20-day low for bearish signals). It checks the next 21 trading days on past days of ' + (CT.pat_n || 'many') + ' stocks. Signals seen fewer than ' + nm + ' times are left out. Compare each row with the "Every day" rows.' }),
            rx.length ? ttable(rx) : h('p', { class: 'notice', text: 'There was not enough past data to build this table this time.' })));
        });
      } else if (TK.sec === 'bsh' || TK.sec === 'pth') {
        var C = BW.cal || {}, tbx = h('tbody');
        function xr(name, b, bold) { tbx.appendChild(h('tr', null, h('td', { style: 'white-space:nowrap' }, bold ? h('b', { text: name }) : h('span', { text: name })), h('td', { class: 'n', text: b && b.n ? b.n.toLocaleString('en-US') : '0' }), h('td', { class: 'n ' + (b && b.n ? tone(b.f10) : ''), text: b && b.n ? pct(b.f10, 2) : '-' }), h('td', { class: 'n', text: b && b.n ? pc0(b.up10) : '-' }), h('td', { class: 'n ' + (b && b.n ? tone(b.f21) : ''), text: b && b.n ? pct(b.f21, 2) : '-' }), h('td', { class: 'n', text: b && b.n ? pc0(b.up21) : '-' }))); }
        var heads = h('thead', null, h('tr', null, [h('th', { text: 'Group' }), h('th', { class: 'r', text: 'Days' }), h('th', { class: 'r', text: 'Avg move, 10 days' }), h('th', { class: 'r', text: 'Went up, 10 days' }), h('th', { class: 'r', text: 'Avg move, 21 days' }), h('th', { class: 'r', text: 'Went up, 21 days' })]));
        if (TK.sec === 'bsh') {
          var S = C.setup;
          if (!S) { body.appendChild(h('p', { class: 'notice', text: 'There was not enough past data to replay the buy-low and sell-high rules this time.' })); return; }
          S.buy.forEach(function (b) { xr(b.name, b); }); xr('Every day of every stock scanned', S.all, true); S.sell.forEach(function (b) { xr(b.name, b); });
          body.appendChild(h('div', { class: 'panel' }, h('h3', { text: 'Did buying low and selling high help?' }),
            h('p', { class: 'small muted', style: 'margin:4px 0 8px', text: 'The site replays both rules on past days of the liquid stocks it scanned (about 2 years) and measures the move over the next 10 and 21 trading days. Buy-low groups should beat the "every day" row. Sell-high groups should do worse than it (a lower number is what you want there).' }),
            h('div', { class: 'tw' }, h('table', null, heads, tbx)),
            h('p', { class: 'notice', style: 'margin-top:10px', text: 'If a group looks about the same as "every day", the rule is a way to organize a watch list, not an edge. Neighbouring days overlap and two years is one market mood, so small gaps mean little.' })));
        } else {
          var PH = C.pat;
          if (!PH) { body.appendChild(h('p', { class: 'notice', text: 'There was not enough past data to check the patterns this time.' })); return; }
          [['none', 'No pattern found'], ['stair', 'Staircase only'], ['uf', 'Bullish, still forming'], ['uc', 'Bullish, just confirmed'], ['df', 'Bearish, still forming'], ['dc', 'Bearish, just confirmed'], ['ef', 'Either way, forming']].forEach(function (g) { if (PH[g[0]]) xr(g[1], PH[g[0]], g[0] === 'none'); });
          body.appendChild(h('div', { class: 'panel' }, h('h3', { text: 'Did the chart patterns work?' }),
            h('p', { class: 'small muted', style: 'margin:4px 0 8px', text: 'The site ran its pattern finder on past days of ' + (C.pat_n || 'many') + ' stocks and measured what followed. If bullish groups beat "No pattern found" and bearish groups do worse, the patterns carried some information. If not, they did not, in this sample.' }),
            h('div', { class: 'tw' }, h('table', null, heads, tbx)),
            h('p', { class: 'notice', style: 'margin-top:10px', text: 'Pattern finding by computer also fires on random price moves. Judge the patterns by this table, not by how neat they look.' })));
        }
      } else {
        if (!CAL) { body.appendChild(h('p', { class: 'notice', text: 'There was not enough past data to build the history check this time.' })); return; }
        var tb2 = h('tbody');
        function row(name, b) {
          tb2.appendChild(h('tr', null, h('td', { style: 'white-space:nowrap' }, h('b', { text: name })), h('td', { class: 'n', text: b.n ? b.n.toLocaleString('en-US') : '0' }), h('td', { class: 'n', text: b.n ? pc0(b.event) : '-' }), h('td', { class: 'n', text: b.n ? pct(b.mean) : '-' }), h('td', { class: 'n', text: b.n ? pc0(b.up) : '-' }),
            h('td', { class: 'n', text: b.thit != null ? pc0(b.thit) : '-' }), h('td', { class: 'n', text: b.tpct != null ? pct(b.tpct, 0) : '-' })));
        }
        CAL.buckets.forEach(function (b) { row('Score ' + b.name, b); });
        row('All stocks not yet above their high', Object.assign({ n: CAL.base.n }, CAL.base));
        if (CALHZ) {
          var tb3 = h('tbody');
          [['week', 'This week'], ['month', 'This month']].forEach(function (x) {
            var d = CALHZ[x[0]];
            [['Chart looks ok to buy', d.buy], ['Neutral', d.mid], ['Chart looks ok to sell', d.sell], ['All days', d.all]].forEach(function (y) {
              tb3.appendChild(h('tr', null, h('td', { style: 'white-space:nowrap' }, h('b', { text: x[1] }), ' · ' + y[0]), h('td', { class: 'n', text: y[1].n.toLocaleString('en-US') }),
                h('td', { class: 'n ' + tone(y[1].mean), text: y[1].n ? pct(y[1].mean, 2) : '-' }), h('td', { class: 'n', text: y[1].n ? pc0(y[1].up) : '-' })));
            });
          });
          body.appendChild(h('div', { class: 'panel', style: 'margin-bottom:14px' }, h('h3', { text: 'Do the buy and sell signals work? Week and month check' }),
            h('p', { class: 'small muted', style: 'margin:4px 0 8px', text: 'For every past day of every liquid stock scanned, the site computed the same checks, then measured the move over the next 5 trading days (week) or 21 (month). If buy-side days did clearly better than "All days", and sell-side days did clearly worse, the signal has some value. If they look about the same, it does not.' }),
            h('div', { class: 'tw' }, h('table', null, h('thead', null, h('tr', null, [h('th', { text: 'Signal' }), h('th', { class: 'r', text: 'Days' }), h('th', { class: 'r', text: 'Average move after' }), h('th', { class: 'r', text: 'Share that went up' })])), tb3)),
            h('p', { class: 'notice', style: 'margin-top:10px', text: 'Limits: only about 2 years of free price history exists in this tool, so the year and 1+ year signals cannot be checked this way. Days next to each other overlap, which makes the results look more certain than they are, and 2 years is one market mood. Treat this as a rough guide.' })));
        }
        body.appendChild(h('div', { class: 'panel' }, h('h3', { text: 'What happened after each score in the past' }),
          h('p', { class: 'small muted', style: 'margin:4px 0 8px', text: 'The site replays its own score on every past trading day of the liquid stocks scanned (about 2 years) and checks what followed. Rows are days when the stock was still below its 20-day high.' }),
          h('div', { class: 'tw' }, h('table', null, h('thead', null, h('tr', null, [h('th', { text: 'Score' }), h('th', { class: 'r', text: 'Days' }), h('th', { class: 'r', text: 'Closed above the high within ' + CAL.horizon + ' days' }), h('th', { class: 'r', text: 'Average move over ' + CAL.horizon + ' days' }), h('th', { class: 'r', text: 'Share that went up' }), h('th', { class: 'r', text: 'Reached chart target within ' + CAL.target_days + ' days' }), h('th', { class: 'r', text: 'Typical target size' })])), tb2)),
          h('p', { class: 'notice', style: 'margin-top:10px', text: 'How to read this honestly: a stock close to its high crosses it more easily, so the "closed above" column rises with the score almost automatically. The columns that matter for judging usefulness are the average move and the share that went up. Compare them with the bottom row. If they barely differ, the score is a way to organize a watch list, not a money machine.' })));
      }
    }
    el.appendChild(h('div', { class: 'panel soft' }, h('h3', { text: 'Does it work? Check the record' }), seg)); el.appendChild(body); paint();
    return el;
  }

  // ------------------------------------------------------------ chrome + router
  function confetti() {
    var L = ['#5cc78c', '#2f9e63', '#a8e6c1', '#1a7545'];
    for (var j = 0; j < 24; j++) {
      (function (j) { var f = h('div', { class: 'fall' }); f.style.left = (Math.random() * 100) + '%'; f.style.background = L[j % 4]; f.style.setProperty('--dx', ((Math.random() - 0.5) * 160) + 'px'); f.style.animationDelay = (Math.random() * 1.2) + 's'; document.body.appendChild(f); setTimeout(function () { f.remove(); }, 6000); })(j);
    }
  }
  var TABS = [['today', 'Today'], ['screener', 'Screener'], ['spread', 'Spread'], ['stock', 'Stock'], ['picks', 'Picks'], ['learn', 'Learn'], ['track', 'Track record']];
  var main = document.getElementById('view'), tabs = document.getElementById('tabs'), cheer = document.getElementById('cheer');
  function route() {
    var hs = (location.hash || '#today').slice(1), tab = hs.split('-')[0], sym = hs.indexOf('-') > 0 ? hs.slice(hs.indexOf('-') + 1).toUpperCase() : '';
    if (!TABS.some(function (t) { return t[0] === tab; })) tab = 'today';
    tabs.textContent = '';
    TABS.forEach(function (t) { tabs.appendChild(h('a', { href: '#' + t[0] + (t[0] === 'stock' && sym && tab === 'stock' ? '-' + sym : ''), class: t[0] === tab ? 'on' : '', 'aria-current': t[0] === tab ? 'page' : null, text: t[1] })); });
    main.textContent = '';
    var v = tab === 'today' ? viewToday() : tab === 'screener' ? viewScreener() : tab === 'spread' ? viewSpread() : tab === 'stock' ? viewStock(sym) : tab === 'picks' ? viewPicks() : tab === 'learn' ? viewLearn() : viewTrack();
    main.appendChild(v);
    window.scrollTo(0, 0);
    document.title = 'Breakout Watch ' + (tab === 'stock' && sym ? sym : TABS.filter(function (t) { return t[0] === tab; })[0][1]);
  }
  window.addEventListener('hashchange', route);
  var msgs = META.messages || [];
  if (cheer && msgs.length > 1 && !reduce) {
    var mi = 0; setInterval(function () { cheer.style.opacity = 0; setTimeout(function () { mi = (mi + 1) % msgs.length; cheer.textContent = msgs[mi]; cheer.style.opacity = 1; }, 400); }, 9000);
  }
  if (!reduce) {
    var Lc = ['#5cc78c', '#2f9e63', '#a8e6c1', '#1a7545'];
    for (var k = 0; k < 7; k++) {
      var s = h('div', { class: 'bg-leaf' }); s.style.left = (5 + k * 14) + '%'; s.style.animationDuration = (22 + k * 3) + 's'; s.style.animationDelay = (-k * 4) + 's';
      s.innerHTML = '<svg viewBox="0 0 24 24"><path d="M3 21C3 9 11 3 21 3C21 14 15 21 3 21Z" fill="' + Lc[k % 4] + '"/></svg>'; document.body.appendChild(s);
    }
  }
  route();
})();
