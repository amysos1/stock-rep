"""Breakout Watch page builder: a green and white, mostly-white page with a little
sprout mascot, gentle animation and encouraging words. Pure string building, no
numbers are made up here; everything shown comes from the data passed in."""
import html
import json

import numpy as np

import bw_core as bc

MESSAGES = [
    "Every chart you read makes the next one easier.",
    "Small steps, steady growth.",
    "Patience is a strategy too.",
    "Checking the facts first is a great habit.",
    "You are building a skill that lasts.",
    "Curiosity beats guessing, every time.",
    "Learning something new today? That counts as progress.",
    "Slow and steady is a perfectly good pace.",
]

CSS = """
:root{--bg:#ffffff;--mint:#f3fbf6;--mint2:#e2f5e9;--line:#d6ecdd;--ink:#1c3226;--muted:#587263;
--green:#2f9e63;--green-deep:#1a7545;--leaf:#5cc78c;--up:#1a7545;--up-soft:#e2f5e9;
--down:#bf4f43;--down-soft:#fdeeec;--watch:#8c6200;--watch-soft:#fff5d9;
--head:"Fredoka","Nunito",system-ui,sans-serif;--body:"Nunito",system-ui,-apple-system,"Segoe UI",sans-serif;--data:ui-monospace,"SF Mono",Menlo,Consolas,monospace}
html{color-scheme:light}*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.6 var(--body);padding:0 0 56px;position:relative;overflow-x:hidden}
.wrap{max-width:1000px;margin:0 auto;padding:0 16px;display:flex;flex-direction:column;gap:32px;position:relative;z-index:1}
h1,h2,h3{font-family:var(--head);margin:0;line-height:1.2;font-weight:600;text-wrap:balance}
h1{font-size:2.3rem;color:var(--green-deep)}h2{font-size:1.35rem}h3{font-size:1rem}p{margin:0}
.sub{color:var(--muted);margin-top:4px;font-size:.95rem;max-width:70ch}
.hero{background:var(--mint);border-bottom:2px solid var(--line);padding:26px 16px 22px;position:relative;z-index:1}
.hero-in{max-width:1000px;margin:0 auto;display:flex;gap:18px;align-items:center;flex-wrap:wrap}
.hero-text{flex:1;min-width:240px;display:flex;flex-direction:column;gap:8px}
.cheer{font-family:var(--head);font-size:1.15rem;color:var(--green-deep);min-height:2.4em;transition:opacity .4s}
.asof{font-size:.88rem;color:var(--muted)}
.mascot{width:96px;height:96px;flex:none;animation:bob 3.2s ease-in-out infinite}.mascot.sm{width:44px;height:44px;animation:none}
.stock details:hover .mascot.sm,.mascot.sm:hover{animation:wiggle .6s ease-in-out}
.leaves{transform-origin:40px 26px;animation:sway 3s ease-in-out infinite}.eye{transform-box:fill-box;transform-origin:center;animation:blink 4.5s infinite}
.twinkle{transform-box:fill-box;transform-origin:center;animation:twinkle 1.6s ease-in-out infinite}
@keyframes bob{0%,100%{transform:translateY(0)}50%{transform:translateY(-6px)}}
@keyframes sway{0%,100%{transform:rotate(-5deg)}50%{transform:rotate(5deg)}}
@keyframes blink{0%,92%,100%{transform:scaleY(1)}95%{transform:scaleY(.1)}}
@keyframes twinkle{0%,100%{transform:scale(.7);opacity:.6}50%{transform:scale(1.15);opacity:1}}
@keyframes wiggle{0%,100%{transform:rotate(0)}25%{transform:rotate(-9deg)}75%{transform:rotate(9deg)}}
@keyframes drift{0%{transform:translate(0,-40px) rotate(0)}100%{transform:translate(40px,105vh) rotate(260deg)}}
@keyframes fall{0%{transform:translate(0,-20px) rotate(0);opacity:1}100%{transform:translate(var(--dx),105vh) rotate(540deg);opacity:.9}}
@keyframes rise{from{transform:translateY(10px)}to{transform:none}}
@keyframes grow{from{transform:scaleX(0)}to{transform:scaleX(1)}}
.bg-leaf{position:fixed;top:0;width:22px;height:22px;opacity:.35;pointer-events:none;z-index:0;animation:drift linear infinite}
.fall{position:fixed;top:0;width:12px;height:12px;border-radius:2px 10px 2px 10px;pointer-events:none;z-index:5;animation:fall 3.6s ease-in forwards}
.panel,.card{background:#fff;border:2px solid var(--line);border-radius:18px;padding:18px;min-width:0}
.panel{animation:rise .5s ease-out both}.soft{background:var(--mint)}
.pill{display:inline-block;border-radius:99px;padding:2px 12px;font-size:.8rem;font-weight:700;white-space:nowrap}
.up{background:var(--up-soft);color:var(--up)}.down{background:var(--down-soft);color:var(--down)}.mixed{background:var(--mint2);color:var(--green-deep)}.watch{background:var(--watch-soft);color:var(--watch)}.none{background:#fff;color:var(--muted);border:1.5px solid var(--line)}
.notice{background:var(--watch-soft);color:var(--watch);border-radius:14px;padding:10px 16px;font-size:.92rem}.notice.bad{background:var(--down-soft);color:var(--down)}
a{color:var(--green-deep)}.muted{color:var(--muted)}
table{border-collapse:collapse;width:100%}th,td{text-align:left;padding:9px 10px;border-bottom:1.5px solid var(--line);font-size:.92rem;vertical-align:middle}
th{font-size:.72rem;text-transform:uppercase;letter-spacing:.07em;color:var(--muted)}
td.n{font-family:var(--data);font-variant-numeric:tabular-nums;white-space:nowrap}.tw{overflow-x:auto}
.bar{display:inline-block;vertical-align:middle;width:86px;height:10px;border-radius:9px;background:var(--mint2);overflow:hidden;margin-right:8px}
.bar>i{display:block;height:100%;background:var(--green);border-radius:9px;transform-origin:left;animation:grow .8s ease-out both}
.head{display:flex;flex-wrap:wrap;gap:10px;align-items:center;justify-content:space-between}
.sym{font-family:var(--head);font-size:1.6rem;color:var(--green-deep)}.badges{display:flex;flex-wrap:wrap;gap:8px}
.stock>details{border:2px solid var(--line);border-radius:22px;padding:6px 16px 16px;background:#fff}
.stock summary{cursor:pointer;display:flex;gap:12px;align-items:center;flex-wrap:wrap;padding:8px 0;list-style:none}.stock summary::-webkit-details-marker{display:none}
.stack{display:flex;flex-direction:column;gap:14px}.stock .inner{margin-top:8px}
.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:12px}
.card .top{display:flex;justify-content:space-between;gap:8px;align-items:baseline;flex-wrap:wrap}.card .val{font-family:var(--data);font-size:.85rem;color:var(--muted);margin:6px 0}
dt{font-size:.72rem;text-transform:uppercase;letter-spacing:.07em;color:var(--muted);margin-top:8px}dd{margin:0;font-size:.92rem}
.legend{display:flex;flex-wrap:wrap;gap:6px 16px;font-size:.84rem;color:var(--muted);margin:10px 0 6px}.legend span::before{content:"";display:inline-block;width:18px;border-top:3px solid currentColor;vertical-align:middle;margin-right:6px}
.chart{overflow-x:auto}.chart svg{display:block;width:100%;min-width:560px;height:auto}.chart text{font:11px var(--data);fill:var(--muted)}
ul.calls{list-style:none;margin:0;padding:0;display:flex;flex-direction:column;gap:8px}ul.calls li{border:1.5px solid var(--line);border-radius:14px;padding:10px 14px;background:#fff}
.meta{display:flex;flex-wrap:wrap;gap:8px;align-items:center;font-size:.88rem;color:var(--muted)}.meta b{color:var(--ink)}
.chip{display:inline-block;font:inherit;font-size:.82rem;font-weight:700;border:1.5px solid var(--line);background:#fff;color:var(--green-deep);border-radius:99px;padding:2px 10px;cursor:pointer}
.chip:hover{background:var(--mint2)}
.calc input{font:inherit;font-size:1.05rem;padding:10px 14px;border:2px solid var(--line);border-radius:14px;width:min(100%,320px);color:var(--ink);background:#fff;text-transform:uppercase}
.calc input:focus-visible,.chip:focus-visible,button:focus-visible,summary:focus-visible,a:focus-visible{outline:3px solid var(--leaf);outline-offset:2px}
.calc .row{display:flex;gap:10px;flex-wrap:wrap;align-items:center}
.big{font-family:var(--head);font-size:2.6rem;color:var(--green-deep);line-height:1}
.lesson{display:flex;gap:14px;align-items:flex-start}.lesson .mascot{width:56px;height:56px;animation:none}
footer{color:var(--muted);font-size:.85rem;max-width:74ch}
@media (prefers-reduced-motion:reduce){*,*::before,*::after{animation:none!important;transition:none!important}.bg-leaf,.fall{display:none}}
"""

