#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# news_reel.py — ريلز الأخبار اليومية (تصميم ديف كونسول + يعنيلك)
# ملف مستقل تماماً: لا يستورد ولا يعدّل render.py / animate.py القديمة.
# قاعدة مهمة: إذا ما فيه أخبار، ما يطلّع أي ملف (NO_NEWS).
import json, sys, os, html, re, base64
from playwright.sync_api import sync_playwright

def logo_uri():
    p = os.path.join(os.path.dirname(os.path.abspath(__file__)), "logo.png")
    if os.path.exists(p):
        return "data:image/png;base64," + base64.b64encode(open(p, "rb").read()).decode()
    return ""

W, H = 1080, 1920
BG, CHROME, LINE = "#0d1117", "#161b22", "#21262d"
WHITE, GREEN, BLUE, AMBER = "#e6edf3", "#7ee787", "#79c0ff", "#ffa657"
WHY, MUTED, GUT, STATUS = "#f0c38a", "#7d8590", "#484f58", "#1f6feb"

LAT = re.compile(r'[A-Za-z][A-Za-z0-9+&_\-]*(?:[ .][A-Za-z0-9][A-Za-z0-9+&_\-]*)*')
def bidi(t):
    o, i = [], 0
    for m in LAT.finditer(t):
        o.append(html.escape(t[i:m.start()]) + '<span class="lt">' + html.escape(m.group()) + '</span>')
        i = m.end()
    return ''.join(o) + html.escape(t[i:])

MARK = re.compile(r'\*(.+?)\*|_(.+?)_')
def rich(t):
    # *نص* = كهرماني للرقم/المبلغ المهم ، _نص_ = أزرق للمصطلح التقني
    o, i = [], 0
    for m in MARK.finditer(t):
        o.append(bidi(t[i:m.start()]))
        if m.group(1) is not None:
            o.append('<em>' + bidi(m.group(1)) + '</em>')
        else:
            o.append('<u>' + bidi(m.group(2)) + '</u>')
        i = m.end()
    o.append(bidi(t[i:]))
    return ''.join(o)

CSS = f"""
*{{box-sizing:border-box;margin:0;padding:0}}
html,body{{width:{W}px;height:{H}px;background:{BG};overflow:hidden}}
body{{font-family:'Tajawal',sans-serif;color:{WHITE};direction:rtl;display:flex;flex-direction:column}}
.chrome{{flex:none;display:flex;align-items:center;gap:18px;padding:40px 56px;background:{CHROME};border-bottom:3px solid {LINE}}}
.dots{{display:flex;gap:16px}}
.dots i{{width:26px;height:26px;border-radius:50%;display:block}}
.dots i:nth-child(1){{background:#ff5f56}} .dots i:nth-child(2){{background:#ffbd2e}} .dots i:nth-child(3){{background:#27c93f}}
.fname{{font-family:'JetBrains Mono',monospace;font-size:34px;color:{MUTED};margin-inline-start:auto;direction:ltr}}
.fname b{{color:{WHITE};font-weight:500}}
.brandrow{{display:flex;justify-content:flex-start;margin-bottom:30px}}
.wm{{position:relative;font-family:'Readex Pro',sans-serif;font-weight:700;color:#fff;font-size:62px;line-height:1;display:inline-block}}
.wm i{{position:absolute;left:-10px;right:-10px;top:52%;height:5px;background:{BG};transform:rotate(-12deg);border-top:2px solid #a78bfa;border-bottom:2px solid #a78bfa;box-shadow:0 0 16px rgba(167,139,250,.75)}}
.body{{flex:1;display:flex;flex-direction:column;padding:70px 64px 0}}
.h1line{{font-family:'JetBrains Mono',monospace;font-size:46px;margin-bottom:8px}}
.h1line .hash{{color:#d2a8ff}}
.h1line .t{{font-family:'Tajawal';font-weight:900;font-size:96px;color:{WHITE}}}
.meta{{font-family:'JetBrains Mono',monospace;font-size:34px;color:{MUTED};margin-bottom:62px;direction:ltr;text-align:right}}
.meta em{{color:{BLUE};font-style:normal}}
.news{{flex:1;display:flex;flex-direction:column;justify-content:center;gap:52px}}
.row{{display:flex;gap:26px}}
.ln{{font-family:'JetBrains Mono',monospace;color:{GUT};font-size:38px;flex:none;padding-top:12px;direction:ltr}}
.tx{{flex:1}}
.hl{{color:{WHITE};font-weight:700;font-size:50px;line-height:1.4}}
.ex{{color:#9ba4b0;font-weight:400;font-size:38px;line-height:1.5;margin-top:16px}}
.ex em{{font-style:normal;color:{AMBER};font-weight:700}}
.ex u{{text-decoration:none;color:{BLUE}}}
.hl em{{font-style:normal;color:{AMBER};font-weight:700}}
.hl u{{text-decoration:none;color:{BLUE}}}
.why{{font-size:40px;color:{WHY};line-height:1.45;margin-top:16px}}
.why b{{color:{AMBER};font-weight:800;font-family:'Tajawal',sans-serif;font-size:40px;margin-inline-end:14px}}
.src{{display:block;font-family:'JetBrains Mono';font-size:30px;color:#6e7681;margin-top:12px;direction:ltr;text-align:right}}
.lt{{direction:ltr;unicode-bidi:isolate;white-space:nowrap}}
.status{{flex:none;display:flex;justify-content:space-between;align-items:center;padding:28px 46px;background:{STATUS};color:#fff;font-family:'JetBrains Mono';font-size:34px}}
.status b{{font-weight:700}}
.hand{{display:flex;align-items:center;gap:14px}}
.hand img{{width:40px;height:40px;border-radius:9px;display:block}}
"""

