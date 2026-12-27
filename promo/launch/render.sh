#!/bin/zsh
# Render cards.html to 1080x1440 PNGs with headless Chrome.
cd "$(dirname "$0")"
CHROME="/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
mkdir -p cards
for n in {1..7}; do
  "$CHROME" --headless=new --disable-gpu --hide-scrollbars --force-device-scale-factor=1 \
    --allow-file-access-from-files --virtual-time-budget=3000 \
    --window-size=1080,1440 --screenshot="cards/$(printf %02d $n).png" \
    "file://$PWD/cards.html#$n" >/dev/null 2>&1
done
ls cards
