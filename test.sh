#!/usr/bin/env bash
# One-shot hardware test: get/update the repo, run the verification, show the result.
systemctl --user stop cx300d 2>/dev/null
if [ -d ~/cx300/.git ]; then git -C ~/cx300 pull -q; else git clone -q https://github.com/skaffa/cx300 ~/cx300; fi
cd ~/cx300 || exit 1
uv run --with . python tools/verify.py < /dev/tty
systemctl --user start cx300d 2>/dev/null
echo
echo "===== COPY EVERYTHING BELOW TO CLAUDE ====="
cat ~/cx300/cx300_verify.txt
