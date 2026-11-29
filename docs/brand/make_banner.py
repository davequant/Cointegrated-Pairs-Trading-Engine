"""Generator for the PairTrade README banner (docs/images/pairtrade-banner.png).

Writes ``banner.html`` (an inline-SVG drawing: two cointegrated price paths over their spread,
with the +/-2 sd bands, an entry and an exit, and the wordmark) next to this script. Render it
at 2x with Playwright, for example::

    python docs/brand/make_banner.py
    python -c "from playwright.sync_api import sync_playwright as s; p=s().start(); \
b=p.chromium.launch(); pg=b.new_page(viewport={'width':1600,'height':480}, device_scale_factor=2); \
pg.goto('file://' + __import__('os').path.abspath('docs/brand/banner.html')); pg.wait_for_timeout(800); \
pg.screenshot(path='docs/images/pairtrade-banner.png'); b.close(); p.stop()"
"""
import random
from pathlib import Path

W, H = 1600, 480
X0, X1 = 110, 640
N = 120
rng = random.Random(7)

# common trend plus a mean-reverting spread (AR(1)), with one clear excursion past +2 sd
trend, s, spread = [0.0], 0.0, []
for i in range(N):
    trend.append(trend[-1] + rng.gauss(0.012, 0.05))
    shock = 0.9 if i == 52 else 0.0
    s = 0.86 * s + rng.gauss(0, 0.11) + shock
    spread.append(s)
trend = trend[1:]
sd = (sum(v * v for v in spread) / N) ** 0.5
z = [v / sd for v in spread]
ya = [t + 0.22 + 0.5 * v for t, v in zip(trend, spread)]
yb = [t - 0.22 - 0.5 * v for t, v in zip(trend, spread)]
lo, hi = min(ya + yb), max(ya + yb)


def px(i):
    return X0 + i / (N - 1) * (X1 - X0)


def price_y(v):          # price panel: 70..215
    return 215 - (v - lo) / (hi - lo) * 145


def z_y(v):              # spread panel: centred at 335, 2 sd = 50 px
    return 335 - max(min(v, 3.0), -3.0) * 25


def line(ys, fn):
    return " ".join(f"{px(i):.1f},{fn(v):.1f}" for i, v in enumerate(ys))


entry = next(i for i in range(N) if z[i] > 2)
exit_ = next(i for i in range(entry + 1, N) if z[i] < 0)
svg = []
for gx in range(X0, X1 + 1, 53):
    svg.append(f'<line x1="{gx}" y1="60" x2="{gx}" y2="400" stroke="#1d2a44" stroke-width="1"/>')
svg.append(f'<rect x="{px(entry):.1f}" y="60" width="{px(exit_) - px(entry):.1f}" height="340" fill="#3cc3c9" fill-opacity="0.07"/>')
for lvl, dash in ((2, "6 6"), (-2, "6 6")):
    svg.append(f'<line x1="{X0}" y1="{z_y(lvl):.1f}" x2="{X1}" y2="{z_y(lvl):.1f}" stroke="#f08a70" stroke-opacity="0.55" stroke-width="1.5" stroke-dasharray="{dash}"/>')
svg.append(f'<line x1="{X0}" y1="{z_y(0):.1f}" x2="{X1}" y2="{z_y(0):.1f}" stroke="#4a6496" stroke-width="1.5"/>')
svg.append(f'<polyline points="{line(yb, price_y)}" fill="none" stroke="#6ea2ff" stroke-width="3" stroke-linejoin="round" stroke-linecap="round"/>')
svg.append(f'<polyline points="{line(ya, price_y)}" fill="none" stroke="#3cc3c9" stroke-width="3" stroke-linejoin="round" stroke-linecap="round"/>')
svg.append(f'<polyline points="{line(z, z_y)}" fill="none" stroke="url(#spr)" stroke-width="3.5" stroke-linejoin="round" stroke-linecap="round"/>')
for i, colr in ((entry, "#f08a70"), (exit_, "#3cc3c9")):
    svg.append(f'<line x1="{px(i):.1f}" y1="{price_y(ya[i]):.1f}" x2="{px(i):.1f}" y2="{price_y(yb[i]):.1f}" stroke="{colr}" stroke-width="2" stroke-opacity="0.8"/>')
    svg.append(f'<circle cx="{px(i):.1f}" cy="{z_y(z[i]):.1f}" r="9" fill="#0b1220" stroke="{colr}" stroke-width="3"/>')

html = f'''<!doctype html><html><head><meta charset="utf-8"><style>
html,body{{margin:0;background:#0b1220}}
.wrap{{width:{W}px;height:{H}px;position:relative;overflow:hidden;background:radial-gradient(900px 420px at 26% 45%,#10304a 0%,#0b1220 65%);font-family:"Inter Display","Inter",sans-serif}}
svg{{position:absolute;left:0;top:0}}
.word{{position:absolute;left:720px;top:150px;color:#e8eefc;font-size:136px;letter-spacing:-4px;line-height:1}}
.a{{font-weight:300}} .b{{font-weight:700;background:linear-gradient(90deg,#3cc3c9,#6ea2ff);-webkit-background-clip:text;background-clip:text;color:transparent}}
.rule{{position:absolute;left:728px;top:298px;width:120px;height:3px;background:#3cc3c9;border-radius:2px}}
.tag{{position:absolute;left:728px;top:318px;color:#8fa3c8;font:500 24px "JetBrains Mono",monospace}}
</style></head><body><div class="wrap"><svg width="{W}" height="{H}" viewBox="0 0 {W} {H}">
<defs><linearGradient id="spr" x1="0" x2="1"><stop offset="0" stop-color="#6ea2ff"/><stop offset="1" stop-color="#3cc3c9"/></linearGradient></defs>
{"".join(svg)}</svg>
<div class="word"><span class="a">Pair</span><span class="b">Trade</span></div><div class="rule"></div>
<div class="tag">Cointegrated pairs and statistical arbitrage</div></div></body></html>'''
Path(__file__).with_name("banner.html").write_text(html)
