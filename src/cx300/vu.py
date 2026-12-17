"""Live audio level meter on the display.

The phone doesn't report how loud you talk; the level is measured on the computer from
the audio itself, with `parec`: the microphone stream (cx300_in) for your voice, and the
monitor of the phone's speaker (cx300_uit.monitor) for the other side.

Top line: your voice, bottom line: the other side. Each line shows a scrolling history made
of the block characters the display can draw (▁▂▃▅▆▇; ▄ and █ show as a box on this phone),
then the level in dBFS. The graph comes first and silence is drawn as ▁, so the proportional
font doesn't shift it around; the number is the loudest moment of the last 0.4 s, updated a
few times per second so the slow LCD can keep up. While the daemon has the phone muted
(handset down) the microphone reads as silence.

    cx300 vu                 history (scrolling)
    cx300 vu --bar           a bar that grows with the level
"""
from __future__ import annotations

import array
import math
import subprocess
import sys
import threading
import time

from . import audio
from .device import CX300

RATE = 16000          # the phone's own sample rate
FPS = 10
FLOOR_DB = -60.0      # treated as silence
LEVELS = "▁▂▃▅▆▇"    # only glyphs the CX300 font has (all the same width)
WIDTH = 18            # characters of history per line
NUMBER_EVERY = 4      # frames between updates of the dB number


class Meter:
    """Reads one pactl source with parec and keeps the latest level in dBFS."""

    def __init__(self, device: str | None):
        self.db = FLOOR_DB
        self.proc = None
        if device:
            self.proc = subprocess.Popen(
                ["parec", f"--device={device}", "--format=s16le", f"--rate={RATE}",
                 "--channels=1", "--latency-msec=50"],
                stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
            threading.Thread(target=self._loop, daemon=True).start()

    def _loop(self) -> None:
        n = RATE // FPS * 2
        while self.proc and self.proc.poll() is None:
            data = self.proc.stdout.read(n)
            if not data:
                break
            a = array.array("h", data[: len(data) // 2 * 2])
            if not a:
                continue
            rms = math.sqrt(sum(x * x for x in a) / len(a))
            self.db = max(FLOOR_DB, 20 * math.log10(rms / 32768)) if rms > 0 else FLOOR_DB

    def stop(self) -> None:
        if self.proc:
            self.proc.terminate()


def level_char(db: float) -> str:
    frac = (db - FLOOR_DB) / -FLOOR_DB
    return LEVELS[min(len(LEVELS) - 1, max(0, round(frac * (len(LEVELS) - 1))))]


def line(db: float, shown_db: float, history: list[str], bar: bool) -> str:
    value = "--" if shown_db <= FLOOR_DB else f"{shown_db:.0f}"
    if bar:
        n = round((db - FLOOR_DB) / -FLOOR_DB * WIDTH)
        body = "▇" * max(1, min(WIDTH, n)) + "▁" * (WIDTH - max(1, min(WIDTH, n)))
    else:
        body = "".join(history)
    return f"{body}  {value} dB"


def main(argv: list[str] | None = None) -> None:
    argv = sys.argv[1:] if argv is None else argv
    bar = "--bar" in argv
    src, sink = audio.ensure(True)
    if not src:
        print("CX300 microphone not found in the sound server.")
        return
    me, them = Meter(src), Meter(f"{sink}.monitor" if sink else None)
    hist_me, hist_them = ["▁"] * WIDTH, ["▁"] * WIDTH
    peak_me = peak_them = shown_me = shown_them = FLOOR_DB
    frame = 0
    print("Top line: your voice (microphone). Bottom line: the other side. Ctrl+C stops.")
    try:
        with CX300() as phone:
            last = None
            while True:
                t = time.monotonic()
                hist_me = hist_me[1:] + [level_char(me.db)]
                hist_them = hist_them[1:] + [level_char(them.db)]
                peak_me, peak_them = max(peak_me, me.db), max(peak_them, them.db)
                frame += 1
                if frame % NUMBER_EVERY == 0:
                    shown_me, shown_them = peak_me, peak_them
                    peak_me = peak_them = FLOOR_DB
                top = line(me.db, shown_me, hist_me, bar)
                bottom = line(them.db, shown_them, hist_them, bar)
                if (top, bottom) != last:
                    phone.display(top, bottom)
                    last = (top, bottom)
                time.sleep(max(0.0, 1 / FPS - (time.monotonic() - t)))
    except KeyboardInterrupt:
        pass
    finally:
        me.stop()
        them.stop()
        try:
            with CX300() as phone:
                phone.clear()
        except Exception:  # noqa: BLE001
            pass


if __name__ == "__main__":
    main()