JS_COMMON = """
(function(){
  var reduce=window.matchMedia&&window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  var msgs=__MSGS__,el=document.getElementById('cheer');
  if(el&&msgs.length>1&&!reduce){var i=msgs.indexOf(el.textContent);if(i<0)i=0;
    setInterval(function(){el.style.opacity=0;setTimeout(function(){i=(i+1)%msgs.length;el.textContent=msgs[i];el.style.opacity=1},400)},9000)}
  if(reduce)return;
  var L=['#5cc78c','#2f9e63','#a8e6c1','#1a7545'];
  for(var k=0;k<7;k++){var s=document.createElement('div');s.className='bg-leaf';s.style.left=(5+k*14)+'%';s.style.animationDuration=(22+k*3)+'s';s.style.animationDelay=(-k*4)+'s';
    s.innerHTML='<svg viewBox="0 0 24 24"><path d="M3 21C3 9 11 3 21 3C21 14 15 21 3 21Z" fill="'+L[k%4]+'"/></svg>';document.body.appendChild(s)}
  if(document.body.getAttribute('data-celebrate')==='1'){
    for(var j=0;j<26;j++){(function(j){var f=document.createElement('div');f.className='fall';f.style.left=(Math.random()*100)+'%';f.style.background=L[j%4];f.style.setProperty('--dx',((Math.random()-.5)*160)+'px');f.style.animationDelay=(Math.random()*1.2)+'s';document.body.appendChild(f);setTimeout(function(){f.remove()},6000)})(j)}}
})();
"""

