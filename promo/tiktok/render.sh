#!/bin/zsh
# Render each slide of slides.html to a 1080x1920 PNG with headless Chrome.
cd "$(dirname "$0")"
CHROME="/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
mkdir -p out
for n in {1..13}; do
  "$CHROME" --headless=new --disable-gpu --hide-scrollbars --force-device-scale-factor=1 \
    --allow-file-access-from-files --virtual-time-budget=3000 \
    --window-size=1080,1920 --screenshot="out/$(printf %02d $n).png" \
    "file://$PWD/slides.html#$n" >/dev/null 2>&1
done
ls out
