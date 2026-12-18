"""Third exploration, based on what other projects found and on the descriptor.

  A. Report 0x13 bits 3-6 are a LAYOUT, not a mode: 1 = four corners (fields 1-4,
     known from tSIP/OpenPhone), 2 = two lines (fields 5 and 10). Layouts 3-7 were
     never tested with all fields filled; fields 6-9 may belong to them.
  B. Heartbeat report 0x17 = language (2 bytes) + 2 status bytes (01 02). tSIP notes
     that without it the phone asks to "upgrade Office Communicator", so other status
     values may show the phone's own built-in screens.
  C. Language of those built-in screens.
  D. Report 0x02 (off-hook LED): does it switch the phone to the speakerphone?
  E. The 3 unknown bits of report 0x16 while a call is active.

Run with the daemon stopped:  uv run --with . python tools/display_explore3.py
Prompts are in Dutch. Results go to notes/display_explore3.txt.
"""
import threading
from pathlib import Path
import time

from cx300 import CX300
from cx300 import protocol as P

LOG: list[str] = []
DEVICES = {0x40: "hoorn", 0x50: "luidspreker", 0x60: "headset", 0x00: "geen"}


def log(s: str) -> None:
    print(s)
    LOG.append(s)


def ask(q: str) -> str:
    a = input(f"    {q} ").strip()
    if a == "q":
        raise KeyboardInterrupt
    LOG.append(f"    {q} -> {a or '-'}")
    return a


def wait(q: str) -> None:
    input(f"    {q} Druk daarna op Enter.")


class Keepalive:
    """Our own heartbeat, so the status bytes can be changed during the test."""

    def __init__(self, phone: CX300):
        self.phone = phone
        self.report = P.HEARTBEAT
        self._stop = threading.Event()
        threading.Thread(target=self._loop, daemon=True).start()

    def set(self, report: bytes) -> None:
        self.report = report
        self.phone.set_feature(report)

    def _loop(self) -> None:
        while not self._stop.wait(5):
            try:
                self.phone.set_feature(self.report)
            except Exception:
                pass

    def stop(self) -> None:
        self._stop.set()


def write_field(phone: CX300, field: int, text: str) -> None:
    packets = P.text_packets(0, text)
    packets[0] = bytes([0x14, field, 0x80])
    for p in packets:
        phone.write(p)


def device_now(phone: CX300) -> str:
    r = phone.get_input_report()
    if not r:
        return "onbekend"
    return f"{DEVICES.get(r[4], hex(r[4]))} (raw {r.hex(' ')})"


def main() -> None:
    print("Typ steeds kort wat je ziet, of Enter als er niets is/verandert. q = stoppen.\n")
    with CX300(heartbeat=False) as phone:
        hb = Keepalive(phone)
        hb.set(P.HEARTBEAT)
        time.sleep(1)
        try:
            # ---------- A ----------
            log("## A. Layouts 0-7, alle 10 velden gevuld met F1..F10")
            wait("Leg de hoorn erop, luidspreker en headset uit.")
            for layout in range(8):
                val = 0x05 | (layout << 3)
                phone.write(bytes([0x13, 0x00]))
                time.sleep(0.3)
                phone.write(bytes([0x13, val]))
                for f in range(1, 11):
                    write_field(phone, f, f"F{f}")
                time.sleep(1)
                log(f"  layout {layout} (0x13 = 0x{val:02X})")
                ask("Welke labels zie je, en waar? (bv. 'F1 linksboven, F3 rechtsboven')")

            # ---------- B ----------
            log("\n## B. Statusbytes in de heartbeat (0x17 09 04 xx yy)")
            phone.write(bytes([0x13, 0x00]))
            for b3, b4 in [(0x00, 0x00), (0x00, 0x01), (0x00, 0x02), (0x01, 0x00),
                           (0x01, 0x01), (0x01, 0x03), (0x01, 0x04), (0x02, 0x00),
                           (0x02, 0x02), (0x03, 0x00), (0xFF, 0xFF)]:
                hb.set(bytes([0x17, 0x09, 0x04, b3, b4]))
                time.sleep(3)
                log(f"  status {b3:02X} {b4:02X}")
                ask("Wat staat er op het scherm? (tekst van de telefoon zelf? letterlijk overtypen)")
            hb.set(P.HEARTBEAT)
            time.sleep(2)
            log("  status 01 02 (normaal)")
            ask("Terug naar normaal: wat zie je nu?")

            # ---------- C ----------
            log("\n## C. Taal van de ingebouwde schermen")
            pick = ask("Welke status uit B gaf TEKST van de telefoon zelf? Typ de 2 bytes (bv. 00 00), of Enter als geen:")
            if pick:
                try:
                    b3, b4 = (int(x, 16) for x in pick.split()[:2])
                    for lcid, name in [(0x0413, "Nederlands"), (0x0407, "Duits"),
                                       (0x040C, "Frans"), (0x0409, "Engels")]:
                        hb.set(bytes([0x17, lcid & 0xFF, lcid >> 8, b3, b4]))
                        time.sleep(3)
                        log(f"  taal 0x{lcid:04X} ({name}), status {b3:02X} {b4:02X}")
                        ask(f"Is de tekst nu in het {name}? Wat staat er?")
                except ValueError:
                    log("  (ongeldige invoer, overgeslagen)")
            hb.set(P.HEARTBEAT)
            time.sleep(2)

            # ---------- D ----------
            log("\n## D. Report 0x02 (het 'off-hook'-lampje) met de hoorn erop")
            wait("Zorg dat de hoorn erop ligt en luidspreker/headset uit zijn.")
            log(f"  voor: actief apparaat = {device_now(phone)}")
            phone.write(bytes([0x02, 0x01]))
            time.sleep(1.5)
            log(f"  na 02 01: actief apparaat = {device_now(phone)}")
            ask("Brandt het luidsprekerlampje? Zie je een luidspreker-icoon op het scherm?")
            ask("Zet iets op met geluid (bv. muziek naar de CX300). Komt het uit de luidspreker?")
            phone.write(bytes([0x02, 0x00]))
            time.sleep(1.5)
            log(f"  na 02 00: actief apparaat = {device_now(phone)}")
            ask("En nu? Lampje/icoon/geluid weg?")

            # ---------- E ----------
            log("\n## E. Onbekende bits van report 0x16 tijdens een 'gesprek'")
            wait("Pak de hoorn op en houd hem van de haak.")
            for name, bit in [("bit 0", 0x01), ("bit 2", 0x04), ("bit 3", 0x08)]:
                phone.write(bytes([0x16, 0x01, 0x00]))
                time.sleep(0.4)
                phone.write(bytes([0x16, 0x01, bit]))
                time.sleep(1.5)
                log(f"  {name} (0x{bit:02X}) met hoorn eraf")
                ask("Verandert er iets? (icoon, tekst, lampje, geluid in de hoorn)")
            phone.write(bytes([0x16, 0x00, 0x00]))
            wait("Leg de hoorn weer neer.")
        except KeyboardInterrupt:
            log("\n(gestopt)")
        finally:
            try:
                hb.set(P.HEARTBEAT)
                phone.write(bytes([0x02, 0x00]))
                phone.write(bytes([0x16, 0x00, 0x00]))
                phone.write(bytes([0x13, 0x00]))
            except Exception:
                pass
            hb.stop()
    Path("notes").mkdir(exist_ok=True)
    open("notes/display_explore3.txt", "w").write("\n".join(LOG) + "\n")
    print("\nOpgeslagen in notes/display_explore3.txt")


if __name__ == "__main__":
    main()