JS_CALC = """
(function(){
  var D=__DATA__,NAMES=__NAMES__,MAX=__MAX__,EST=__EST__;
  var by={};D.forEach(function(r){by[r.s]=r});
  var out=document.getElementById('calcOut'),inp=document.getElementById('calcIn');
  function T(tag,txt,cls){var n=document.createElement(tag);if(txt!=null)n.textContent=txt;if(cls)n.className=cls;return n}
  function reading(r,k){
    if(k===0)return r.g<0?((-r.g*100).toFixed(1)+'% above the 20-day high'):((r.g*100).toFixed(1)+'% below the 20-day high');
    if(k===1)return 'Tighter than '+Math.round((1-r.k)*100)+'% of the last 100 days';
    if(k===2)return r.t===20?'Uptrend':r.t===10?'Mixed trend':'No uptrend';
    if(k===3)return r.v==null?'No volume data':r.v.toFixed(1)+'x normal volume';
    if(k===4)return 'RSI '+Math.round(r.r);
    return 'Histogram '+(r.h>=0?'+':'')+r.h.toFixed(2);
  }
  function show(sym){
    sym=(sym||'').trim().toUpperCase();var r=by[sym];out.textContent='';
    if(!sym)return;
    if(!r){out.appendChild(T('p',sym+' is not one of the '+D.length+' stocks scanned today, so there is no real calculation to show. Today\\'s scan covers the S&P 500 plus any stock The Motley Fool mentioned.','muted'));return}
    var head=T('div',null,'head');var l=T('div');l.appendChild(T('span',r.s,'sym'));l.appendChild(T('span','  '+r.n+'  '+r.p.toFixed(2),'muted'));head.appendChild(l);
    var b=T('div',null,'badges');b.appendChild(T('span',r.o,'pill '+(r.ok==='up'?'up':r.ok==='down'?'down':'mixed')));
    if(r.st==='above')b.appendChild(T('span','Already above its 20-day high','pill up'));head.appendChild(b);out.appendChild(head);
    var sc=T('p',null);sc.style.margin='14px 0 4px';sc.appendChild(T('span',String(Math.round(r.c)),'big'));sc.appendChild(T('span',' out of 100 breakout readiness','muted'));out.appendChild(sc);
    var e=EST(r.c);out.appendChild(T('p',e,'muted'));
    var wrap=T('div',null,'tw');wrap.style.marginTop='12px';var tb=T('table');var th=T('thead');var hr=T('tr');['Rule','Reading','Points'].forEach(function(x){hr.appendChild(T('th',x))});th.appendChild(hr);tb.appendChild(th);
    var body=T('tbody');for(var k=0;k<6;k++){var tr=T('tr');tr.appendChild(T('td',NAMES[k]));tr.appendChild(T('td',reading(r,k)));var td=T('td');var bar=T('span',null,'bar');var fill=document.createElement('i');fill.style.width=(r.p6[k]/MAX[k]*100)+'%';bar.appendChild(fill);td.appendChild(bar);td.appendChild(T('span',r.p6[k].toFixed(0)+' of '+MAX[k],'n'));tr.appendChild(td);body.appendChild(tr)}
    var tot=T('tr');tot.appendChild(T('td','Total'));tot.appendChild(T('td',''));tot.appendChild(T('td',r.c.toFixed(0)+' of 100','n'));body.appendChild(tot);tb.appendChild(body);wrap.appendChild(tb);out.appendChild(wrap);
  }
  document.getElementById('calcGo').addEventListener('click',function(){show(inp.value)});
  inp.addEventListener('keydown',function(e){if(e.key==='Enter')show(inp.value)});
  document.addEventListener('click',function(e){var c=e.target.closest&&e.target.closest('[data-sym]');if(c){inp.value=c.getAttribute('data-sym');show(inp.value);document.getElementById('calc').scrollIntoView({behavior:'smooth',block:'start'})}});
  if(D.length)show(D.slice().sort(function(a,b){return b.c-a.c})[0].s);
})();
"""


def e(x):
    return html.escape(str(x), quote=True)


def pct(x):
    if abs(x) < 0.0005:
        return "0.0%"
    return "%+.1f%%" % (x * 100)


def mascot(mood="happy", cls=""):
    cheeks = '<circle cx="26" cy="58" r="4.5" fill="#ffd9d2" opacity=".85"/><circle cx="54" cy="58" r="4.5" fill="#ffd9d2" opacity=".85"/>'
    if mood == "sleepy":
        eyes = ('<path d="M26 52 Q31 56 36 52" stroke="#1c3226" stroke-width="2.6" fill="none" stroke-linecap="round"/>'
                '<path d="M44 52 Q49 56 54 52" stroke="#1c3226" stroke-width="2.6" fill="none" stroke-linecap="round"/>')
        mouth = '<path d="M36 64 Q40 61 44 64" stroke="#1c3226" stroke-width="2.4" fill="none" stroke-linecap="round"/>'
        extra = '<text x="58" y="38" font-family="Fredoka,sans-serif" font-size="13" font-weight="600" fill="#5cc78c">z</text>'
    else:
        eyes = ('<ellipse class="eye" cx="31" cy="52" rx="2.8" ry="3.6" fill="#1c3226"/>'
                '<ellipse class="eye" cx="49" cy="52" rx="2.8" ry="3.6" fill="#1c3226"/>')
        if mood == "calm":
            mouth = '<path d="M35 63 H45" stroke="#1c3226" stroke-width="2.4" fill="none" stroke-linecap="round"/>'
            extra = ""
        else:
            mouth = '<path d="M33 61 Q40 69 47 61" stroke="#1c3226" stroke-width="2.6" fill="none" stroke-linecap="round"/>'
            extra = ('<path class="twinkle" d="M66 22 L68 28 L74 30 L68 32 L66 38 L64 32 L58 30 L64 28Z" fill="#f2c94c"/>' if mood == "excited" else "")
    return ('<svg class="mascot %s" viewBox="0 0 80 80" aria-hidden="true"><g class="leaves">'
            '<path d="M40 25 C40 14 33 9 24 10 C24 19 31 25 40 25Z" fill="#5cc78c"/>'
            '<path d="M40 25 C40 14 47 9 56 10 C56 19 49 25 40 25Z" fill="#2f9e63"/></g>'
            '<path d="M40 25 V32" stroke="#2f9e63" stroke-width="3" stroke-linecap="round"/>'
            '<circle cx="40" cy="55" r="24" fill="#e2f5e9" stroke="#5cc78c" stroke-width="2.5"/>%s%s%s%s</svg>') % (cls, eyes, cheeks, mouth, extra)


