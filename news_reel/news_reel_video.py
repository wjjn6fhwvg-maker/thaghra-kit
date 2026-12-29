#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# news_reel_video.py — نسخة الفيديو المتحركة (صامتة) لريلز الأخبار.
# ملف مستقل: يستورد من news_reel فقط، ولا يمس القديم. قاعدة: ما فيه أخبار = ما فيه فيديو.
import json, sys, os, glob, subprocess
from playwright.sync_api import sync_playwright
import news_reel as nr

DURATION_MS = 13000   # طول الريلز (3 أخبار × ~3.5 ثانية + مقدمة/نهاية)

def main(src, out):
    post = json.load(open(src, encoding="utf-8"))
    items = (post.get("items") or [])[:3]
    if not items:
        print("NO_NEWS")
        return
    os.makedirs(out, exist_ok=True)
    slug = post.get("slug", "news_reel")
    html = nr.reel_html(items, post.get("date", ""), nr.logo_uri(), animate=True)
    tmp = os.path.join(out, "_rec")
    os.makedirs(tmp, exist_ok=True)
    with sync_playwright() as p:
        b = p.chromium.launch(args=["--disable-gpu"])
        ctx = b.new_context(viewport={"width": nr.W, "height": nr.H},
                            record_video_dir=tmp,
                            record_video_size={"width": nr.W, "height": nr.H})
        pg = ctx.new_page()
        pg.set_content(html)
        pg.evaluate("document.fonts.ready")
        pg.wait_for_timeout(DURATION_MS)
        pg.close()
        ctx.close()
        b.close()
    webm = sorted(glob.glob(os.path.join(tmp, "*.webm")))[-1]
    mp4 = os.path.join(out, f"{slug}.mp4")
    subprocess.run(["ffmpeg", "-y", "-i", webm, "-r", "30",
                    "-vf", "scale=1080:1920,format=yuv420p", "-c:v", "libx264",
                    "-pix_fmt", "yuv420p", "-movflags", "+faststart", mp4],
                   check=True, capture_output=True)
    for f in glob.glob(os.path.join(tmp, "*")):
        os.remove(f)
    os.rmdir(tmp)
    print(mp4)

if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
