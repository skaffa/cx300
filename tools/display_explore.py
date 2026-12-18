"""Explore the display features the HID report descriptor hints at.

The descriptor shows more than we use today:
  report 0x13  display control: bits 0-2 flags, bits 3-6 a 4-bit "mode" (we always send mode 2)
  report 0x14  text field select: 10 fields (we only use 5 and 10) + a 2-bit attribute
  report 0x16  besides the presence LED: 4 flag bits + a 2-bit signed value (icons?)
  report 0x17  heartbeat: first 2 bytes are a language id (0x0409 = English)
  reports 0x03 0x04 0x0A 0x11 0x12 0x17 0x18  readable feature reports

Run with the daemon stopped:  uv run --with . python tools/display_explore.py
Prompts are in Dutch. Results go to notes/display_explore.txt.
"""
import fcntl
from pathlib import Path
import time

from cx300 import CX300
from cx300 import protocol as P

LOG: list[str] = []


def log(s: str) -> None:
    print(s)
    LOG.append(s)


def ask(q: str) -> str:
    a = input(f"    {q} (Enter = niets / geen verschil): ").strip()
    if a == "q":
        raise KeyboardInterrupt
    LOG.append(f"    {q} -> {a or '-'}")
    return a


def get_feature(phone: CX300, rid: int, size: int) -> bytes | None:
    buf = bytearray([rid]) + bytearray(size)
    req = (3 << 30) | (len(buf) << 16) | (ord("H") << 8) | 0x07   # HIDIOCGFEATURE
    try:
        fcntl.ioctl(phone._require(), req, buf, True)
        return bytes(buf)
    except OSError as e:
        return f"error: {e}".encode()


def write_field(phone: CX300, field: int, text: str, attr: int = 0) -> None:
    packets = P.text_packets(0, text)
    packets[0] = bytes([0x14, field & 0x0F, 0x80 | (attr & 0x03)])
    for p in packets:
        phone.write(p)


def reset(phone: CX300) -> None:
    phone.write(bytes([0x16, 0x00, 0x00]))
    phone.write(bytes([0x13, 0x15]))
    write_field(phone, 5, " ")
    write_field(phone, 10, " ")


def main() -> None:
    print("Kijk steeds naar het SCHERM en de lampjes. Typ wat je ziet, of druk op Enter.")
    print("Met q stop je; wat je al hebt ingevuld wordt bewaard.\n")
    with CX300() as phone:
        time.sleep(1)
        try:
            # ---- A. read-only: feature reports ----
            log("## A. Feature reports (alleen lezen, niets te doen)")
            for rid, size in [(0x03, 63), (0x04, 7), (0x0A, 46), (0x11, 4),
                              (0x12, 4), (0x17, 4), (0x18, 33)]:
                data = get_feature(phone, rid, size)
                log(f"  0x{rid:02X}: {data.hex(' ') if isinstance(data, bytes) and not data.startswith(b'error') else data}")

            # ---- B. display modes ----
            log("\n## B. Schermmodi (report 0x13, 16 stappen)")
            for mode in range(16):
                phone.write(bytes([0x13, 0x00]))
                time.sleep(0.2)
                phone.write(bytes([0x13, 0x05 | (mode << 3)]))
                write_field(phone, 5, f"MODUS {mode}")
                time.sleep(0.6)
                log(f"  modus {mode} (0x{0x05 | (mode << 3):02X})")
                ask("Wat staat er op het scherm? Iconen, logo, tekst, lijnen?")
            reset(phone)

            # ---- C. text fields ----
            log("\n## C. Tekstvelden 1 t/m 10 (in de normale modus)")
            for field in range(1, 11):
                reset(phone)
                write_field(phone, field, f"VELD {field}")
                time.sleep(0.4)
                log(f"  veld {field}")
                ask(f"Waar zie je 'VELD {field}'? (boven, onder, rechts, klein, nergens?)")
            reset(phone)

            # ---- D. text attribute ----
            log("\n## D. Tekst-attribuut (2 bits) op de bovenste regel")
            for attr in range(4):
                write_field(phone, 5, f"ATTRIBUUT {attr}", attr)
                time.sleep(0.4)
                log(f"  attribuut {attr}")
                ask("Ziet de tekst er anders uit? (vet, rechts uitgelijnd, knippert, omgekeerd?)")
            reset(phone)

            # ---- E. extra bits in the LED report: icons? ----
            log("\n## E. Extra bits in report 0x16 (misschien iconen)")
            write_field(phone, 5, "ICOON TEST")
            tests = [("bit 0", 0x01), ("bit 1", 0x02), ("bit 2", 0x04), ("bit 3", 0x08),
                     ("waarde +1", 0x10), ("waarde -1", 0x30), ("alles aan", 0x1F)]
            for name, b2 in tests:
                phone.write(bytes([0x16, 0x01, 0x00]))
                time.sleep(0.2)
                phone.write(bytes([0x16, 0x01, b2]))
                time.sleep(0.6)
                log(f"  {name} (0x{b2:02X})")
                ask("Verschijnt er een icoon, of verandert er een lampje?")
            reset(phone)

            # ---- F. language id in the heartbeat ----
            log("\n## F. Taal in de heartbeat")
            phone.set_feature(bytes([0x17, 0x13, 0x04, 0x01, 0x02]))   # 0x0413 = Dutch
            time.sleep(1)
            log("  taal 0x0413 (Nederlands)")
            ask("Druk op luidspreker of pak de hoorn op. Is er tekst in het Nederlands?")
            phone.set_feature(P.HEARTBEAT)
        except KeyboardInterrupt:
            log("\n(gestopt)")
        finally:
            try:
                reset(phone)
            except Exception:
                pass
    Path("notes").mkdir(exist_ok=True)
    open("notes/display_explore.txt", "w").write("\n".join(LOG) + "\n")
    print("\nOpgeslagen in notes/display_explore.txt")


if __name__ == "__main__":
    main()
