"""Generator for the PairTrade README banner (docs/images/pairtrade-banner.png).

Writes ``banner.html`` next to this script: an inline-SVG drawing of two cointegrated prices
tied together like a walker and a dog on a leash (they wander, but never far apart), with the
wordmark. Render it at 2x with Playwright, for example::

    python docs/brand/make_banner.py
    python -c "from playwright.sync_api import sync_playwright as s; p=s().start(); \
b=p.chromium.launch(); pg=b.new_page(viewport={'width':1600,'height':480}, device_scale_factor=2); \
pg.goto('file://' + __import__('os').path.abspath('docs/brand/banner.html')); pg.wait_for_timeout(800); \
pg.screenshot(path='docs/images/pairtrade-banner.png'); b.close(); p.stop()"
"""
import math
from pathlib import Path

W, H = 1600, 480
X0, X1 = 130, 650
N = 200
BLUE, TEAL, BG = "#6ea2ff", "#3cc3c9", "#0b1220"


def trend(t):            # shared upward drift, in screen y
    return 300 - 120 * t


def wander(t):
    return 22 * math.sin(2 * math.pi * 1.3 * t + 0.4) + 14 * math.sin(2 * math.pi * 3.1 * t)


def path(f):
    return [(X0 + i / (N - 1) * (X1 - X0), f(i / (N - 1))) for i in range(N)]


a = path(lambda t: trend(t) - 45 + wander(t))
b = path(lambda t: trend(t) + 45 - 0.6 * wander(t) + 18 * math.sin(2 * math.pi * 2.0 * t))


def poly(p, stroke):
    pts = " ".join(f"{x:.1f},{y:.1f}" for x, y in p)
    return (f'<polyline points="{pts}" fill="none" stroke="{stroke}" stroke-width="4.5" '
            'stroke-linecap="round" stroke-linejoin="round"/>')


def dot(x, y, c):
    return f'<circle cx="{x:.1f}" cy="{y:.1f}" r="6.5" fill="{BG}" stroke="{c}" stroke-width="3"/>'


ties = range(10, N, 22)
svg = [f'<line x1="{a[i][0]:.1f}" y1="{a[i][1]:.1f}" x2="{b[i][0]:.1f}" y2="{b[i][1]:.1f}" '
       'stroke="#4a6496" stroke-width="1.6" stroke-dasharray="3 5"/>' for i in ties]
svg += [poly(a, TEAL), poly(b, BLUE)]
svg += [dot(*a[i], TEAL) + dot(*b[i], BLUE) for i in ties]

html = f'''<!doctype html><html><head><meta charset="utf-8"><style>
html,body{{margin:0;background:{BG}}}
.wrap{{width:{W}px;height:{H}px;position:relative;overflow:hidden;background:radial-gradient(900px 420px at 26% 45%,#10304a 0%,{BG} 65%);font-family:"Inter Display","Inter",sans-serif}}
svg{{position:absolute;left:0;top:0}}
.word{{position:absolute;left:720px;top:150px;color:#e8eefc;font-size:136px;letter-spacing:-4px;line-height:1}}
.a{{font-weight:300}} .b{{font-weight:700;background:linear-gradient(90deg,{TEAL},{BLUE});-webkit-background-clip:text;background-clip:text;color:transparent}}
.rule{{position:absolute;left:728px;top:298px;width:120px;height:3px;background:{TEAL};border-radius:2px}}
.tag{{position:absolute;left:728px;top:318px;color:#8fa3c8;font:500 24px "JetBrains Mono",monospace}}
</style></head><body><div class="wrap"><svg width="{W}" height="{H}" viewBox="0 0 {W} {H}">
{"".join(svg)}</svg>
<div class="word"><span class="a">Pair</span><span class="b">Trade</span></div><div class="rule"></div>
<div class="tag">Cointegrated pairs and statistical arbitrage</div></div></body></html>'''
Path(__file__).with_name("banner.html").write_text(html)
