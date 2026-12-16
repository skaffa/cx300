#!/usr/bin/env python3
"""Hardware verification for the cx300 library.

Walks you through a series of checks on a real CX300. Some run automatically,
others ask you to do something and/or type what you saw. Everything (including
raw USB reports) is written to cx300_verify.txt - paste that file back.

Run from the repository root:
    uv run --with . python tools/verify.py
Skip a question by pressing Enter. Ctrl+C aborts (results so far are still saved).
"""
from __future__ import annotations

import fcntl
import os
import select
import sys
import threading
import time

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from cx300 import CX300, find_devices  # noqa: E402
from cx300 import protocol as P  # noqa: E402

OUT = []


def log(line: str = "") -> None:
    print(line)
    OUT.append(line)


def ask(prompt: str) -> str:
    ans = input(f"  ? {prompt} ").strip()
    OUT.append(f"  ? {prompt} -> {ans or '(skipped)'}")
    return ans


def ioc(nr: int, length: int) -> int:
    return (3 << 30) | (length << 16) | (ord("H") << 8) | nr


def hx(b: bytes) -> str:
    return " ".join(f"{x:02X}" for x in b)


class Raw:
    """Minimal raw access, independent of the library, for recording reports."""

    def __init__(self) -> None:
        devs = find_devices()
        if not devs:
            raise SystemExit("No CX300 found.")
        self.path = devs[0]
        self.fd = os.open(self.path, os.O_RDWR | os.O_NONBLOCK)
        self.last_hb = 0.0
        self.heartbeat()

    def heartbeat(self) -> None:
        fcntl.ioctl(self.fd, ioc(0x06, len(P.HEARTBEAT)), P.HEARTBEAT)
        self.last_hb = time.time()

    def write(self, data: bytes) -> None:
        os.write(self.fd, bytes(data))

    def drain(self) -> None:
        while select.select([self.fd], [], [], 0)[0]:
            try:
                os.read(self.fd, 64)
            except BlockingIOError:
                return

    def record(self, seconds: float) -> list[bytes]:
        """Collect reports for `seconds`, keeping the heartbeat alive."""
        out = []
        end = time.time() + seconds
        while time.time() < end:
            if time.time() - self.last_hb > 10:
                self.heartbeat()
            r, _, _ = select.select([self.fd], [], [], min(0.2, max(0, end - time.time())))
            if r:
                try:
                    out.append(os.read(self.fd, 64))
                except BlockingIOError:
                    pass
        return out

    def get_input(self, rid: int = 0x01, length: int = 8) -> bytes | str:
        """HIDIOCGINPUT: ask the phone for its current input report (Linux >= 5.11)."""
        buf = bytearray([rid] + [0] * (length - 1))
        try:
            fcntl.ioctl(self.fd, ioc(0x0A, length), buf, True)
            return bytes(buf)
        except OSError as e:
            return f"error: {e}"

    def get_feature(self, rid: int, length: int) -> bytes | str:
        buf = bytearray([rid] + [0] * (length - 1))
        try:
            fcntl.ioctl(self.fd, ioc(0x07, length), buf, True)
            return bytes(buf)
        except OSError as e:
            return f"error: {e}"

    def close(self) -> None:
        os.close(self.fd)


def parse(reports: list[bytes]) -> list[str]:
    p = P.ReportParser()
    names = []
    for r in reports:
        names += [e.name for e in p.feed(r)]
    return names


def step_scenario(raw: Raw, title: str, actions: list[str], seconds: float = 4.0) -> None:
    log(f"\n## {title}")
    for i, act in enumerate(actions, 1):
        raw.drain()
        input(f"\n  STEP {i}: {act.upper()}\n  Press Enter first, then do that. You have {seconds:.0f} seconds. ")
        reps = raw.record(seconds)
        log(f"  {i}. {act}")
        for r in reps:
            log(f"       {hx(r)}")
        if not reps:
            log("       (no reports)")


