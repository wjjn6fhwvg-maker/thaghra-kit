#!/usr/bin/env bash
# يثبّت خطوط ريلز الأخبار (JetBrains Mono + Tajawal + Readex Pro) ومتصفح playwright.
set -e
d="$(mktemp -d)"; cd "$d"
git clone --depth 1 --filter=blob:none --sparse https://github.com/google/fonts.git gf
cd gf && git sparse-checkout set ofl/jetbrainsmono ofl/tajawal ofl/readexpro
mkdir -p ~/.fonts
cp ofl/jetbrainsmono/*.ttf ofl/tajawal/*.ttf ofl/readexpro/*.ttf ~/.fonts/ 2>/dev/null || true
fc-cache -f
python3 -m playwright install chromium
echo "fonts + chromium ready"