def chart_svg(a, sym):
    W, H, L, R, T, B = 720, 300, 48, 12, 12, 22
    close = a["close"]
    N = min(len(close), 120)
    off = len(close) - N
    cols = dict((k, a[k].to_numpy(dtype=float)) for k in ("s20", "s50", "hi20"))
    cl = close.to_numpy(dtype=float)
    vals = list(cl[off:])
    for arr in cols.values():
        vals += [v for v in arr[off:] if not np.isnan(v)]
    mn, mx = min(vals), max(vals)
    pad = (mx - mn) * 0.06 or 1.0
    mn, mx = mn - pad, mx + pad

    def X(k):
        return L + (k - off) / (N - 1) * (W - L - R)

    def Y(v):
        return T + (1 - (v - mn) / (mx - mn)) * (H - T - B)

    def path(arr):
        d, on = "", False
        for k in range(off, len(arr)):
            if np.isnan(arr[k]):
                on = False
                continue
            d += "%s%.1f %.1f" % ("L" if on else "M", X(k), Y(arr[k]))
            on = True
        return d

    grid = ""
    for g in range(5):
        v = mn + (mx - mn) * g / 4
        y = Y(v)
        grid += '<line x1="%d" x2="%d" y1="%.1f" y2="%.1f" stroke="#d6ecdd"/><text x="%d" y="%.1f" text-anchor="end">%.2f</text>' % (L, W - R, y, y, L - 6, y + 4, v)
    area = path(cl) + "L%.1f %.1fL%.1f %.1fZ" % (X(len(cl) - 1), H - B, X(off), H - B)
    lx, ly = X(len(cl) - 1), Y(cl[-1])
    return ('<svg viewBox="0 0 %d %d" role="img" aria-label="Price chart for %s with 20-day and 50-day averages and the 20-day high">%s'
            '<path d="%s" fill="#e2f5e9" opacity=".55"/>'
            '<path d="%s" fill="none" stroke="#587263" stroke-width="1.3" stroke-dasharray="5 4"/>'
            '<path d="%s" fill="none" stroke="#c98a00" stroke-width="1.8"/>'
            '<path d="%s" fill="none" stroke="#2f9e63" stroke-width="2"/>'
            '<path d="%s" fill="none" stroke="#1c3226" stroke-width="1.7"/>'
            '<circle cx="%.1f" cy="%.1f" r="4.5" fill="#fff" stroke="#1c3226" stroke-width="2"/>'
            '<text x="%d" y="%d">%d trading days ago</text><text x="%d" y="%d" text-anchor="end">latest</text></svg>') % (
        W, H, e(sym), grid, area, path(cols["hi20"]), path(cols["s50"]), path(cols["s20"]), path(cl), lx, ly, L, H - 5, N, W - R, H - 5)


# ----------------------------------------------------------------- fragments


def estimate_text(score, cal):
    b = bc.bucket_for(score, cal)
    if not b:
        return "There is not enough past data to estimate what usually follows a score like this."
    return ("In past data, stocks scoring %s closed above their 20-day high within %d trading days %.0f%% of the time (a typical day: %.0f%%). "
            "Their average move over those %d days was %s (a typical day: %s). Being close to a high makes crossing it easier, so the average move is the fairer test."
            ) % (b["name"], cal["horizon"], b["event"] * 100, cal["base"]["event"] * 100, cal["horizon"], pct(b["mean"]), pct(cal["base"]["mean"]))


def estimate_short(score, cal):
    b = bc.bucket_for(score, cal)
    return ("%.0f%% (typical %.0f%%)" % (b["event"] * 100, cal["base"]["event"] * 100)) if b else "-"


def score_bar(score):
    return '<span class="bar"><i style="width:%.0f%%"></i></span><span class="n">%.0f</span>' % (score, score)


def readiness_table(rn):
    rows = ""
    for p in rn["parts"]:
        rows += ('<tr><td><b>%s</b><div class="muted" style="font-size:.85rem">%s</div></td><td>%s</td>'
                 '<td><span class="bar"><i style="width:%.0f%%"></i></span><span class="n">%.0f of %d</span></td></tr>') % (
            e(p["name"]), e(p["why"]), e(p["value"]), p["pts"] / p["max"] * 100, p["pts"], p["max"])
    rows += '<tr><td><b>Total</b></td><td></td><td class="n"><b>%.0f of 100</b></td></tr>' % rn["score"]
    return '<div class="tw"><table><thead><tr><th>Rule</th><th>Reading</th><th>Points</th></tr></thead><tbody>%s</tbody></table></div>' % rows