ANIM_CSS = """
@keyframes rise{from{opacity:0;transform:translateY(46px)}to{opacity:1;transform:translateY(0)}}
@keyframes fadein{from{opacity:0}to{opacity:1}}
.brandrow{animation:fadein .7s ease-out both}
.h1line{animation:fadein .7s ease-out both;animation-delay:.15s}
.meta{animation:fadein .7s ease-out both;animation-delay:.3s}
.row.an{opacity:0;animation:rise .6s ease-out forwards}
"""
REVEALS = [1.0, 4.6, 8.2]

def reel_html(items, date, logo="", animate=False):
    ico = f'<img class="ico" src="{logo}">' if logo else ""
    hand_ico = f'<img src="{logo}">' if logo else ""
    rows = []
    for i, it in enumerate(items, 1):
        ex = f'<div class="ex">{rich(str(it.get("explain","")))}</div>' if it.get("explain") else ""
        src = f'<span class="src">// {html.escape(str(it.get("source","")))}</span>' if it.get("source") else ""
        d = REVEALS[i-1] if i-1 < len(REVEALS) else 1.0 + (i-1)*3.6
        cls = "row an" if animate else "row"
        style = f' style="animation-delay:{d}s"' if animate else ""
        rows.append(f'<div class="{cls}"{style}><span class="ln">{i:02d}</span><div class="tx">'
                    f'<div class="hl">{rich(str(it.get("title","")))}</div>{ex}{src}</div></div>')
    extra = ANIM_CSS if animate else ""
    return f"""<!doctype html><html lang="ar"><head><meta charset="utf-8"><style>{CSS}{extra}</style></head><body>
<div class="chrome"><span class="dots"><i></i><i></i><i></i></span><span class="fname"><b>news.md</b></span></div>
<div class="body">
<div class="brandrow"><span class="wm">ثغرة<i></i></span></div>
<div class="h1line"><span class="hash">#</span> <span class="t">أخبار اليوم</span></div>
<div class="meta">updated: <em>{html.escape(date)}</em> · cybersecurity</div>
<div class="news">{''.join(rows)}</div>
</div>
<div class="status"><span class="hand">{hand_ico}<span class="lt">@thaghra_ar</span></span><span><b>AR</b> · تابعنا للمزيد</span></div>
</body></html>"""

def main(src, out):
    post = json.load(open(src, encoding="utf-8"))
    items = (post.get("items") or [])[:3]   # أهم 3 فقط
    if not items:
        print("NO_NEWS")   # ما فيه خبر يومي → ما يتسوّى ريلز
        return
    os.makedirs(out, exist_ok=True)
    slug = post.get("slug", "news_reel")
    path = os.path.join(out, f"{slug}.png")
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={"width": W, "height": H})
        pg.set_content(reel_html(items, post.get("date", ""), logo_uri()))
        pg.evaluate("document.fonts.ready")
        pg.wait_for_timeout(200)
        pg.screenshot(path=path)
        b.close()
    print(path)

if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
