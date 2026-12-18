"""Dump the phone's internal log (feature report 0x03) raw, to decode it.

Read-only: only report 0x03 is read. Writes to the phone are the normal heartbeat and,
in part B, set_call (speakerphone on/off) like the library does.

  A. 30 pages in a row, nothing else: how does the read cursor move, does it wrap?
  B. Things that might be logged, each followed by 12 pages: the microphone stream
     opened and closed, audio played, the speakerphone switched on and off.

  uv run --with . python tools/log_dump.py            A and B (about 1.5 minutes)
  uv run --with . python tools/log_dump.py --only-read  only 30 pages (use right after
                                                        re-plugging the phone)
Run with the daemon stopped. Results go to notes/log_dump.txt (or notes/log_dump_replug.txt).
"""
import subprocess
import sys
import time
from pathlib import Path

from cx300 import CX300, CX300Error, audio

OUT: Path = Path("notes/log_dump.txt")


def log(s: str = "") -> None:
    print(s)
    with OUT.open("a") as f:                # written line by line: survives a crash
        f.write(s + "\n")


def pages(phone: CX300, n: int, label: str) -> None:
    log(f"### {label}")
    errors = 0
    for i in range(n):
        t = time.monotonic()
        try:
            r = phone.get_feature(0x03)
            log(f"{i:02d} {r.hex(' ')}")
            errors = 0
        except CX300Error as e:
            log(f"{i:02d} FOUT na {time.monotonic() - t:.2f} s: {e}")
            errors += 1
            if errors >= 3:
                log("   (3 fouten achter elkaar, door naar de volgende stap)")
                return
            time.sleep(0.5)


def main() -> None:
    global OUT
    only_read = "--only-read" in sys.argv
    Path("notes").mkdir(exist_ok=True)
    OUT = Path("notes/log_dump_replug.txt" if only_read else "notes/log_dump.txt")
    OUT.write_text("")
    with CX300() as phone:
        time.sleep(1)
        try:
            log(f"# uptime {phone.uptime():.1f} s")
        except CX300Error as e:
            log(f"# uptime: {e}")
        pages(phone, 30, "A. 30 pagina's achter elkaar")
        if not only_read:
            src, sink = audio.ensure(True)
            print("\nB. Niets aanraken, dit gaat vanzelf (ongeveer een minuut).")
            if src:
                rec = subprocess.Popen(["parec", f"--device={src}"],
                                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                time.sleep(3)
                rec.terminate()
                time.sleep(7)
                pages(phone, 12, "B1. na microfoon open (3 s) en dicht")
            if sink:
                play = subprocess.Popen(["paplay", f"--device={sink}", "/dev/zero", "--raw",
                                         "--format=s16le", "--rate=48000", "--channels=1"],
                                        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                time.sleep(3)
                play.terminate()
                time.sleep(7)
                pages(phone, 12, "B2. na stilte afspelen (3 s) en stoppen")
            phone.set_call(True)
            time.sleep(2)
            phone.set_call(False)
            time.sleep(2)
            pages(phone, 12, "B3. na luidspreker aan en uit")
    print(f"\nOpgeslagen in {OUT}")


if __name__ == "__main__":
    main()
