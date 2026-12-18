"""Show the unknown bits of report 0x16 byte 2 one at a time, each for 6 s, with "TEST n" on
the display so you can write down what the phone shows for each number.

Runs next to cx300d (it only writes display and LED reports, which are harmless) and puts the
daemon's lights, display and mute back afterwards through the panel API.

    uv run --with . python tools/display_icons.py
"""
import json
import time
import urllib.request
from pathlib import Path

from cx300 import CX300
from cx300 import protocol as P

TESTS = [
    (1, 0x01, "byte 2 bit 0 (FF1A)"),
    (2, 0x04, "byte 2 bit 2 (FF1F)"),
    (3, 0x08, "byte 2 bit 3 (FF20)"),
    (4, 0x0D, "bits 0, 2 and 3 together"),
    (5, 0x20, "microphone field = 2 (never tried)"),
    (6, 0x00, "nothing (to compare)"),
]
TOKEN = Path("~/.config/cx300/panel.token").expanduser()


def api(body=None):
    port, tok = TOKEN.read_text().split()[:2]
    req = urllib.request.Request(f"http://127.0.0.1:{port}/api/" + ("action" if body else "state"),
                                 data=json.dumps(body).encode() if body else None,
                                 headers={"X-CX300-Token": tok, "Content-Type": "application/json"})
    return json.load(urllib.request.urlopen(req, timeout=3))


def main() -> None:
    state = api()
    presence = P.PRESENCE.get(state.get("presence", "off"), 0)
    muted = state.get("muted", False)
    with CX300(heartbeat=False) as phone:
        for n, bits, what in TESTS:
            phone.display(f"TEST {n}", what[:24])
            print(f"TEST {n}: {what}", flush=True)
            end = time.monotonic() + 6
            while time.monotonic() < end:               # resend: some icons may need it
                phone.write(bytes([0x16, presence, bits]))
                time.sleep(1)
        phone.write(bytes([0x16, presence, 0x00]))
    api({"action": "presence", "name": state.get("presence", "off")})   # the daemon's lights again
    api({"action": "mute", "on": muted})
    api({"action": "restore_display"})
    print("done, put back: presence", state.get("presence"), "muted", muted)


if __name__ == "__main__":
    main()