def analyst_html(rows, note):
    out = ['<div class="panel"><h3>What analysts are saying</h3>']
    if rows:
        ups = sum(1 for r in rows if r["action"] == "Upgrade")
        downs = sum(1 for r in rows if r["action"] == "Downgrade")
        out.append('<p class="muted" style="margin:6px 0 10px">Rating changes in the last 90 days (most recent %d shown): <b>%d</b> upgrade(s), <b>%d</b> downgrade(s). Source: Yahoo Finance.</p><ul class="calls">' % (len(rows), ups, downs))
        for r in rows:
            ap = "up" if r["action"] == "Upgrade" else "down" if r["action"] == "Downgrade" else "none"
            bp = {"Buy": "up", "Sell": "down", "Hold": "mixed"}.get(r["bucket"], "none")
            move = ("%s &rarr; %s" % (e(r["frm"]), e(r["to"]))) if r["frm"] and r["to"] else e(r["to"] or r["frm"])
            bchip = ('<span class="pill %s">%s</span>' % (bp, e(r["bucket"]))) if r["bucket"] else ""
            out.append('<li><div class="meta"><b>%s</b><span>%s</span><span class="pill %s">%s</span>%s</div><div style="margin-top:4px">%s</div></li>' % (
                e(r["firm"]), e(r["date"]), ap, e(r["action"]), bchip, move))
        out.append("</ul>")
    else:
        out.append('<p class="muted" style="margin-top:6px">%s</p>' % e(note or "No analyst rating changes found."))
    out.append("</div>")
    return "".join(out)


def mood_for(a):
    if a["flag"] and a["flag"][1] in ("Breakout", "Near breakout", "Possible breakout"):
        return "excited"
    return {"up": "happy", "down": "sleepy"}.get(a["outlook"][0], "calm")


def detail_html(f, cal, today, is_open):
    a, rn, sym = f["a"], f["rn"], f["sym"]
    badges = '<span class="pill %s">%s</span>' % (a["outlook"][0], a["outlook"][1])
    badges += ('<span class="pill %s">%s</span>' % (a["flag"][0], e(a["flag"][1]))) if a["flag"] else '<span class="pill none">No breakout signal</span>'
    badges += '<span class="pill mixed">Readiness %.0f</span>' % rn["score"]
    age = (today - f["last_date"].date()).days
    if age >= 5:
        badges += '<span class="pill watch">Prices are %d days old</span>' % age
    flagline = e(a["flag"][2]) if a["flag"] else "Price is not near a breakout or breakdown level right now. That is okay, not every day has news."
    cards = ""
    for s in a["sigs"]:
        cl, tx = {"up": ("up", "Bullish"), "down": ("down", "Bearish")}.get(s["tone"], ("none", "Neutral"))
        cards += ('<article class="card"><div class="top"><h3>%s</h3><span class="pill %s">%s</span></div><div class="val">%s</div>'
                  '<dl><dt>What it measures</dt><dd>%s</dd><dt>Reading right now</dt><dd>%s</dd></dl></article>') % (
            e(s["name"]), cl, tx, e(s["value"]), e(s["what"]), e(s["now"]))
    why = ""
    if f.get("why"):
        why = '<div class="panel soft"><h3>Why it is on this page</h3><p style="margin-top:6px">%s</p></div>' % e(f["why"])
    return ('<section class="stock" id="s-%s"><details%s><summary>%s<span class="sym">%s</span><span class="muted">%s</span>'
            '<span class="muted" style="font-family:var(--data)">%.2f</span><span class="badges">%s</span></summary>'
            '<div class="inner stack"><p class="muted">%s Last price date: %s.</p>%s'
            '<div class="panel"><h3>Breakout readiness calculator</h3><p class="muted" style="margin:6px 0 10px">%s</p>%s</div>'
            '<div class="panel"><div class="legend"><span style="color:#1c3226">Price</span><span style="color:#2f9e63">20-day average</span><span style="color:#c98a00">50-day average</span><span style="color:#587263">Highest close of prior 20 days</span></div><div class="chart">%s</div></div>'
            '<p class="muted" style="font-size:.9rem">Outlook score %+d from %d indicators. Each bullish reading adds 1, each bearish reading subtracts 1. +3 or more reads as leaning up, -3 or less as leaning down.</p>'
            '%s<div class="cards">%s</div></div></details></section>') % (
        e(sym), " open" if is_open else "", mascot(mood_for(a), "sm"), e(sym), e(f["name"]), a["last"], badges, flagline,
        f["last_date"].strftime("%b %d, %Y"), why, e(estimate_text(rn["score"], cal)), readiness_table(rn),
        chart_svg(a, sym), a["score"], len(a["sigs"]), analyst_html(f["analysts"], f["analyst_note"]), cards)


def candidates_table(rows, cal, limit=12):
    body = ""
    for i, r in enumerate(rows[:limit], 1):
        body += ('<tr><td class="n">%d</td><td><button class="chip" data-sym="%s">%s</button><div class="muted" style="font-size:.82rem">%s</div></td>'
                 '<td class="n">%.2f</td><td>%s</td><td class="n">%s</td><td><span class="pill %s">%s</span></td></tr>') % (
            i, e(r["sym"]), e(r["sym"]), e(r["name"]), r["last"], score_bar(r["score"]), e(estimate_short(r["score"], cal)),
            r["outlook"][0], e(r["outlook"][1]))
    if not body:
        return '<p>No stock is close to its 20-day high right now. Patience is part of the plan.</p>'
    return ('<div class="tw"><table><thead><tr><th>#</th><th>Stock</th><th>Last close</th><th>Readiness (0 to 100)</th>'
            '<th>Past chance of crossing the high in %d days</th><th>Outlook</th></tr></thead><tbody>%s</tbody></table></div>') % (
        (cal or {}).get("horizon", bc.HORIZON), body)


