"""The last unknowns from the HID report descriptor.

Input report 1, per the descriptor:
  byte 1  bit 0 hook, 1 flash/hold, 2 redial, 3 SPEED DIAL (never seen), 4 mute,
          5 programmable button 1 (= Delete), 6 VENDOR ff1e (never seen)
  byte 2  keypad 1-13: 13 = "key A" (never seen)
  byte 3  bit 1 host mode, bit 0 VENDOR 0x60 (unknown: was 1 before audio played, 0 after)
Output report 0x16 byte 2: bits 0, 2 and 3 unclear (speaker icon / "Sign in"?).
Output report 0x13 bit 1: probably "clear display".

  A. Long presses and button combinations: watches for the never-seen input bits.
  B. Plays and records audio: does byte 3 bit 0 follow the audio stream?
  C. Report 0x16 bits 0, 2, 3, one at a time with time to look.
  D. Report 0x13 bit 1.

Run with the daemon stopped:  uv run --with . python tools/leftovers.py
Prompts are in Dutch. Results go to notes/leftovers.txt.
"""
import os
import select
import subprocess
import time
from pathlib import Path

from cx300 import CX300, audio

LOG: list[str] = []


def log(s: str = "") -> None:
    print(s)
    LOG.append(s)


def ask(q: str) -> str:
    a = input(f"    {q} ").strip()
    if a == "q":
        raise KeyboardInterrupt
    LOG.append(f"    {q} -> {a or '-'}")
    return a


def unknown_bits(r: bytes) -> list[str]:
    found = []
    if len(r) >= 4 and r[0] == 0x01:
        if r[1] & 0x08:
            found.append("SPEED DIAL (byte1 0x08)")
        if r[1] & 0x40:
            found.append("VENDOR ff1e (byte1 0x40)")
        if r[2] & 0x0F == 0x0D:
            found.append("KEY A (byte2 0x0D)")
        if r[2] & 0xF0 or r[3] & 0xFC or r[1] & 0x80:
            found.append("bits die volgens de descriptor leeg horen te zijn")
    return found


def watch(phone: CX300, seconds: float) -> list[bytes]:
    fd = phone._require()
    end = time.monotonic() + seconds
    reports = []
    while (left := end - time.monotonic()) > 0:
        ready, _, _ = select.select([fd], [], [], left)
        if ready:
            reports.append(os.read(fd, 64))
    return reports


def byte3(phone: CX300) -> str:
    r = phone.get_input_report()
    return f"0x{r[3]:02X}" if r else "?"


def main() -> None:
    print("Typ kort wat je ziet, of Enter. q = stoppen.\n")
    src, sink = audio.ensure(True)
    audio.set_mute(src, sink, False, False)
    with CX300() as phone:
        time.sleep(1)
        try:
            # ---------- A ----------
            log("## A. Lang indrukken en combinaties (ik luister steeds 6 seconden)")
            actions = ["Houd de 1 drie seconden ingedrukt", "Houd de 0 drie seconden ingedrukt",
                       "Houd * drie seconden ingedrukt", "Houd # drie seconden ingedrukt",
                       "Houd Redial drie seconden ingedrukt", "Houd Delete drie seconden ingedrukt",
                       "Houd de Hold-knop drie seconden ingedrukt", "Houd Mute drie seconden ingedrukt",
                       "Houd volume omhoog drie seconden ingedrukt",
                       "Druk luidspreker en headset tegelijk in",
                       "Druk * en # tegelijk in", "Druk 1 en 3 tegelijk in",
                       "Pak de hoorn op, druk een paar cijfers, leg hem neer"]
            for a in actions:
                input(f"  {a}: druk op Enter en doe het dan meteen.")
                reports = watch(phone, 6)
                distinct = list(dict.fromkeys(r.hex(" ") for r in reports))
                odd = sorted({u for r in reports for u in unknown_bits(r)})
                log(f"  {a}: {len(reports)} reports{'  ONBEKEND: ' + ', '.join(odd) if odd else ''}")
                for d in distinct[:12]:
                    log(f"      {d}")

            # ---------- B ----------
            log("\n## B. Byte 3 bit 0 en het audiokanaal")
            if not (src and sink):
                log("  overgeslagen: CX300-geluid niet gevonden")
            else:
                input("  Hoorn erop, alles uit. Druk op Enter en wacht ongeveer 25 seconden (je hoort niets: ik speel stilte af).")
                time.sleep(7)            # let the sound server suspend the device
                log(f"  stil (7 s niets):      byte3 = {byte3(phone)}")
                rec = subprocess.Popen(["parec", f"--device={src}"], stdout=subprocess.DEVNULL,
                                       stderr=subprocess.DEVNULL)
                time.sleep(1.5)
                log(f"  alleen opnemen:        byte3 = {byte3(phone)}")
                rec.terminate()
                time.sleep(7)
                log(f"  weer stil:             byte3 = {byte3(phone)}")
                play = subprocess.Popen(["paplay", f"--device={sink}", "/dev/zero",
                                         "--raw", "--format=s16le", "--rate=48000", "--channels=1"],
                                        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                time.sleep(1.5)
                log(f"  alleen afspelen:       byte3 = {byte3(phone)}")
                play.terminate()
                time.sleep(7)
                log(f"  weer stil:             byte3 = {byte3(phone)}")

            # ---------- C ----------
            log("\n## C. Report 0x16 bits 0, 2, 3 (ronde LED uit, hoorn erop)")
            for name, bit in [("bit 0", 0x01), ("bit 2", 0x04), ("bit 3", 0x08)]:
                phone.display(f"TEST {name}", "")
                phone.write(bytes([0x16, 0x00, 0x00]))
                time.sleep(3)
                phone.write(bytes([0x16, 0x00, bit]))
                log(f"  {name} (0x{bit:02X})")
                ask("Kijk 8 seconden. Wat gebeurt er? (icoon, tekst zoals 'Sign in', lampje)")
                phone.write(bytes([0x16, 0x00, 0x00]))
                time.sleep(1)
                ask("Bit weer uit. Is alles weer normaal (alleen 'TEST ...')? (j/n)")

            # ---------- D ----------
            log("\n## D. Report 0x13 bit 1 (wissen?)")
            phone.display("Staat dit er nog?", "regel twee")
            time.sleep(2)
            phone.write(bytes([0x13, 0x17]))
            time.sleep(1.5)
            ask("Is de tekst gewist? (j/n)")
        except KeyboardInterrupt:
            log("\n(gestopt)")
        finally:
            try:
                phone.write(bytes([0x16, 0x00, 0x00]))
                phone.clear()
            except Exception:
                pass
    Path("notes").mkdir(exist_ok=True)
    Path("notes/leftovers.txt").write_text("\n".join(LOG) + "\n")
    print("\nOpgeslagen in notes/leftovers.txt")


if __name__ == "__main__":
    main()
