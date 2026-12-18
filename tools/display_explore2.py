"""Second display exploration: every combination of the report 0x13 flags, with all
10 text fields filled at once, and the field flag (ff22) off.

The phone's feature report 0x12 says 2 rows and that all 10 fields exist
(bits 0x3FF set), but in the normal mode only fields 5 and 10 show. This checks
whether other flag combinations show the other fields.

Run with the daemon stopped:  uv run --with . python tools/display_explore2.py
Prompts are in Dutch. Results go to notes/display_explore2.txt.
"""
import time
from pathlib import Path

from cx300 import CX300
from cx300 import protocol as P

LOG: list[str] = []


def log(s: str) -> None:
    print(s)
    LOG.append(s)


def ask(q: str) -> str:
    a = input(f"    {q} ").strip()
    if a == "q":
        raise KeyboardInterrupt
    LOG.append(f"    {q} -> {a or '-'}")
    return a


def write_field(phone: CX300, field: int, text: str, flags: int = 0x80) -> None:
    packets = P.text_packets(0, text)
    packets[0] = bytes([0x14, field & 0x0F, flags])
    for p in packets:
        phone.write(p)


def fill_all(phone: CX300, flags: int = 0x80) -> None:
    for f in range(1, 11):
        write_field(phone, f, f"F{f}", flags)


def main() -> None:
    print("Alle 10 tekstvelden krijgen een label: F1 t/m F10.")
    print("Typ steeds WELKE labels je ziet en waar (bv. 'F5 boven links, F3 rechts'),")
    print("of Enter als het scherm leeg is. q = stoppen.\n")
    with CX300() as phone:
        time.sleep(1)
        try:
            log("## A. Report 0x13: alle combinaties van de 3 vlag-bits, met en zonder bit 6")
            for hi in (0x00, 0x40):
                for lo in range(8):
                    val = hi | lo | 0x10          # 0x10 = mode 2, as normal
                    phone.write(bytes([0x13, 0x00]))
                    time.sleep(0.2)
                    phone.write(bytes([0x13, val]))
                    fill_all(phone)
                    time.sleep(0.8)
                    log(f"  0x13 = 0x{val:02X}")
                    ask("Welke labels zie je, en waar?")

            log("\n## B. Veld-vlag (ff22) UIT, normale modus")
            phone.write(bytes([0x13, 0x00]))
            time.sleep(0.2)
            phone.write(bytes([0x13, 0x15]))
            fill_all(phone, flags=0x00)
            time.sleep(0.8)
            ask("Welke labels zie je, en waar?")

            log("\n## C. Veld-vlag UIT met attribuut 1-3")
            for attr in (1, 2, 3):
                phone.write(bytes([0x13, 0x00]))
                time.sleep(0.2)
                phone.write(bytes([0x13, 0x15]))
                fill_all(phone, flags=attr)
                time.sleep(0.8)
                log(f"  vlag uit, attribuut {attr}")
                ask("Welke labels zie je, en waar?")
        except KeyboardInterrupt:
            log("\n(gestopt)")
        finally:
            try:
                phone.write(bytes([0x13, 0x00]))
                phone.clear()
            except Exception:
                pass
    Path("notes").mkdir(exist_ok=True)
    open("notes/display_explore2.txt", "w").write("\n".join(LOG) + "\n")
    print("\nOpgeslagen in notes/display_explore2.txt")


if __name__ == "__main__":
    main()