def broke_out_table(rows, limit=10):
    body = ""
    for r in rows[:limit]:
        vol = ("%.1fx" % r["vr3"]) if r.get("vr3") else "-"
        confirm = '<span class="pill up">Heavy volume</span>' if r.get("vr3") and r["vr3"] >= 1.5 else '<span class="pill watch">Volume not confirming</span>'
        body += ('<tr><td><button class="chip" data-sym="%s">%s</button><div class="muted" style="font-size:.82rem">%s</div></td>'
                 '<td class="n">%.2f</td><td class="n">%s</td><td class="n">%s</td><td>%s</td></tr>') % (
            e(r["sym"]), e(r["sym"]), e(r["name"]), r["last"], pct(r["above"]), vol, confirm)
    if not body:
        return '<p>No stock closed above its 20-day high today.</p>'
    return ('<div class="tw"><table><thead><tr><th>Stock</th><th>Last close</th><th>Above the old high by</th><th>3-day volume</th><th>Confirmation</th></tr></thead><tbody>%s</tbody></table></div>') % body


def fool_section(fool, fool_note, by_sym):
    if fool is None:
        return ('<section><h2>What The Motley Fool is writing about</h2><div class="notice bad">The Motley Fool headlines could not be loaded this time (%s). '
                'Nothing is shown rather than a guess.</div></section>') % e(fool_note)
    with_t = [a for a in fool if a["tickers"]]
    agg = {}
    for a in fool:
        for t in a["tickers"]:
            g = agg.setdefault(t, dict(n=0, buy=0, caution=0, titles=[]))
            g["n"] += 1
            g["buy"] += a["stance"] == "Buy-leaning"
            g["caution"] += a["stance"] == "Caution-leaning"
            g["titles"].append(a["title"])
    rows = ""
    for t, g in sorted(agg.items(), key=lambda kv: (-kv[1]["buy"], -kv[1]["n"]))[:15]:
        r = by_sym.get(t)
        ours = ('<span class="n">%.0f</span> <span class="pill %s">%s</span>' % (r["score"], r["outlook"][0], e(r["outlook"][1]))) if r else '<span class="muted">no price data</span>'
        chip = ('<button class="chip" data-sym="%s">%s</button>' % (e(t), e(t))) if r else '<b>%s</b>' % e(t)
        rows += '<tr><td>%s</td><td class="n">%d</td><td class="n">%d</td><td class="n">%d</td><td>%s</td></tr>' % (chip, g["n"], g["buy"], g["caution"], ours)
    summary = ('<div class="panel"><h3>Stocks in the latest Motley Fool headlines</h3><p class="muted" style="margin:6px 0 10px">Counted from the %d most recent headlines. '
               '"Buy-leaning" and "caution-leaning" come from simple keyword matching on the headline and summary, shown with each article below. '
               'These are the writers\' opinions, not our calculation. Our own readiness score for the same stock is on the right.</p>'
               '<div class="tw"><table><thead><tr><th>Stock</th><th>Articles</th><th>Buy-leaning</th><th>Caution-leaning</th><th>Our readiness and outlook</th></tr></thead><tbody>%s</tbody></table></div></div>') % (len(fool), rows) if rows else \
        '<div class="panel"><p>None of the latest headlines named a specific stock, so there is nothing to compare yet.</p></div>'
    cards = ""
    for a in (with_t or fool)[:12]:
        sp = {"Buy-leaning": "up", "Caution-leaning": "down"}.get(a["stance"], "none")
        chips = "".join(('<button class="chip" data-sym="%s">%s</button> ' % (e(t), e(t))) if t in by_sym else '<span class="pill none">%s</span> ' % e(t) for t in a["tickers"])
        title = ('<a href="%s" target="_blank" rel="noopener">%s</a>' % (e(a["url"]), e(a["title"]))) if a["url"] else e(a["title"])
        cards += ('<li><div class="meta"><b>The Motley Fool</b><span>%s</span><span class="pill %s">%s</span></div><div style="margin-top:4px"><b>%s</b></div>%s'
                  '<div style="margin-top:6px">%s</div><div class="meta" style="margin-top:6px">Matched words: %s</div></li>') % (
            e(a["date"]), sp, e(a["stance"]), title,
            ('<p class="muted" style="margin-top:4px">&ldquo;%s&rdquo; <span style="font-size:.8rem">Summary from the Motley Fool feed. Read the full article on fool.com.</span></p>' % e(a["summary"])) if a["summary"] else "",
            chips or '<span class="muted">No stock named</span>', e(", ".join(a["matched"]) or "none"))
    return ('<section class="stack"><div><h2>What The Motley Fool is writing about</h2><p class="sub">Headlines and short summaries from The Motley Fool\'s public headlines feed, with a link to each article. '
            'Paid picks (like Stock Advisor) are for members only, so they cannot appear here.</p></div>%s<div class="panel"><h3>Recent articles that name stocks</h3><ul class="calls" style="margin-top:10px">%s</ul></div></section>') % (
        summary, cards or '<li>No articles to show.</li>')


