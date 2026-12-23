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
  var BY = {};
  R.forEach(function (r) { BY[r.sym] = r; });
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
  var OPT = { days: 126, sma20: true, sma50: true, hi: true, box: true, tgt: true, bb: false, vol: true, rsi: false, macd: false };
  var LAYERS = [
    ['sma20', '20-day average', '#e0892f'], ['sma50', '50-day average', '#2f9e63'], ['hi', '20-day high', '#587263'],
    ['box', 'Recent range', '#9bd8b4'], ['tgt', 'Target', '#8a5cd6'], ['bb', 'Bollinger bands', '#8fb09d'],
    ['vol', 'Volume', '#a8d9bd'], ['rsi', 'RSI', '#587263'], ['macd', 'MACD', '#587263']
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
  var celebrated = false, TD = { sort: 'strength', size: '' }, TD_MORE = false, TD_N = 30;
  function viewToday() {
    var liquid = R.filter(function (r) { return r.liq; });
    var inside = liquid.filter(function (r) { return r.st === 'i'; }).sort(function (a, b) { return b.score - a.score; });
    var broke = liquid.filter(function (r) { return r.st === 'a'; }).sort(function (a, b) { return (b.vr5 || 0) - (a.vr5 || 0); });
    var near = inside.filter(function (r) { return r.gap <= 0.03; }).length;
    var talk = Object.keys(M).filter(function (s) { return BY[s]; }).sort(function (a, b) { return M[b].length - M[a].length || BY[b].score - BY[a].score; });
    var el = h('div', { class: 'stack' });
    function redraw() { var nv = viewToday(); if (el.parentNode) el.parentNode.replaceChild(nv, el); }
    // keep the strongest TD_N, apply the size filter, then the chosen order
    function arrange(items, getR) {
      var xs = items.slice(0, TD_N);
      if (TD.size) xs = xs.filter(function (x) { return sizeOf(getR(x).sym) === TD.size; });
      if (TD.sort === 'low') xs.sort(function (a, b) { return getR(a).price - getR(b).price; });
      if (TD.sort === 'high') xs.sort(function (a, b) { return getR(b).price - getR(a).price; });
      return xs.slice(0, TD_MORE ? TD_N : 8);
    }
    el.appendChild(h('div', { class: 'stats' },
      h('div', { class: 'stat' }, h('b', { text: R.length.toLocaleString('en-US') }), h('span', { text: 'US stocks scanned' })),
      h('div', { class: 'stat' }, h('b', { text: String(near) }), h('span', { text: 'liquid stocks within 3% of a breakout' })),
      h('div', { class: 'stat' }, h('b', { text: String(broke.length) }), h('span', { text: 'liquid stocks above their 20-day high' })),
      h('div', { class: 'stat' }, h('b', { text: String(talk.length) }), h('span', { text: 'stocks named by the sites on Picks' })),
      h('div', { class: 'panel soft', style: 'flex:1;min-width:260px;padding:8px 14px' }, h('label', { class: 'small muted', for: 'symsearch', text: 'Look up any stock' }), symSearch(goSym))));
    if (META.demo) el.appendChild(h('p', { class: 'notice bad', text: 'PRACTICE DATA. These stocks are made up so you can preview the design. The real site only ever uses real prices.' }));

    var sig = h('div', { class: 'panel' });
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
    var sizes = h('div', { class: 'chips' });
    [['', 'All sizes']].concat(SIZES).forEach(function (x) { sizes.appendChild(h('button', { class: 'chip' + (TD.size === x[0] ? ' on' : ''), type: 'button', text: x[1], onclick: function () { TD.size = x[0]; redraw(); } })); });
    var sortSel = h('select', { 'aria-label': 'Order', style: 'width:auto' });
    [['strength', 'Strongest signal first'], ['low', 'Price: low to high'], ['high', 'Price: high to low']].forEach(function (o) { var op = h('option', { value: o[0], text: o[1] }); if (TD.sort === o[0]) op.selected = true; sortSel.appendChild(op); });
    sortSel.addEventListener('change', function () { TD.sort = sortSel.value; redraw(); });
    function col(title, rows, side, empty) {
      var shown = arrange(rows, function (x) { return x[0]; }), ul = h('ul', { class: 'list' });
      shown.forEach(function (x) { ul.appendChild(sigRow(x[0], x[1], i, side)); });
      if (!shown.length) ul.appendChild(h('li', { class: 'muted', style: 'cursor:default', text: TD.size && rows.length ? 'None of the ' + TD_N + ' strongest are ' + TD.size.toLowerCase() + ' companies (or their size is not known).' : empty }));
      var all = h('button', { class: 'btn ghost', type: 'button', style: 'margin-top:8px', text: 'See all ' + rows.length + ' in the screener', onclick: function () { F = Object.assign({}, DEF, { hz: String(i), hzside: side > 0 ? 'buy' : 'sell', sort: 'hz', dir: side > 0 ? -1 : 1 }); go('#screener'); } });
      return h('div', null, h('h3', { text: title + ' (' + rows.length + ')' }), ul, rows.length > 8 ? all : null);
    }
    sig.appendChild(h('h2', { text: 'Buy and sell signals' }));
    sig.appendChild(h('p', { class: 'small muted', style: 'margin:4px 0 8px', text: 'Pick how far ahead you are looking. Each stock gets five chart checks for that time span (+1 good, 0 unclear, -1 bad). Three or more points in one direction makes the list. Liquid stocks only. Showing ' + hzd.label.toLowerCase() + ': ' + hzd.span + '.' + (i >= 2 ? ' Year and 1+ year signals use slow trends and could not be history-checked with 2 years of free data.' : '') }));
    sig.appendChild(chips);
    sig.appendChild(h('div', { style: 'display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin-top:8px' }, h('label', { class: 'small muted', text: 'Order ' }, sortSel), sizes));
    sig.appendChild(h('p', { class: 'small muted', style: 'margin-top:6px', text: 'Order and size apply to the ' + TD_N + ' strongest signals in each list, here and in the breakout lists below. Company size comes from Yahoo and is known for those strongest names, not for every stock.' }));
    sig.appendChild(h('div', { class: 'grid2', style: 'margin-top:10px' }, col('Chart looks ok to buy', buy, 1, 'No liquid stock has 3 or more good checks for this time span.'), col('Chart looks ok to sell', sell, -1, 'No liquid stock has 3 or more bad checks for this time span.')));
    sig.appendChild(h('p', { style: 'margin-top:8px' }, h('button', { class: 'btn ghost', type: 'button', text: TD_MORE ? 'Show fewer' : 'Show more (up to ' + TD_N + ' each)', onclick: function () { TD_MORE = !TD_MORE; redraw(); } })));
    sig.appendChild(h('p', { class: 'small muted', style: 'margin-top:6px', text: '"Hold" is a chart-based window: the longest time span on which the stock looks ok to buy. It is a guideline for reviewing, not advice. These signals come from price charts only and know nothing about earnings, news or your own situation. The Track record tab shows how week and month signals did in past data.' }));
    el.appendChild(sig);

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

  // ------------------------------------------------------------ SCREENER
  var DEF = { q: '', liquid: true, ex: '', sp: false, scoreMin: 0, state: '', up: false, rsi: '', tpctMin: '', vr: '', rec: false, outlook: '', pmin: '', pmax: '', hz: '', hzside: '', preset: '', sort: 'score', dir: -1, page: 0 };
  var F = Object.assign({}, DEF);
  var PRESETS = [
    ['near', 'Near a breakout', { state: 'i', scoreMin: 55 }, function (r) { return r.gap <= 0.03; }, 'Not broken out yet, within 3% of the 20-day high, readiness 55+.'],
    ['broke', 'Just broke out', { state: 'a' }, function (r) { return r.vr5 != null && r.vr5 >= 1.2; }, 'Closed above the 20-day high with volume at least 1.2x normal.'],
    ['coil', 'Coiling (squeeze)', { state: 'i' }, function (r) { return r.rank <= 0.2 && r.gap <= 0.06; }, 'Unusually quiet price, within 6% of the 20-day high.'],
    ['trend', 'Strong uptrend', { up: true, outlook: 'up' }, null, '20-day average above 50-day average, price above both, and the six-indicator outlook is leaning up.'],
    ['dip', 'Beaten down (RSI under 30)', { rsi: 'low' }, null, 'Sold hard recently. A bounce is possible but so is more falling. Higher risk.'],
    ['rec', 'Named by the sites', { rec: true }, null, 'Mentioned in the headlines on the Picks tab.']
  ];
  var SORTS = {
    hz: function (r) { var t = hzTotal(r, +F.hz); return t == null ? -9 : t; }, sym: function (r) { return r.sym; }, price: function (r) { return r.price; }, d1: function (r) { return r.d1; }, d20: function (r) { return r.d20; },
    score: function (r) { return r.score; }, sig: function (r) { return r.st === 'a' ? 100 : 100 - r.gap * 100; }, vs: function (r) { return r.price / r.hi - 1; },
    sq: function (r) { return 1 - r.rank; }, vr: function (r) { return r.vr5 == null ? -1 : r.vr5; }, rsi: function (r) { return r.rsi; },
    tpct: function (r) { return r.tpct; }, swing: function (r) { return r.swing == null ? -1 : r.swing; }, rec: function (r) { return (M[r.sym] || []).length; }
  };
  function applyFilter() {
    var q = F.q.trim().toUpperCase(), pr = PRESETS.filter(function (p) { return p[0] === F.preset; })[0];
    var out = R.filter(function (r) {
      if (F.liquid && !r.liq) return false;
      if (q && r.sym.indexOf(q) !== 0 && r.name.toUpperCase().indexOf(q) < 0) return false;
      if (F.ex && r.ex !== F.ex) return false;
      if (F.sp && !r.sp) return false;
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
    out.sort(function (a, b) { var x = f(a), y = f(b); return (x < y ? -1 : x > y ? 1 : 0) * F.dir || b.score - a.score; });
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
    var exs = {}; R.forEach(function (r) { exs[r.ex] = 1; });
    var exOpts = [['', 'All exchanges']].concat(Object.keys(exs).sort().map(function (x) { return [x, x]; }));
    var panel = h('details', { class: 'panel', open: window.innerWidth > 700 ? 'open' : null }, h('summary', { class: 'sym', style: 'cursor:pointer', text: 'Filters and presets' }), presetBox, presetNote,
      h('div', { class: 'filters' },
        ctl('Search', q), ctl('Exchange', sel('ex', exOpts)),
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
      var heads = [['sym', 'Stock'], ['price', 'Price', 1], ['d1', '1 day', 1, 1], ['d20', '20 days', 1, 1], ['score', 'Readiness'], ['sig', 'Signal'], ['vs', 'vs 20d high', 1], ['sq', 'Squeeze', 1, 1], ['vr', 'Volume', 1, 1], ['rsi', 'RSI', 1, 1], ['tpct', 'Chart target', 1], ['swing', '2wk swing', 1, 1], ['rec', 'Sites', 1, 1]];
      var tr = h('tr');
      heads.forEach(function (x) {
        var th = h('th', { class: 's' + (x[2] ? ' r' : '') + (x[3] ? ' hide-s' : '') + (F.sort === x[0] ? ' on' : ''), tabindex: 0, role: 'button', title: 'Sort by ' + x[1], text: x[1] + (F.sort === x[0] ? (F.dir < 0 ? ' ▼' : ' ▲') : '') });
        function sort() { if (F.sort === x[0]) F.dir = -F.dir; else { F.sort = x[0]; F.dir = x[0] === 'sym' ? 1 : -1; } paintResults(); }
        th.addEventListener('click', sort); th.addEventListener('keydown', function (e) { if (e.key === 'Enter') sort(); });
        tr.appendChild(th);
      });
      var tb = h('tbody');
      rows.slice(F.page * per, F.page * per + per).forEach(function (r) {
        var f = flagOf(r), mm = (M[r.sym] || []).length, vs = r.price / r.hi - 1;
        tb.appendChild(h('tr', { class: 'go', tabindex: 0, onclick: function () { goSym(r.sym); }, onkeydown: function (e) { if (e.key === 'Enter') goSym(r.sym); } },
          h('td', null, h('span', { class: 'sym', text: r.sym }), h('div', { class: 'muted small nm', text: r.name + (r.sp ? ' · S&P 500' : '') })),
          h('td', { class: 'n', text: money(r.price) }),
          h('td', { class: 'n hide-s ' + tone(r.d1), text: pct(r.d1) }), h('td', { class: 'n hide-s ' + tone(r.d20), text: pct(r.d20) }),
          h('td', null, scoreCell(r.score)),
          h('td', null, f ? pillEl(f.t, f.c, f.tip) : h('span', { class: 'muted', text: '-' })),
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
  function viewStock(sym) {
    var el = h('div', { class: 'stack' });
    el.appendChild(h('div', { class: 'panel soft' }, h('label', { class: 'small muted', for: 'symsearch', text: 'Find a stock' }), symSearch(goSym)));
    var r = BY[sym];
    if (!sym) { el.appendChild(h('p', { class: 'muted', text: 'Type a ticker above, or pick one from Today or the Screener.' })); return el; }
    if (!r) { el.appendChild(h('p', { class: 'notice', text: sym + ' is not one of the ' + R.length.toLocaleString('en-US') + ' stocks scanned today. The scan covers US exchange-listed common stocks that have enough price history.' })); return el; }
    var f = flagOf(r), o = outlookOf(r), b = bucketFor(r.score), an = (BW.analyst || {})[sym], l = lean(sym);
    var badges = h('div', { class: 'chips' }, pillEl(o.t, o.c, 'Six-indicator outlook score ' + (r.out > 0 ? '+' : '') + r.out), f && pillEl(f.t, f.c, f.tip), pillEl(r.ex, 'none'), sizeOf(sym) ? pillEl(sizeOf(sym) + ' company', 'none', 'Market value ' + big$(CAPS[sym])) : null, r.sp ? pillEl('S&P 500', 'none') : null, !r.liq && pillEl('thinly traded', 'watch', 'Price under $5 or under $2M traded a day. Signals are less reliable.'));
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
    el.appendChild(h('div', { class: 'cols' }, h('div', { class: 'panel' }, chartBlock(sym)), h('div', { class: 'stack' }, hh, hp, sc)));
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
      h('div', { class: 'meta' }, h('b', { text: a.source }), h('span', { text: a.date }), pillEl(a.label, cls, 'How this site labeled the headline')),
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
        (BW.feeds || []).forEach(function (s) { t2.appendChild(h('tr', null, h('td', null, link(s.url, s.name)), h('td', null, pillEl(s.ok ? 'loaded' : 'failed', s.ok ? 'up' : 'down')), h('td', { class: 'n', text: s.ok ? s.read + ' read, ' + s.used + ' named a stock' : '' }), h('td', { class: 'small muted', text: s.error || '' }))); });
        body.appendChild(h('div', { class: 'panel' }, h('p', { class: 'muted small', text: 'Each site\'s own public headline feed, read at the last update. Only headline, a short summary, a link and the date are used. If a site is marked failed, it was down or blocked the request, and nothing was made up in its place. Paid or members-only picks (such as Motley Fool Stock Advisor) are not in any public feed, so they cannot appear here.' }),
          h('div', { class: 'tw' }, h('table', null, h('thead', null, h('tr', null, ['Site', 'Status', 'Headlines', 'Note'].map(function (t) { return h('th', { text: t }); }))), t2))));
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
      [['chart', 'Read a chart'], ['key', 'Key indicators'], ['score', 'How the score works'], ['hz', 'Buy and sell signals'], ['words', 'Rating words'], ['high', 'How high?'], ['gloss', 'Glossary']].forEach(function (x) { seg.appendChild(h('button', { class: 'chip' + (LN.sec === x[0] ? ' on' : ''), type: 'button', text: x[1], onclick: function () { LN.sec = x[0]; paint(); } })); });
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
      [['log', 'Past top picks'], ['hist', 'History check']].forEach(function (x) { seg.appendChild(h('button', { class: 'chip' + (TK.sec === x[0] ? ' on' : ''), type: 'button', text: x[1], onclick: function () { TK.sec = x[0]; paint(); } })); });
      if (TK.sec === 'log') {
        var log = (BW.log || []);
        if (!log.length) { body.appendChild(h('p', { class: 'notice', text: 'The log starts today. Each daily update saves that day\'s top picks with their price. Later updates show how each one did, using real prices. Come back in a week or two.' })); return; }
        var tb = h('tbody'), wins = 0, done = 0;
        log.forEach(function (e) {
          var ret = e.now != null ? e.now / e.price - 1 : null; if (ret != null && e.days >= 5) { done++; if (ret > 0) wins++; }
          tb.appendChild(h('tr', { class: 'go', tabindex: 0, onclick: function () { goSym(e.sym); } }, h('td', { text: e.date }), h('td', null, h('span', { class: 'sym', text: e.sym })), h('td', { class: 'n', text: String(Math.round(e.score)) }), h('td', { class: 'n', text: money(e.price) }),
            h('td', { class: 'n', text: money(e.now) }), h('td', { class: 'n ' + tone(ret), text: pct(ret) }), h('td', { class: 'n', text: e.best != null ? pct(e.best / e.price - 1) : '-' }), h('td', { class: 'n', text: money(e.tgt) }),
            h('td', null, e.best != null && e.tgt && e.best >= e.tgt ? pillEl('reached', 'up') : pillEl('not yet', 'none'))));
        });
        body.appendChild(h('div', { class: 'panel' }, h('h3', { text: 'How our past top picks did' }), h('p', { class: 'small muted', style: 'margin:4px 0 8px', text: 'Every day the site saves its highest-scoring liquid stocks and their price that day. This table follows them with real prices afterward. ' + (done ? 'Of ' + done + ' picks older than 5 trading days, ' + wins + ' are up. ' : '') + 'Small numbers here mean little; the History check has far more data.' }),
          h('div', { class: 'tw' }, h('table', null, h('thead', null, h('tr', null, ['Date', 'Stock', 'Score', 'Price then', 'Price now', 'Change', 'Best since', 'Chart target', 'Target'].map(function (t) { return h('th', { text: t }); }))), tb))));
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
  var TABS = [['today', 'Today'], ['screener', 'Screener'], ['stock', 'Stock'], ['picks', 'Picks'], ['learn', 'Learn'], ['track', 'Track record']];
  var main = document.getElementById('view'), tabs = document.getElementById('tabs'), cheer = document.getElementById('cheer');
  function route() {
    var hs = (location.hash || '#today').slice(1), tab = hs.split('-')[0], sym = hs.indexOf('-') > 0 ? hs.slice(hs.indexOf('-') + 1).toUpperCase() : '';
    if (!TABS.some(function (t) { return t[0] === tab; })) tab = 'today';
    tabs.textContent = '';
    TABS.forEach(function (t) { tabs.appendChild(h('a', { href: '#' + t[0] + (t[0] === 'stock' && sym && tab === 'stock' ? '-' + sym : ''), class: t[0] === tab ? 'on' : '', 'aria-current': t[0] === tab ? 'page' : null, text: t[1] })); });
    main.textContent = '';
    var v = tab === 'today' ? viewToday() : tab === 'screener' ? viewScreener() : tab === 'stock' ? viewStock(sym) : tab === 'picks' ? viewPicks() : tab === 'learn' ? viewLearn() : viewTrack();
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