def main() -> None:
    log("# cx300 hardware verification")
    log(f"time: {time.strftime('%Y-%m-%d %H:%M')}  python: {sys.version.split()[0]}")

    # ---------- 1. identity (automatic) ----------
    log("\n## 1. Device identity (automatic)")
    devs = find_devices()
    log(f"  hidraw devices: {devs}")
    for d in devs:
        sysdir = f"/sys/class/hidraw/{os.path.basename(d)}/device"
        try:
            ue = dict(l.split("=", 1) for l in open(f"{sysdir}/uevent").read().split() if "=" in l)
            log(f"  {d}: HID_ID={ue.get('HID_ID')} NAME={ue.get('HID_NAME')}")
        except OSError as e:
            log(f"  {d}: {e}")
        usb = os.path.realpath(sysdir)
        for _ in range(4):
            usb = os.path.dirname(usb)
            if os.path.exists(f"{usb}/bcdDevice"):
                for f in ("idVendor", "idProduct", "bcdDevice", "manufacturer", "product"):
                    try:
                        log(f"    usb {f}: {open(f'{usb}/{f}').read().strip()}")
                    except OSError:
                        pass
                break

    raw = Raw()
    log(f"  using {raw.path}")
    for rid, ln in [(0x17, 5), (0x11, 5), (0x12, 5), (0x04, 8)]:
        v = raw.get_feature(rid, ln)
        log(f"  feature {rid:02X}: {hx(v) if isinstance(v, bytes) else v}")

    try:
        input("\nPut the handset ON the hook, mute OFF, Speaker/Headset LEDs off. Enter to start... ")

        # ---------- 2. current state query (startup problem) ----------
        log("\n## 2. Can we read the current state? (startup with handset lifted)")
        v = raw.get_input()
        log(f"  on hook   GET_INPUT: {hx(v) if isinstance(v, bytes) else v}")
        input("  Now LIFT the handset and keep it in your hand. Enter... ")
        raw.drain()
        v = raw.get_input()
        log(f"  off hook  GET_INPUT: {hx(v) if isinstance(v, bytes) else v}")
        input("  Put the handset back ON the hook. Enter... ")
        raw.drain()
        v = raw.get_input()
        log(f"  on hook   GET_INPUT: {hx(v) if isinstance(v, bytes) else v}")

        # ---------- 3. speaker/headset while off hook ----------
        step_scenario(raw, "3. Speaker while the handset is lifted", [
            "LIFT the handset",
            "press SPEAKER (handset stays in your hand)",
            "press SPEAKER again",
            "put the handset back ON the hook",
        ])
        ask("Where did sound/the LED go at each step (e.g. 'speaker LED on at 2, off at 3')?")

        step_scenario(raw, "4. Headset while the handset is lifted", [
            "LIFT the handset",
            "press HEADSET",
            "press HEADSET again",
            "put the handset back ON the hook",
        ])

        step_scenario(raw, "5. Speaker only (handset stays on the hook)", [
            "press SPEAKER (turn speakerphone on)",
            "press SPEAKER again (off)",
            "press SPEAKER, then LIFT the handset",
            "put the handset back ON the hook",
        ])

        step_scenario(raw, "6. Mute while on the hook and off the hook", [
            "press MUTE (handset on the hook)",
            "press MUTE again",
            "LIFT the handset and press MUTE",
            "press MUTE again and put the handset back",
        ])

        # ---------- 7. display ----------
        log("\n## 7. Display")
        raw.write(bytes([0x13, 0x15]))
        for pkt in P.text_packets(0, "1234567890123456789012345678901234567890"):
            raw.write(pkt)
        for pkt in P.text_packets(1, "abcdefghijklmnopqrstuvwxyz0123456789"):
            raw.write(pkt)
        ask("Top line: what is the LAST digit you can see (counting 1234567890 repeats)?")
        ask("Bottom line: what is the LAST character you can see?")
        for text in ["é ë ç ñ ü ß €", "█ ▓ ▒ ░ ▌", "▁▂▃▄▅▆▇█", "← → ↑ ↓ ● ○ ■"]:
            for pkt in P.text_packets(0, text):
                raw.write(pkt)
            for pkt in P.text_packets(1, " "):
                raw.write(pkt)
            ask(f"Shown '{text}': which ones look right? (all / none / list)")

        # ---------- 8. off-hook LED ----------
        log("\n## 8. Off-hook / speaker LED command (02 01)")
        raw.write(bytes([0x02, 0x01]))
        time.sleep(0.5)
        ask("After sending 02 01: did any LED or the display change? Which?")
        raw.write(bytes([0x02, 0x00]))
        time.sleep(0.5)
        ask("After sending 02 00: did it go back?")

        # ---------- 9. presence colors ----------
        log("\n## 9. Presence LED colors")
        for name in ["green", "red", "red_yellow", "yellow", "off"]:
            raw.write(bytes([0x16, P.PRESENCE[name]]))
            time.sleep(0.4)
            ask(f"Sent '{name}': what color is the round LED?")

        raw.close()

        # ---------- 10. library: heartbeat threads (automatic) ----------
        log("\n## 10. Library: reconnect leaves no extra heartbeat threads (automatic)")
        before = threading.active_count()
        ph = CX300(heartbeat_interval=0.2)
        for _ in range(3):
            ph.open()
            time.sleep(0.5)
            ph.close()
            time.sleep(0.1)
        time.sleep(0.6)
        after = threading.active_count()
        log(f"  threads before: {before}, after 3x open/close: {after}"
            f"  -> {'OK' if after <= before else 'LEAK'}")

        # ---------- 11. library: parser on recorded data (automatic) ----------
        log("\n## 11. Library: unplug / replug")
        input("  UNPLUG the USB cable, wait 3 s, plug it back in, wait for the display. Enter... ")
        t0 = time.time()
        while not find_devices() and time.time() - t0 < 15:
            time.sleep(0.5)
        log(f"  after replug: {find_devices() or 'NOT FOUND'}")
        try:
            with CX300() as ph:
                ph.display("verify", "done")
                log("  open + display after replug: OK")
                ask("Does the display say 'verify / done'?")
        except Exception as e:  # noqa: BLE001
            log(f"  open after replug failed: {e}")

    except KeyboardInterrupt:
        log("\n(aborted)")
    finally:
        with open("cx300_verify.txt", "w") as f:
            f.write("\n".join(OUT) + "\n")
        print("\nSaved to cx300_verify.txt - paste its contents to Claude.")


if __name__ == "__main__":
    main()