def calibration_section(cal, demo):
    if not cal:
        return ('<section><h2>Can we trust it? Let us check honestly</h2><div class="panel soft"><p>There is not enough price history to replay the signals today.</p></div></section>')
    b = cal["base"]
    rows = '<tr><td><b>Any day (typical)</b></td><td class="n">%d</td><td class="n">%.0f%%</td><td class="n">%s</td><td class="n">%.0f%%</td><td>-</td></tr>' % (
        b["n"], b["event"] * 100, pct(b["mean"]), b["up"] * 100)
    for g in cal["buckets"]:
        if g["n"] == 0:
            rows += '<tr><td>%s</td><td class="n">0</td><td colspan="4" class="muted">Never happened in this history</td></tr>' % e(g["name"])
            continue
        diff = (g["mean"] - b["mean"]) * 100
        if g["n"] < 100:
            v = '<span class="pill none">too few to judge</span>'
        elif abs(diff) < 0.3:
            v = '<span class="pill none">average move about the same as typical</span>'
        elif diff > 0:
            v = '<span class="pill up">average move %+.1f pts better</span>' % diff
        else:
            v = '<span class="pill down">average move %+.1f pts worse</span>' % diff
        rows += '<tr><td>Readiness %s</td><td class="n">%d</td><td class="n">%.0f%%</td><td class="n">%s</td><td class="n">%.0f%%</td><td>%s</td></tr>' % (
            e(g["name"]), g["n"], g["event"] * 100, pct(g["mean"]), g["up"] * 100, v)
    orows = ""
    ab = cal["allbase"]
    for g in cal["outlooks"]:
        if g["n"] == 0:
            continue
        orows += '<tr><td>%s</td><td class="n">%d</td><td class="n">%s</td><td class="n">%.0f%%</td></tr>' % (e(g["name"]), g["n"], pct(g["mean"]), g["up"] * 100)
    orows += '<tr><td><b>Any day (typical)</b></td><td class="n">%d</td><td class="n">%s</td><td class="n">%.0f%%</td></tr>' % (ab["n"], pct(ab["mean"]), ab["up"] * 100)
    return ('<section class="stack"><div><h2>Can we trust it? Let us check honestly</h2><p class="sub">We replayed the same calculator on every past trading day of the stocks scanned today, '
            'then looked at what happened over the next %(h)d trading days. If a score is useful, its rows should beat the typical day by a clear margin.</p></div>'
            '<div class="panel soft"><h3>Breakout readiness, on days when price was still below its 20-day high</h3>'
            '<div class="tw" style="margin-top:10px"><table><thead><tr><th>When the score was</th><th>Days seen</th><th>Closed above the high within %(h)d days</th><th>Average move after %(h)d days</th><th>Went up</th><th>Compared with typical</th></tr></thead><tbody>%(rows)s</tbody></table></div></div>'
            '<div class="panel soft"><h3>Up or down outlook, on all days</h3>'
            '<div class="tw" style="margin-top:10px"><table><thead><tr><th>When the outlook was</th><th>Days seen</th><th>Average move after %(h)d days</th><th>Went up</th></tr></thead><tbody>%(orows)s</tbody></table></div></div>'
            '<p class="muted" style="font-size:.9rem;max-width:80ch">How to read this: a stock close to its high crosses it more easily, so the "closed above the high" column rises with the score almost by arithmetic. '
            'The columns that matter for making money are the average move and the share that went up. Signals on neighboring days overlap, so there are fewer truly separate events than the counts suggest. '
            'The stocks are today\'s S&amp;P 500 members, which makes past results look a little better than they really were. Small differences are often just luck, and past results never promise future ones.%(demo)s</p></section>') % dict(
        h=cal["horizon"], rows=rows, orows=orows, demo=" These numbers come from practice data." if demo else "")


# ---------------------------------------------------------------------- page


def build_site(ctx):
    rows = ctx["rows"]
    cal = ctx["cal"]
    today = ctx["today"]
    by_sym = dict((r["sym"], r) for r in rows)
    inside = sorted([r for r in rows if r["state"] == "inside"], key=lambda r: -r["score"])
    broke = sorted([r for r in rows if r["state"] == "above"], key=lambda r: -(r.get("vr3") or 0))
    celebrate = any(r.get("vr3") and r["vr3"] >= 1.5 for r in broke) or any(r["score"] >= 75 for r in inside)
    featured = ctx["featured"]
    msg = MESSAGES[today.toordinal() % len(MESSAGES)]

    data = []
    for r in rows:
        data.append(dict(s=r["sym"], n=r["name"], p=round(r["last"], 2), c=round(r["score"], 1), st=r["state"],
                         p6=[round(x, 1) for x in r["pts"]], g=round(r["gap"], 4), k=round(r["rank"], 3), t=int(r["trend"]),
                         v=None if r["vr5"] is None else round(r["vr5"], 2), r=round(r["rsi"], 1), h=round(r["hist"], 3),
                         o=r["outlook"][1], ok=r["outlook"][0]))
    data_json = json.dumps(data, separators=(",", ":")).replace("<", "\\u003c")
    if cal:
        b = cal["base"]
        est_js = ("function(s){var B=%s;for(var i=0;i<B.length;i++){if(s>=B[i][0]&&s<B[i][1])return 'In past data, stocks scoring '+B[i][2]+' closed above their 20-day high within %d trading days '+B[i][3]+'%% of the time (a typical day: %.0f%%). Their average move over those %d days was '+B[i][4]+' (a typical day: %s). Being close to a high makes crossing it easier, so the average move is the fairer test.'}return 'There is not enough past data to estimate what usually follows a score like this.'}" % (
            json.dumps([[g["lo"], g["hi"], g["name"], round(g["event"] * 100), pct(g["mean"])] for g in cal["buckets"] if g["n"] >= 50]),
            cal["horizon"], b["event"] * 100, cal["horizon"], pct(b["mean"])))
    else:
        est_js = "function(s){return 'There is not enough past data to estimate what usually follows a score like this.'}"
    names_json = json.dumps([p[0] for p in bc.READINESS_PARTS])
    max_json = json.dumps([p[1] for p in bc.READINESS_PARTS])

    failed = ctx["failed"]
    notes = ""
    if ctx["demo"]:
        notes += '<div class="notice"><b>Practice data.</b> This is a design preview. These prices, names and headlines are generated and are not real.</div>'
    if failed:
        notes += '<div class="notice">%d stock(s) could not be loaded today and were skipped: %s. Nothing is shown for them rather than a guess.</div>' % (
            len(failed), e(", ".join(failed[:12]) + (" and more" if len(failed) > 12 else "")))

    details = "".join(detail_html(f, cal, today, i < 2) for i, f in enumerate(featured))
    first = featured[0]["a"] if featured else None
    lesson = ""
    if first:
        l = first["sigs"][today.toordinal() % len(first["sigs"])]
        lesson = '<section><div class="panel soft lesson">%s<div><h3>Today\'s mini lesson: %s</h3><p style="margin-top:6px">%s</p></div></div></section>' % (
            mascot("happy"), e(l["name"]), e(l["what"]))

    page = ('<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            '<title>Breakout Watch</title>'
            '<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>'
            '<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Fredoka:wght@500;600&family=Nunito:wght@400;600;700&display=swap">'
            '<style>__CSS__</style></head><body data-celebrate="__CEL__">'
            '<header class="hero"><div class="hero-in">__MASCOT__<div class="hero-text"><h1>Breakout Watch</h1><div class="cheer" id="cheer">__MSG__</div>'
            '<div class="asof">Updated __ASOF__. Scanned __N__ stocks automatically. Prices are end-of-day closes.</div></div></div></header>'
            '<div class="wrap">__NOTES__'
            '<section class="stack"><div><h2>Closest to breaking out</h2><p class="sub">Ranked by the breakout readiness calculator below. These stocks are still under their 20-day high, so a breakout has not happened yet. Tap a stock to see the math.</p></div>'
            '<div class="panel">__CAND__</div></section>'
            '<section class="stack"><div><h2>Already broke out</h2><p class="sub">Closed above the highest close of the last 20 days. Heavy volume makes the move more believable.</p></div><div class="panel">__BROKE__</div></section>'
            '__FOOL__'
            '<section id="calc" class="calc stack"><div><h2>Breakout calculator</h2><p class="sub">Type any stock from today\'s scan to see exactly how its 0 to 100 score was calculated. Every point comes from real prices.</p></div>'
            '<div class="panel"><div class="row"><input id="calcIn" type="text" maxlength="10" placeholder="Ticker, like AAPL" aria-label="Ticker symbol" autocomplete="off"><button class="chip" id="calcGo" style="padding:10px 18px;font-size:1rem">Calculate</button></div>'
            '<div id="calcOut" style="margin-top:14px"></div></div></section>'
            '__LESSON__'
            '<section class="stack"><div><h2>Stocks in detail</h2><p class="sub">Charts, every indicator explained, and real analyst rating changes for the most interesting stocks today.</p></div>__DETAILS__</section>'
            '__CAL__'
            '<footer>Indicators describe what price already did. They do not predict the future, and every one of them gives false signals at times. '
            'Use this page to learn and to build a list of stocks to study, then do your own research before putting money anywhere. This is not financial advice. '
            '__SRC__ Prices and analyst changes come from Yahoo Finance through the unofficial yfinance package and can be delayed, limited, or change without notice. '
            'The Motley Fool headlines are their own opinions, shown with a link to the original.</footer>'
            '</div><script>__JS1__</script><script>__JS2__</script></body></html>')
    repl = {
        "__CSS__": CSS, "__CEL__": "1" if celebrate else "0", "__MASCOT__": mascot("excited" if celebrate else "happy"),
        "__MSG__": e(msg), "__ASOF__": e(ctx["now_label"]), "__N__": str(len(rows)), "__NOTES__": notes,
        "__CAND__": candidates_table(inside, cal), "__BROKE__": broke_out_table(broke),
        "__FOOL__": fool_section(ctx["fool"], ctx["fool_note"], by_sym), "__LESSON__": lesson, "__DETAILS__": details,
        "__CAL__": calibration_section(cal, ctx["demo"]), "__SRC__": e(ctx["universe_note"] + "."),
        "__JS1__": JS_COMMON.replace("__MSGS__", json.dumps(MESSAGES)),
        "__JS2__": JS_CALC.replace("__DATA__", data_json).replace("__NAMES__", names_json).replace("__MAX__", max_json).replace("__EST__", est_js),
    }
    for k, v in repl.items():
        page = page.replace(k, v)
    return page


def waiting_html():
    return ('<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            '<title>Breakout Watch</title><link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Fredoka:wght@500;600&family=Nunito:wght@400;700&display=swap">'
            '<style>' + CSS + ' body{display:flex;min-height:100vh;align-items:center;justify-content:center;text-align:center;padding:24px}.box{max-width:460px;display:flex;flex-direction:column;align-items:center;gap:12px}</style></head>'
            '<body><div class="box">' + mascot("happy") + '<h1>Breakout Watch</h1><p>Your first update is on its way. Open the Actions tab in your GitHub project and run "Update site" to fill this page with real prices.</p>'
            '<p class="muted">No numbers are shown until they are real.</p><div class="cheer" id="cheer">Small steps, steady growth.</div></div><script>'
            + JS_COMMON.replace("__MSGS__", json.dumps(MESSAGES)) + '</script></body></html>')
